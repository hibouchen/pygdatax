import numpy as np
from scipy import ndimage
# from pyFAI.azimuthalIntegrator import AzimuthalIntegrator
from pyFAI.detectors import Detector
from pyFAI.units import Unit
import silx.io


def find_direct_beam(m, corners=None):
    """    Find the position of the direct beam on a 2D detector image by computing the center of mass of the pixel intensities.
    Args:
        m: 2D array of pixel intensities.
        corners: [x1,Y1, X2, Y2] (bottom left and top right corners) to crop the image before computing the center of mass.
    Returns:
        [x, y] coordinates of the direct beam center."""
    if corners is None:
        center = ndimage.center_of_mass(m, index='int')
    else:
        cropM = crop_image(m, corners)
        centerCrop = ndimage.center_of_mass(cropM)

        center = [centerCrop[0] + corners[1], centerCrop[1] + corners[0]]
    return list(reversed(center))


def crop_image(m, corners):
    """

    Args:
        m: 2D array
        corners: [x1,Y1, X2, Y2] (bottom left and top right corners)
    Returns:

    """
    i1 = max(int(corners[0]), 0)
    i2 = min(int(corners[2]), m.shape[1])
    j1 = max(int(corners[1]), 0)
    # if j1 is above 1043 (height of image)
    j1 = min(j1, m.shape[0]-1)
    j2 = min(int(corners[3]), m.shape[0])
    if i1 == i2:
        i2 += 1
    if j1 == j2:
        j2 += 1
    cropM = m[j1:j2, i1:i2]
    return cropM


def detect_beamstop(
    data,
    x0: float,
    y0: float,
    *,
    inner_radius_px: float = 4.0,
    annulus_radii_px: tuple[float, float] = (8.0, 20.0),
    direct_beam_factor: float = 5.0,
    beamstop_ratio_threshold: float = 0.5,
    return_details: bool = False,
):
    """
    Heuristically detect whether a beamstop is present on a 2D detector image.

    Typical SANS workflow:
    - Transmission: no beamstop => direct beam peak at center (very high intensity).
    - Diffusion/scattering: beamstop present => central region intensity suppressed.

    Args:
        data: 2D detector image (array-like).
        x0, y0: beam center (pixels).
        inner_radius_px: radius (pixels) of the central disk to probe.
        annulus_radii_px: (r_in, r_out) radii (pixels) of the surrounding ring to compare with.
        direct_beam_factor: threshold on inner_mean / outer_mean to tag a "direct beam" (no beamstop).
        beamstop_ratio_threshold: threshold on inner_mean / outer_mean to tag a beamstop.
        return_details: if True, return (beamstop_present, details_dict).

    Returns:
        bool, or (bool, dict): True if beamstop likely present.
    """
    arr = np.asarray(data, dtype=float)
    if arr.ndim != 2:
        raise ValueError("detect_beamstop expects a 2D array")

    rin, rout = annulus_radii_px
    if rin <= inner_radius_px:
        raise ValueError("annulus_radii_px[0] must be > inner_radius_px")
    if rout <= rin:
        raise ValueError("annulus_radii_px[1] must be > annulus_radii_px[0]")

    valid = np.isfinite(arr)
    if not np.any(valid):
        raise ValueError("detect_beamstop: no finite pixels in data")

    yy, xx = np.indices(arr.shape, dtype=float)
    rr = np.sqrt((xx - float(x0)) ** 2 + (yy - float(y0)) ** 2)

    inner_mask = (rr <= float(inner_radius_px)) & valid
    ann_mask = (rr > float(rin)) & (rr <= float(rout)) & valid

    if not np.any(inner_mask) or not np.any(ann_mask):
        raise ValueError("detect_beamstop: inner/annulus masks are empty (check center/radii)")

    inner = arr[inner_mask]
    ann = arr[ann_mask]

    inner_mean = float(np.mean(inner))
    ann_mean = float(np.mean(ann))
    inner_median = float(np.median(inner))
    ann_median = float(np.median(ann))

    max_idx = np.unravel_index(np.nanargmax(arr), arr.shape)
    max_y, max_x = float(max_idx[0]), float(max_idx[1])
    max_r = float(np.hypot(max_x - float(x0), max_y - float(y0)))
    peak_at_center = max_r <= float(inner_radius_px)

    eps = 1e-12
    ratio_mean = inner_mean / max(ann_mean, eps)
    ratio_median = inner_median / max(ann_median, eps)

    if peak_at_center and ratio_mean >= float(direct_beam_factor):
        beamstop_present = False
    elif ann_mean > 0 and ratio_mean <= float(beamstop_ratio_threshold):
        beamstop_present = True
    else:
        beamstop_present = ratio_median <= 1.0 and (not peak_at_center)

    if not return_details:
        return beamstop_present

    details = {
        "inner_mean": inner_mean,
        "annulus_mean": ann_mean,
        "inner_median": inner_median,
        "annulus_median": ann_median,
        "ratio_mean": ratio_mean,
        "ratio_median": ratio_median,
        "peak_at_center": bool(peak_at_center),
        "max_r_px": max_r,
        "inner_radius_px": float(inner_radius_px),
        "annulus_radii_px": (float(rin), float(rout)),
        "direct_beam_factor": float(direct_beam_factor),
        "beamstop_ratio_threshold": float(beamstop_ratio_threshold),
    }
    return beamstop_present, details


