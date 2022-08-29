from pygdatax import flib
from pygdatax import nxlib
import numpy as np
import os
import fabio
import nexusformat.nexus as nx


def get_detector_number(root):
    """
    count the number of detectors pressent with the NXinstument field of nexus files
    Args:
        root:

    Returns:
        nDet: integer number of detectors

    """
    nDet = 0
    entry_key = None
    for key in root.keys():
        if isinstance(root[key], nx.NXentry):
            entry_key = key
    if entry_key is None:
        raise KeyError('No NXentry found within the file')
    entry = root[entry_key]
    inst_key = None
    for key in entry.keys():
        if isinstance(entry[key], nx.NXinstrument):
            inst_key = key
    if inst_key is None:
        raise KeyError('No NXinstrument found within file')

    path = entry_key + '/' + inst_key
    instrument = root[path]
    for key in instrument.keys():
        if isinstance(instrument[key], nx.NXdetector):
            nDet += 1
    if nDet == 0:
        raise KeyError('No NXdetector found within file')
    return nDet


def get_default_reduction_parameters(root):
    """
    Return the default parameters for azimutal integration stored within the NXroot object for the three detectors.
    These parameters are the beam center position and the default number of bins for each detector.

    The default bin nubre if defined as the diagonal length for the central detector and the number of tubes for the
    wide angle detectors.
    Args:
        root: NXroot

    Returns:
        parameters dictionnary e.g. {'x0':[x0_0, ..., x0_n], 'y0':[y0_0, ..., y0_n],
                                    'bins':[bins_0, ..., bins_n],
                                    }
        n is the number of detectors
    """
    x0 = []
    y0 = []
    bins = []
    entry = root[nxlib.get_last_entry_key(root)]
    for i in range(get_detector_number(root)):
        x = entry.instrument['detector' + str(i) + '/beam_center_x'].nxdata
        y = entry.instrument['detector' + str(i) + '/beam_center_y'].nxdata
        xDim = entry.instrument['detector' + str(i) + '/data'].shape[1]
        yDim = entry.instrument['detector' + str(i) + '/data'].shape[0]
        bins.append(flib.get_default_bins(x, y, xDim, yDim))
        x0.append(x)
        y0.append(y)
    dic = {'x0': x0,
           'y0': y0,
           'bins': bins
           }
    return dic


@nxlib.treatment_function(output_file=True)
def make_reduction_package(output_file: str,
                           dark_file: str = None, empty_cell_file: str = None, direct_beam_file: str = None,
                           water_file: str = None,
                           mask_files: list = None,
                           x0: list = [],
                           y0: list = [],
                           bins: list = [],
                           ):
    # put parameter as a list
    if type(x0) != list:
        x0 = list(x0)
    if type(y0) != list:
        y0 = list(y0)
    if type(mask_files) != list:
        mask_files = list(mask_files)
    if bins != list:
        bins = list(bins)

    root = nx.NXroot()
    root.save(output_file, mode='w')
    nDet = 0
    if dark_file is not None:
        dark_root = nx.nxload(dark_file, mode='r')
        nDet = get_detector_number(dark_root)
        nxlib.copy_entry(root, dark_root, 'dark', 'entry0')
        dark_root.close()
        def_params = get_default_reduction_parameters(dark_root)

    if empty_cell_file is not None:
        ec_root = nx.nxload(empty_cell_file, mode='r')
        nDet = get_detector_number(ec_root)
        nxlib.copy_entry(root, ec_root, 'empty cell', 'entry0')
        ec_root.close()
        def_params = get_default_reduction_parameters(ec_root)

    if direct_beam_file is not None:
        db_root = nx.nxload(direct_beam_file, mode='r')
        nDet = get_detector_number(db_root)
        nxlib.copy_entry(root, dark_root, 'empty beam', 'entry0')
        db_root.close()
        def_params = get_default_reduction_parameters(db_root)

    if water_file is not None:
        water_root = nx.nxload(water_file, mode='r')
        nDet = get_detector_number(water_root)
        nxlib.copy_entry(root, water_root, 'water', 'entry0')
        water_root.close()
        def_params = get_default_reduction_parameters(water_root)

    params_entry = nx.NXgroup()
    root.insert(params_entry, name='parameters')
    # check that lists have the same length
    if not all(len(i) == nDet for i in [x0, y0, mask_files, bins]):
        raise ValueError('not all list have the same length as the number of detector')

    for i in range(nDet):
        detector = nx.NXgroup()
        params_entry.insert(detector, name='detector'+str(i))
        if mask_files[i] is not None:
            mask_data = fabio.open(mask_files[i]).data
        else:
            mask_data = None
        detector.insert(nx.NXfield(mask_data), name='mask')
        if x0[i] is None:
            detector.insert(nx.NXfield(def_params['x0'][i]), name='beam_center_x')
        else:
            detector.insert(nx.NXfield(x0[i]), name='beam_center_x')
        if y0[i] is None:
            detector.insert(nx.NXfield(def_params['y0'][i]), name='beam_center_y')
        else:
            detector.insert(nx.NXfield(y0[i]), name='beam_center_y')
        if bins[i] is None:
            detector.insert(nx.NXfield(def_params['bins'][i]), name='bins')
        else:
            detector.insert(nx.NXfield(bins[i]), name='bins')
    root.close()



