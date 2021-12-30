import numpy as np
from pygdatax import nxlib
from pygdatax import flib
import nexusformat.nexus as nx
from lmfit.model import Model
import matplotlib.pyplot as plt
from scipy import ndimage


@nxlib.rxtreatment_function
def set_roi(root: nx.NXroot, roi_width: int = 20, roi_height: int = 10) -> None:
    """
    Set roi width and height with the raw_data/direct_beam field
    Args:
        root: NXroot
        roi_width:
        roi_height:

    Returns:

    """
    if roi_width:
        root.raw_data.direct_beam.roi_width = roi_width
    if roi_height:
        root.raw_data.direct_beam.roi_height = roi_height


@nxlib.rxtreatment_function
def set_center(root: nx.NXroot, x0: float = None, y0: float = None) -> None:
    """
    Set beam center position within the raw_data/direct_beam field
    Args:
        root: NXroot
        x0: horizontal beam center position
        y0: vertical beam center

    Returns:

    """
    if x0:
        root.raw_data.direct_beam.x0 = x0
    if y0:
        root.raw_data.direct_beam.y0 = y0


@nxlib.rxtreatment_function
def set_distance(root: nx.NXroot, distance: float = None) -> None:
    """
    Set sample to detector distance in mm
    Args:
        root: NXroot
        distance: sample to detector distance in mm

    Returns:

    """
    root.raw_data.instrument.detector.distance = distance


@nxlib.rxtreatment_function
def set_offset(root: nx.NXroot, offset: float = None) -> None:
    """
    Set sample offset within the raw_data/sample/offset field
    Args:
        root: NXroot
        offset: sample angular offset in degree

    Returns:

    """
    if offset is not None:
        root.raw_data.sample.offset.nxdata = offset


@nxlib.rxtreatment_function
def find_center(root, roi=None):
    if roi is None:
        x0 = root.raw_data.direct_beam.x0.nxdata
        y0 = root.raw_data.direct_beam.y0.nxdata
        w = root.raw_data.direct_beam.roi_width.nxdata
        h = root.raw_data.direct_beam.roi_height.nxdata
        roi = flib.get_roi(x0, y0, w, h)
    cropM = flib.crop_image(root.raw_data.direct_beam.data.data.nxdata, roi)
    centerCrop = ndimage.measurements.center_of_mass(cropM, index='int')
    center = [centerCrop[1] + roi[0], centerCrop[0] + roi[1]]
    root.raw_data.direct_beam.x0 = center[0]
    root.raw_data.direct_beam.y0 = center[1]
    print(centerCrop)


@nxlib.rxtreatment_function
def set_distance(root, distance=None):
    if distance:
        root.raw_data.instrument.detector.distance.nxdata = distance