# def regisoPyFAI(data, mask, x0, y0, pixel_size, bins, distance, wavelength):
#     det = Detector(pixel1=pixel_size/1000, pixel2=pixel_size/1000)
#     poni1 = y0*pixel_size
#     # det = Pilatus1M()
#     poni1 = y0*pixel_size/1000
#     poni2 = x0*pixel_size/1000
#     ai = AzimuthalIntegrator(dist=distance/1000, poni1=poni1, poni2=poni2,
#                              detector=det, wavelength=wavelength*1e-10)
#     results = ai.integrate1d(data, bins, correctSolidAngle=False,
#                              error_model='poisson',
#                              mask=mask, unit='r_mm')
#     return results.radial, results.intensity, results.sigma

# TODO: handle inf and nan pixels
def regiso(data, mask, x0, y0, x_pixel_size, y_pixel_size, bins, error=None):
    y, x = np.indices(data.shape, dtype='float')
    y = (y-y0)*y_pixel_size
    x = (x-x0)*x_pixel_size
    r_grid = np.ma.masked_array(data=np.sqrt(x**2+y**2), mask=mask).compressed()
    masked_data = np.ma.masked_array(data=data, mask=mask, dtype='float').compressed()
    # masked_data = np.ma.masked_invalid(masked_data)
    if bins is None:
        maxd = np.max(r_grid)
        bins = len(np.arange(0, maxd))
    edges = np.histogram_bin_edges(r_grid, bins=bins)
    # edges = np.arange(np.max(r_grid))
    indexes = np.digitize(r_grid, edges, right=False)
    counts = np.bincount(indexes)[1:]
    r_mean = np.bincount(indexes, weights=r_grid)[1:]/counts
    r_square = np.bincount(indexes, weights=r_grid**2)[1:]/counts
    intensity = np.bincount(indexes, weights=masked_data)[1:]/counts
    if error is None:
        di = np.sqrt(intensity*counts)/counts
    else:
        masked_error = np.ma.masked_array(data=error, mask=mask, dtype='float').compressed()
        di = np.sqrt(np.bincount(indexes, weights=masked_error**2)[1:]) / counts
    # TODO: check error bar on r
    dr = np.sqrt(r_square-r_mean**2+1/12)  # 1/12 is the variance of one pixel
    # dr = np.sqrt(r_square - r_mean ** 2 + 1 / 12)
    d = {'counts': np.bincount(indexes), 'edges': edges, 'indexes': indexes, 'r_grid': r_grid,
         'masked_data':  masked_data}
    return r_mean, intensity, di, dr