# TODO : finish that
@nxlib.treatment_function(new_entry=True)
def reduction2D(root: nx.NXroot, sub_file: str = None, norm_file: str = None,
                thickness: float = None, transmission: float = None, distance: list = [None, None, None]) -> object:
    """
    Subtract and normalize the sans 2D spectra according to Brûlet, A., Lairez, D., Lapp, A., & Cotton, J. P. (2007). Improvement of data treatment in small-angle neutron scattering. Journal of Applied Crystallography, 40(1), 165-177.
    The resulting spectra is a 2D spectra
    Args:
        root:
        sub_file (str): substraction package file
        norm_file (str): normalization package file
        thickness (float): sample thickness
        transmission (float): sample transmisssion
        distance (list): list of detector distances

    Returns:

    """
    entry = root[nxlib.get_last_entry_key(root)]

    def delta(u, a):
        if u == 1:
            v = 1
        else:
            v = (1 - x ** a) / (-a * np.log(x))
        return v

    def tr_theta(t, angle):
        if t == 1:
            t_th = 1
        else:
            t_th = t * (t ** (1 - 1 / np.cos(angle)) - 1) / (np.log(t) * (1 - 1 / np.cos(angle)))
        return t_th

    if transmission is None:
        transmission = entry.sample.transmission.nxdata
        # if transmission == 0:
        #     entry.sample.transmission = 1.0
    else:
        entry.sample.transmission = transmission
    if thickness is None:
        thickness = entry.sample.thickness.nxdata
    else:
        entry.sample.thickness = thickness

    for i in range(get_detector_number(root)):
        distance_key = 'instrument/detector' + str(i) + '/distance'
        if distance[i] is None:
            distance[i] = entry[distance_key].nxdata
        else:
            entry[distance_key].nxdata = distance[i]

        i_sample = root['entry0/data'+str(i)]
        i_sample.nxerrors = nx.NXfield(np.sqrt(np.abs(i_sample.data.nxdata)))
        monitor_sample = root['entry0/monitor/integral'].nxdata
        time_sample = root['entry0/instrument/detector'+str(i)+'/count_time'].nxdata
        shape = i_sample.nxsignal.nxdata.shape

        # uncack the substraction package file
        default_params = get_default_reduction_parameters(root)
        if sub_file is not None:
            sub_root = nx.nxload(sub_file, mode='rw')
            if 'dark' in sub_root:
                i_dark = sub_root['dark/data'+str(i)]
                # i_dark.nxerrors = np.zeros(shape)
                i_dark.nxerrors = nx.NXfield(np.sqrt(np.abs(i_dark.data.nxdata)))
                # monitor_dark = sub_root['dark/monitor3/integral'].nxdata
                time_dark = sub_root['dark/instrument/detector'+str(i)+'/count_time'].nxdata
            else:
                i_dark = nx.NXdata(nx.NXfield(np.zeros(shape), name='i_dark'))
                i_dark.nxerrors = np.zeros(shape)
                # monitor_dark = 1
                time_dark = 1
            if 'empty cell' in sub_root:
                i_ec = sub_root['empty cell/data'+str(i)]
                i_ec.nxerrors = nx.NXfield(np.sqrt(np.abs(i_ec.nxsignal.nxdata)))
                monitor_ec = sub_root['empty cell/monitor/integral'].nxdata
                time_ec = sub_root['empty cell/instrument/detector'+str(i)+'/count_time'].nxdata
                trans_ec = sub_root['empty cell/sample/transmission'].nxdata
            else:
                i_ec = nx.NXdata(nx.NXfield(np.zeros(shape), name='i_ec'))
                i_ec.nxerrors = np.zeros(shape)
                monitor_ec = 1
                time_ec = 1
                trans_ec = 1
            if 'empty beam' in sub_root:
                i_eb = sub_root['empty beam/data'+str(i)]
                i_eb.nxerrors = nx.NXfield(np.sqrt(np.abs(i_eb.data.nxdata)))
                monitor_eb = sub_root['empty beam/monitor/integral'].nxdata
                time_eb = sub_root['empty beam/instrument/detector'+str(i)+'/count_time'].nxdata
            else:
                i_eb = nx.NXdata(nx.NXfield(np.zeros(shape), name='i_eb'))
                i_eb.nxerrors = np.zeros(shape)
                monitor_eb = 1
                time_eb = 1

            # centers for regroupement
            if 'beam_center_x' in sub_root['parameters/detector'+str(i)]:
                x0 = sub_root['parameters/detector'+str(i)+'/beam_center_x'].nxdata
                entry['instrument/detector'+str(i)+'/beam_center_x'] = x0
            else:
                x0 = default_params['x0']
            if 'beam_center_y' in sub_root['parameters/detector'+str(i)]:
                y0 = sub_root['parameters/detector'+str(i)+'/beam_center_y'].nxdata
                entry['instrument/detector' + str(i) + '/beam_center_y'] = y0
            else:
                y0 = default_params['y0']
        else:
            i_dark = nx.NXdata(nx.NXfield(np.zeros(shape), name='i_dark'))
            i_dark.nxerrors = np.zeros(shape)
            # monitor_dark = 1
            time_dark = 1
            i_ec = nx.NXdata(nx.NXfield(np.zeros(shape), name='i_ec'))
            i_ec.nxerrors = np.zeros(shape)
            monitor_ec = 1
            time_ec = 1
            trans_ec = 1
            i_eb = nx.NXdata(nx.NXfield(np.zeros(shape), name='i_eb'))
            i_eb.nxerrors = np.zeros(shape)
            monitor_eb = 1
            time_eb = 1
            x0 = default_params['x0']
            y0 = default_params['y0']

        x_pixel_size = entry['instrument/detector' + str(i) + '/x_pixel_size'].nxdata
        y_pixel_size = entry['instrument/detector' + str(i) + '/y_pixel_size'].nxdata
        solid_angle = x_pixel_size * y_pixel_size / (distance[i] ** 2)
        y, x = np.indices(shape, dtype='float')
        y = (y - y0) * y_pixel_size
        x = (x - x0) * x_pixel_size
        r = np.sqrt(x ** 2 + y ** 2)
        theta = np.arctan(r / distance[i])

        if monitor_eb == 1:  # no empty beam
            fb = nx.NXdata(nx.NXfield(np.zeros(shape), name='i_eb'))
            fb.nxerrors = np.zeros(shape)
        else:
            fb = i_eb - i_dark*time_eb/time_dark
            fb /= monitor_eb
        trans_ec = trans_ec ** 0.5
        if monitor_ec == 1 and time_ec == 1 and trans_ec == 1:  # no empty cell given
            z_fec = nx.NXdata(nx.NXfield(np.zeros_like(i_sample.nxsignal), name='z_fec'))
            z_fec.nxerrors = np.zeros_like(i_sample.nxsignal)
        else:
            z_fec = (i_ec - i_dark*time_ec/time_dark) / monitor_ec - fb * np.power(trans_ec, 2 / np.cos(theta))
            z_fec /= trans_ec ** (1 / np.cos(theta)) * (trans_ec + tr_theta(trans_ec, theta))

        # substarct the contributions
        fs = (i_sample - i_dark*time_sample/time_dark) / monitor_sample
        fs -= fb * trans_ec ** (2 / np.cos(theta)) * transmission ** (1 / np.cos(theta))
        fs -= z_fec * tr_theta(trans_ec, theta) * ((transmission * trans_ec) ** (1 / np.cos(theta)) +
                                                   trans_ec * transmission)
        fs /= tr_theta(transmission, theta) * trans_ec * trans_ec ** (1 / np.cos(theta)) * 0.1 * thickness
        fs /= solid_angle
        fs /= np.cos(theta) ** 3
        # normalization by water
        if norm_file:
            if os.path.exists(norm_file):
                norm_root = nx.nxload(norm_file, mode='r')
                if 'water_substracted' in norm_root.keys():
                    i_water = norm_root['water_substracted/data'+str(i)]
                else:
                    norm_root.close()
                    treat_normalization_package(norm_file)
                    norm_root = nx.nxload(norm_file, mode='r')
                    i_water = norm_root['water_substracted/data' + str(i)]
                fs /= i_water
            else:
                print('normalization file not found')
        del entry['data'+str(i)]
        entry['data'+str(i)] = fs
        entry['data'].attrs['units'] = r'cm^{-1}'
        # set q component andi their standard deviation
        x1 = entry['instrument/collimator/source_aperture_x'].nxdata/2
        y1 = entry['instrument/collimator/source_aperture_y'].nxdata/2
        x2 = entry['instrument/collimator/snout_diameter'].nxdata/2
        y2 = entry['instrument/collimator/snout_diameter'].nxdata/2
        dc = entry['instrument/collimator/collimation_length'].nxdata
        wavelength = entry['instrument/velocity_selector/wavelength'].nxdata
        # convert fwhm to standard deviation
        dlsurl = entry['instrument/velocity_selector/wavelength_spread'].nxdata / 2.355
        qx, qy, qz, dqx, dqy, dqz = flib.qMapWithResol(shape, x0, y0, x1, x2, y1, y2, dc, distance,
                                                       x_pixel_size, y_pixel_size,
                                                       wavelength, dlsurl)


        # q_scale(root.file_name, distance=distance, new_entry=False)
    return