@nxlib.rxtreatment_function
def compute_ref(root):
    omega = root.raw_data.sample.om.nxdata
    count_time = root.raw_data.sample.count_time.nxdata
    theta = omega-root.raw_data.sample.offset.nxdata
    wavelength = root.raw_data.instrument.source.incident_wavelength.nxdata
    nPoints = len(theta)
    q = 4*np.pi/wavelength*np.sin(theta*np.pi/180)
    r = np.zeros(nPoints)
    dr = np.zeros(nPoints)
    count = np.zeros(nPoints)
    specPosX = np.zeros(nPoints)
    specPosY = np.zeros(nPoints)
    distance = root.raw_data.instrument.detector.distance.nxdata
    x0 = root.raw_data.direct_beam.x0.nxdata
    y0 = root.raw_data.direct_beam.y0.nxdata
    roi_width = root.raw_data.direct_beam.roi_width.nxdata
    roi_height = root.raw_data.direct_beam.roi_height.nxdata
    d = root.raw_data.image_stack.data.nxdata
    sumEB = flib.sumSpec(root.raw_data.direct_beam.data.data.nxdata, 0, distance, x0, y0,
                         roi_width, roi_height, pixelSize=0.172)
    sumEB /= root.raw_data.direct_beam.count_time.nxdata
    root.raw_data.direct_beam.flux = nx.NXfield(sumEB, attrs={'units': r's$^{-1}$'})
    for i in range(nPoints):
        if flib.roi_is_on_gap(x0, y0, roi_width, roi_height, theta[i], distance):
            count[i] = np.nan
            specPosX[i] = np.nan
            specPosY[i] = np.nan
        else:
            count[i] = flib.sumSpec(d[i, :, :], theta[i], distance, x0, y0,
                                    roi_width, roi_height, pixelSize=0.172)
            # correction by solid angle
            count[i] /= np.cos(2*np.deg2rad(theta[i]))**3
            # find specular position
            specPosX[i], specPosY[i] = flib.getSpecularPostion(d[i, :, :], x0, y0, roi_width, roi_height, theta[i],
                                                               distance, pixelSize=0.172, extraHeight=60, extraWidth=60)

    ref = nx.NXentry()
    # specular data
    ref.data = nx.NXdata()
    r = count / sumEB / root.raw_data.sample.count_time.nxdata
    # removing nan
    # index = ~np.isnan(count)
    # q = q[index]
    # r = r[index]
    # specPosX = specPosX[index]
    # specPosY = specPosY[index]
    # count = count[index]
    # omega = omega[index]
    ref.data.nxsignal = nx.NXfield(r, name='R')
    ref.data.nxerrors = r / np.sqrt(count)
    ref.data.nxaxes = [nx.NXfield(q, name='Q', attrs={'units': r'$\AA^{-1}$'})]
    ref.attrs['default'] = 'data'
    # specular postion
    specular_position = nx.NXdata()
    specular_position.nxsignal = nx.NXfield(y0-specPosY, name='specPosY')
    specular_position.nxaxes = [nx.NXfield(omega, name='omega', attrs={'units': 'deg'})]
    specular_position.specPosX = nx.NXfield(x0-specPosX, name='specPosX')
    ref.specular_position = specular_position

    if 'reflectivity' in root.keys():
        del root['reflectivity']
    root.reflectivity = ref
    root.attrs['default'] = 'reflectivity'
    return


@nxlib.rxtreatment_function
def autoset_roi(root):
    m = root.raw_data.direct_beam.data.data.nxdata
    x0 = root.raw_data.direct_beam.x0.nxdata
    y0 = root.raw_data.direct_beam.y0.nxdata
    roi_width = root.raw_data.direct_beam.roi_width.nxdata
    roi_height = root.raw_data.direct_beam.roi_height.nxdata
    x1 = x0 - roi_width/2-30
    y1 = y0 - roi_height/2-30
    x2 = x0 + roi_width/2+30
    y2 = y0 + roi_height/2+30
    cropM = flib.crop_image(m, [x1, y1, x2, y2])
    y, x = np.indices(cropM.shape)

    def function(u, v, amplitude, sigx, sigy, u0, v0, bkg):
        val = amplitude * np.exp(-((u - u0) ** 2 / (2 * sigx ** 2) + (v - v0) ** 2 / (2 * sigy ** 2))) + bkg
        return val.flatten()

    model = Model(function, independent_vars=["u", "v"],
                  param_names=["amplitude", "sigx", "sigy", "u0",
                               "v0", "bkg"])
    params = model.make_params()
    params['bkg'].value = 0
    params['bkg'].vary = False
    params['amplitude'].value = np.max(cropM)
    params['sigy'].value = 2
    params['sigx'].value = 2
    params['u0'].value = roi_width/2
    params['v0'].value = roi_height/2
    result = model.fit(cropM.flatten(), u=x, v=y, params=params)
    print(result.fit_report())
    fitParams = result.params
    root.raw_data.direct_beam.roi_width = int(np.abs(15*fitParams['sigx'].value))
    root.raw_data.direct_beam.roi_height = int(np.abs(15*fitParams['sigy'].value))