def regisoPasi(data, mask, x0, y0, pixel_size):
    nx = len(data)
    siz = data.shape
    k = int(np.floor(1.5*nx))
    s = np.zeros(k)
    ds = np.zeros(k)
    ncase = np.zeros(k)
    r = np.zeros(k)
    sr2 = np.zeros(k)
    # centre de regroupement
    creg = np.complex(x0, y0)
    err2 = data.copy()
    max_n = 0
    min_n = nx
    for vi in range(siz[1]):
        for vj in range(siz[0]):
            rij = np.complex(vi, vj)
            d_reg = np.abs(rij-creg)
            if not mask[vj, vi] and data[vj,vi]>=0:
                nr = int(np.round(d_reg))
                if nr > max_n:
                    max_n = nr
                elif nr < min_n:
                    min_n = nr
                s[nr] += data[vj, vi]
                ds[nr] += err2[vj, vi]
                ncase[nr] += 1
                r[nr] += d_reg
                sr2[nr] += d_reg**2
    s = s[min_n:max_n]
    ds = ds[min_n:max_n]
    ncase = ncase[min_n:max_n]
    r = r[min_n:max_n]
    sr2 = sr2[min_n:max_n]

    sc = s/ncase
    dsc = np.sqrt(ds)/ncase
    rc = r/ncase
    drc = np.sqrt((sr2/ncase)-rc**2)
    rc = rc*pixel_size
    drc = (1/(2*3**0.5)+drc)*pixel_size
    return rc, sc, dsc, drc


def xy2polar(data, mask, x0, y0, x_pixel_size, y_pixel_size, npt_r, npt_chi):
    """
    truc de descri

    Args:
        data:
        mask:
        x0 (float):
        y0 (float):
        npt_r (int):
        npt_chi (int):

    Returns:
        str : the last entry key

    """
    y, x = np.indices(data.shape, dtype='float')
    y = (y - y0) * y_pixel_size
    x = (x - x0) * x_pixel_size
    r_grid = np.ma.masked_array(data=np.sqrt(x ** 2 + y ** 2), mask=mask).compressed()
    chi_grid = np.ma.masked_array(data=np.angle(x + 1j * y, deg=True), mask=mask).compressed()
    masked_data = np.ma.masked_array(data=data, mask=mask, dtype='float').compressed()
    count, b, c = np.histogram2d(r_grid, chi_grid, (npt_r, npt_chi))
    count1 = np.maximum(1, count)
    bins_azim = b[1:]
    r = (b[1:] + b[:-1]) / 2.0
    # bins_deg = c[1:]
    chi = (c[1:] + c[:-1]) / 2.0
    sum_, b, c = np.histogram2d(r_grid, chi_grid, (npt_r, npt_chi),
                                weights=masked_data)
    i = sum_ / count1
    i[count == 0] = -1
    i_masked = np.ma.masked_less(i, 0, copy=True)
    return r, chi, i_masked


def xy2polarQ(data, mask, x0, y0, x_pixel_size, y_pixel_size, npt_q, npt_chi,
              distance, wavelength):
    """
    truc de descri

    Args:
        data:
        mask:
        x0 (float):
        y0 (float):
        npt_q (int):
        npt_chi (int):
        distance (float):
        wavelength (float):

    Returns:
        str : the last entry key

    """
    y, x = np.indices(data.shape, dtype='float')
    y = (y - y0) * y_pixel_size
    x = (x - x0) * x_pixel_size
    r_grid = np.ma.masked_array(data=np.sqrt(x ** 2 + y ** 2), mask=mask).compressed()
    q_grid = 4*np.pi*np.sin(np.arctan(r_grid/distance)/2)/wavelength
    chi_grid = np.ma.masked_array(data=np.angle(x + 1j * y, deg=True), mask=mask).compressed()
    masked_data = np.ma.masked_array(data=data, mask=mask, dtype='float').compressed()
    count, b, c = np.histogram2d(q_grid, chi_grid, (npt_q, npt_chi))
    count1 = np.maximum(1, count)
    bins_azim = b[1:]
    q = (b[1:] + b[:-1]) / 2.0
    # bins_deg = c[1:]
    chi = (c[1:] + c[:-1]) / 2.0
    sum_, b, c = np.histogram2d(q_grid, chi_grid, (npt_q, npt_chi),
                                weights=masked_data)
    i = sum_ / count1
    i[count == 0] = -1
    i_masked = np.ma.masked_less(i, 0, copy=True)
    return q, chi, i_masked


def qResolPinhole(r, dr, wavelength, dlsurl, r1, r2, l1, l2):
    """
    Compute dQ for pinhole collimator geometry
     - r: distance au centre du détecteur
     - dr: ecart type sur r
     - wavelength : en A
     - dlsurl
     - r1 : rayon du pinhole d'entrée (mm)
     - r2 : rayon du pinhole de sortie (mm)
     - l1 : distance de collimation
     - l2 : distance échantillon détecteur

    calcul d'après:
    Optimization of the experimental resolution for small-angle scattering
    D.F.R. Mildner, J.M. Carpenter
    J. Appl. Cryst., 1984, 17, 249-256
    """
    k = 2 * np.pi / wavelength
    q = k * 2 * np.sin(np.arctan(r / l2) / 2)
    lp = 1 / (1 / l1 + 1 / l2)
    vql = q ** 2 * dlsurl ** 2
    vqd = k ** 2 * (dr / l2) ** 2
    vqc = k ** 2 * ((r1 / l1) ** 2 + (r2 / lp) ** 2) / 4
    dq = np.sqrt(vql + vqd + vqc)
    return q, dq


def qResolSlits(r, dr, wavelength, dlsurl, x1, y1, x2, y2, l1, l2, l):
    """
    Compute dQ for slit collimator geometry
     - r: distance from beam center
     - dr: root mean square variation on r
     - wavelength : in A
     - dlsurl : relative wavelength variation
     - x1 : half width first slit (mm)
     - y1 : half height first slit (mm)
     - x2 : half width second slit (mm)
     - y2 : half height second slit (mm)
     - l1 : distance between slits (mm)
     - l2 : sample to detector distance (mm)
     - l : last slit to sample distance (mm)
    """
    k = 2 * np.pi / wavelength
    q = k * 2 * np.sin(np.arctan(r / l2) / 2)
    lp = 1 / (1 / l1 + 1 / l2)
    dt1 = (x1 ** 2 + y1 ** 2) * (1 + l / l2) ** 2
    dt2 = (x2 ** 2 + y2 ** 2) * (1 + l / (l1 + l2)) ** 2
    dq2 = k ** 2 / 12 * (dt1 / (2 * l1 ** 2) + dt2 / (2 * lp ** 2) + (dr / l2) ** 2) + q ** 2 * dlsurl ** 2
    dq = np.sqrt(dq2)
    return q, dq


def qMapWithResol(data_shape, x0, y0, x1, x2, y1, y2, dc, distance,
                  x_pixel_size, y_pixel_size, wavelength, dlsurl):
    """
    Compute he Q map over a detector and the dQ maps
    Args:
        data_shape: shape of detector data
        x0: beam center horizontal
        y0: beam center vertical
        x1: half width first slit
        x2: half width second slit
        y1: half height first slit
        y2: half height second slit
        dc: collimation distance
        distance: sample to detector distance
        x_pixel_size: horizontal pixel size
        y_pixel_size: vertical pixel size
        wavelength: beam wavelength
        dlsurl: normalized wavelength standard deviation

    Returns:
        qx: 2D array
        qy: 2D array
        qz: 2D array
        dqx: 2D array
        dqy: 2D array
        dqz: 2D array


    """
    y, x = np.indices(data_shape)
    y = (y - y0) * y_pixel_size
    x = (x - x0) * x_pixel_size
    theta = np.arctan(x/distance)
    alpha = np.arctan(y/distance)
    # horizontal componant of Q
    qx = 2*np.pi/wavelength * np.sin(theta)
    # vertical component of Q
    qy = 2*np.pi/wavelength*np.sin(alpha)
    # along beam component (plus component inverse to beam)
    qz = -2*np.pi/wavelength*(np.cos(theta)*np.cos(alpha)-1)
    dtheta2 = 1/3*(x1**2+x2**2)/dc**2+1/3*(x2**2+x_pixel_size**2)/distance**2
    dalpha2 = 1 / 3 * (y1 ** 2 + y2 ** 2) / dc ** 2 + 1 / 3 * (y2 ** 2 + y_pixel_size ** 2) / distance ** 2
    k = 2*np.pi/wavelength
    dqx = (np.sin(alpha) * np.sin(theta))**2 * dalpha2
    dqx += (np.cos(alpha) * np.cos(theta))**2 * dtheta2
    dqx += (np.cos(alpha) * np.sin(theta)*dlsurl)**2
    dqx = k*np.sqrt(dqx)
    dqy = k * np.sqrt(np.cos(alpha)**2 * dalpha2 + (np.sin(alpha)*dlsurl)**2)
    dqz = (dlsurl*(np.cos(theta)*np.cos(alpha)-1))**2
    dqz += (np.sin(alpha)*np.cos(theta))**2 * dalpha2
    dqz += (np.cos(alpha)*np.sin(theta))**2 * dtheta2
    dqz = k * np.sqrt(dqz)
    return qx, qy, qz, dqx, dqy, dqz