@nxlib.rxtreatment_function
def off_specular_map(root):
    """
    compute the off specular data
    Args:
        root:

    Returns:

    """
    nPoints = len(root.raw_data.sample.om.nxdata)
    imageShape = root.raw_data.direct_beam.data.data.nxdata.shape
    offMap = np.empty((imageShape[0], nPoints))
    stack = root.raw_data.image_stack.data.nxdata
    x0 = root.raw_data.direct_beam.x0.nxdata
    y0 = root.raw_data.direct_beam.y0.nxdata
    roi_width = root.raw_data.direct_beam.roi_width.nxdata
    distance = root.raw_data.instrument.detector.distance.nxdata
    alphai = root.raw_data.sample.om.nxdata - root.raw_data.sample.offset.nxdata
    alphaf = np.arctan((y0-np.arange(imageShape[0]))*0.172/distance)/2*180/np.pi
    roi = [x0-roi_width/2, 0, x0+roi_width/2, imageShape[0]]
    for i in range(nPoints):
        cropM = flib.crop_image(stack[i, :, :],roi)
        offMap[:, i] = np.sum(cropM, axis=1) / root.raw_data.sample.count_time.nxdata[i]

    offData = nx.NXdata()
    offData.nxsignal = nx.NXfield(offMap, name='data')
    offData.nxaxes = [nx.NXfield(alphaf, name=r'$\alpha_f$', attrs={'units': 'deg'}),
                      nx.NXfield(alphai, name=r'$\alpha_i$', attrs={'units': 'deg'})
                      ]
    offData.attrs['interpretation'] = "image"

    entry = nx.NXentry()
    entry.attrs['default'] = 'data'
    entry.data = offData
    if 'off_specular' in root.keys():
        del root['off_specular']
    root.off_specular = entry


@nxlib.rxtreatment_function
def footprint_correction(root, length=None, width=None, beam_profile='uniform'):
    if length is None:
        length = root.raw_data.sample.length.nxdata
    else:
        root.raw_data.sample.length = length
    if width is None:
        width = root.raw_data.instrument.slit.y_gap.nxdata
    else:
        root.raw_data.instrument.slit.y_gap = width
    if 'reflectivity' in root:
        theta = np.arcsin(root.reflectivity.data.Q.nxdata * root.raw_data.instrument.source.incident_wavelength.nxdata /
                          4*np.pi)
        thetaf = np.arcsin(width/length)
        fp = 1/np.sin(theta)*width/length
        fp[theta >= thetaf] = 1
        r_corr = root.reflectivity.data.nxsignal.nxdata
        r_corr_error = root.reflectivity.data.nxerrors.nxdata
        r_corr *= fp
        r_corr_error *= fp
        data_corr = nx.NXdata(signal=nx.NXfield(r_corr, name='R_corr'),axes=root.reflectivity.data.nxaxes, errors=r_corr_error)
        if 'data_corr' in root.reflectivity:
            del root['reflectivty/data_corr']
        root.reflectivity.data_corr = data_corr
        root.reflectivity.attrs['default'] = "data_corr"


if __name__ == '__main__':
    import os
    import matplotlib.pyplot as plt
    folder = '/home/achennev/Bureau/PIL pour tiago/RX_tiago/9_11_2020/TH10_10_1_pos1'
    folder2 = '/home/achennev/Bureau/PIL pour tiago/RX_tiago/9_11_2020/TH10_10_1_pos2'
    folder = '/home/achennev/Bureau/PIL pour tiago/RX_tiago/9_11_2020/wafer_nue_pos1'
    folder2 = '/home/achennev/Bureau/PIL pour tiago/RX_tiago/9_11_2020/wafer_nue_pos2'

    file = os.path.join(folder, 'wafer_nue_pos1.nxs')
    file2 = os.path.join(folder2, 'wafer_nue_pos2.nxs')

    set_distance(file, distance=1212)
    set_distance(file2, distance=1212)
    set_offset(file, offset=-0.137)
    set_offset(file2, offset=-0.137)
    # set_offset(root, offset=0)
    # set_offset(file2, offset=0)
    find_center(file, roi=[460, 900, 600, 1000])
    find_center(file2, roi=[460, 960, 600, 1020])
    autoset_roi(file)
    autoset_roi(file2)
    set_roi(file, roi_height=5)
    set_roi(file2, roi_width=60, roi_height=40)
    compute_ref(file)
    compute_ref(file2)
    off_specular_map(file)
    footprint_correction(file, width=0.269, length=26)
    footprint_correction(file2)