def sumSpec(m, om, distance, x0, y0, roi_width, roi_height, pixelSize=0.172, chi=0):
    """
    Sum specular intensity over the detector data over a ROI that is placed accroding to incidient angle.
    Args:
        m: detector data 2D array
        om: incident angle in degree
        distance: sample to detector distance in mm
        x0: horizontal beam center [pixel]
        y0: vertical beam center [pixel]
        roi_width: pixel width of the roi
        roi_height: pixel height of the roi
        pixelSize: size of on pixel in mm
        chi: angle between the vertical component of the detector and the vertical component of the sample in °

    Returns:
        count: sum over the roi
    """
    x1, y1, x2, y2 = get_roi(x0, y0, roi_width, roi_height, om, distance,
                             pixel_size=pixelSize, chi=chi)
    count = sum_over_roi(m, [x1, y1, x2, y2])
    return count


def getSpecularPostion(m, x0, y0, roi_width, roi_height, om, distance, chi=0,
                       pixelSize=0.172, extraHeight=60, extraWidth=60):
    """
    Find the position of the maximum intensity pixel around the theoretical roi plus n extra size in order to
    decrease errors.
    Args:
        m: 2D array detector data
        x0: horizontal beam center in pixel
        y0: vertical beam center in pixel
        roi_width: width of the roi in pixel
        roi_height: heigth of the roi in pixel
        om: incident angle in deg
        distance: sample to detector distance in mm
        chi: vertical angular shift
        pixelSize: in mm
        extraHeight: extra roi heigth to find the max position
        extraWidth: extra roi heigth to find the max position

    Returns:
        xMax: horizontal positon of the maximum intensity
        yMax: vertical position of the maximum intensity

    """
    x1, y1, x2, y2 = get_roi(x0, y0, roi_width+extraWidth, roi_height+extraHeight,
                             om, distance, pixel_size=0.172, chi=chi)
    cropM = crop_image(m, [x1, y1, x2, y2])

    # try:
    specPos = cropM.argmax()
    specPos = np.unravel_index(specPos, cropM.shape)
    # specPos = find_direct_beam(m, corners=[x1, y1, x2, y2])
    # except:
    #     specPos = [0, 0]
    pos = [0, 0]
    pos[1] = (y1 + specPos[0])
    pos[0] = (x1 + specPos[1])
    return pos[0], pos[1]
    # return specPos


def get_roi(x0, y0, roi_width, roi_height, theta, distance,
            pixel_size=0.172, chi=0):
    """
    Compute [X1,Y1,X2,Y2] coordinates of a roi defined by its center and sizes
    Args:
        x0: horizontal roi center
        y0: vertical roi center
        roi_width:
        roi_height:
        theta: angle of incicident (in °)
        distance : sample to detector distance in mm
        pixel_size: size of detector pixel in mm
        chi: angle between vertical axis and the sample normal in °

    Returns:
        [x1, y1, x2, y2]

    """
    x1 = x0 - roi_width / 2
    y1 = y0 - roi_height / 2
    x2 = x0 + roi_width / 2
    y2 = y0 + roi_height / 2
    disp = np.tan(2 * np.pi * theta / 180) * distance / pixel_size
    y2 -= disp
    y1 -= disp
    # shift roi according to the chi angle
    x1 += np.tan(np.deg2rad(chi)) * (y0 - y1)
    x2 += np.tan(np.deg2rad(chi)) * (y0 - y1)
    return [x1, y1, x2, y2]


def roi_is_on_gap(x0, y0, roi_width, roi_height, theta, distance,
                  pixelSize=0.172, chi=0):
    x1, y1, x2, y2 = get_roi(x0, y0, roi_width, roi_height, theta, distance,
                             pixel_size=pixelSize, chi=chi)
    gap_position = [[195, 211], [407, 423], [619, 635], [831, 847]]
    answer = False
    for gap in gap_position:
        if gap[0] <= y1 <= gap[1]:
            answer = True
            break
        if gap[0] <= y2 <= gap[1]:
            answer = True
            break
    return answer


def sum_over_roi(image, corners):
    """
    Sum 2D array over a given ROI with sub pixel accuracy.
        Args:
            image: 2D array
            corners: [x1,Y1, X2, Y2] (bottom left and top right corners)
        Returns:
            sum over the ROI

    """
    x1 = corners[0]
    y1 = corners[1]
    x2 = corners[2]
    y2 = corners[3]

    if y1.is_integer():
        j1 = int(y1)
    else:
        j1 = int(y1) + 1

    j2 = int(y2)

    if x1.is_integer():
        i1 = int(x1)
    else:
        i1 = int(x1) + 1

    i2 = int(x2)
    centerImage = image[j1:j2, i1:i2]
    sumCenter = centerImage.sum()

    bottomBorder = image[int(y1):j1, i1:i2]
    sumBottom = bottomBorder.sum()*(j1-y1)

    topBorder = image[j2:int(y2)+1, i1:i2]
    sumTop = topBorder.sum()*(y2-j2)

    # leftBorder = image[j1:j2, int(x1):i1]
    # sumLeft = leftBorder.sum()*(i1-x1)
    #
    # rightBorder = image[j1:j2, i2:i1]
    # sumRigth = rightBorder.sum()*(i1-x1)
    result = sumCenter + sumTop + sumBottom
    return result


def get_default_bins(x0: float, y0: float, xDim: int, yDim: int) -> int:
    """
    Compute the default number of bin for azimutal integration.
    Here, this number is the maximal distance (in pixels) of the beam center to the image edges
    Args:
        x0: horizontal beam center (in pixels)
        y0: vertical beam center (in pixels)
        xDim: horizontal size of the image (in pixels)
        yDim: vertical size of the image (in pixels)
    Returns:
        bins integer
    """
    bottom_left = x0**2 + y0**2
    bottom_right = (x0-xDim)**2 + y0**2
    upper_left = x0**2 + (y0-yDim)**2
    upper_right = (x0-xDim)**2 + (y0-yDim)**2
    lmax = np.max(np.array([bottom_left, bottom_right, upper_left, upper_right],
                           dtype=float)
                  )
    if lmax == bottom_left:
        if y0 / x0 * xDim > yDim:
            x_int = yDim / y0 * x0
            y_int = yDim
        else:
            x_int = xDim
            y_int = y0 / x0 * xDim
        l_int = x_int**2 + y_int**2
    elif lmax == bottom_right:
        if y0 * xDim / (xDim-x0) > yDim:
            x_int = xDim - yDim / y0 * (xDim-x0)
            y_int = yDim
        else:
            x_int = 0
            y_int = y0 * xDim / (xDim-x0)
        l_int = (x_int-xDim)**2 + y_int**2
    elif lmax == upper_left:
        if (y0 - yDim) / x0 * xDim + yDim < 0:
            x_int = - yDim * x0 / (y0 - yDim)
            y_int = 0
        else:
            x_int = xDim
            y_int = (y0 - yDim) / x0 * xDim + yDim
        l_int = x_int**2 + (y_int-yDim)**2
    elif lmax == upper_right:
        if (yDim - y0) / (xDim - x0) * -xDim + yDim < 0:
            x_int = -yDim * (xDim - x0) / (yDim - y0) + xDim
            y_int = 0
        else:
            x_int = 0
            y_int = (yDim - y0) / (xDim - x0) * -xDim + yDim
        l_int = (x_int-xDim)**2 + (y_int-xDim)**2
    else:
        raise ArithmeticError
    ldiag = min(lmax, l_int)**0.5
    return int(ldiag)

if __name__ == '__main__':
   import matplotlib.pyplot as plt
   from matplotlib import colors
   import time
   t0= time.time()
   qx, qy, qz, dqx, dqy, dqz = qMapWithResol((943,1000),64,64, 12,12, 3, 3, 5000,5000, 3,3, 5, 0.1)
   t1=time.time()
   print('%.2f s' % (t1-t0))
   dqsurq2 = (((2*qx*dqx)**2+2*(2*qy*dqy)**2+(2*qz*dqz)**2))**0.5
   # plt.imshow(dqsurq2, norm=colors.LogNorm())

   plt.imshow(dqy/qy, norm=colors.LogNorm())
   plt.show()
