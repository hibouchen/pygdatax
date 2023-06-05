import unittest
unittest.TestLoader.sortTestMethodsUsing = None
from pygdatax import cansas
from pygdatax.instruments import sans
import nexusformat.nexus as nx

import os


class TestSansOneTreatment(unittest.TestCase):

    def setUp(self) -> None:
        self.directory = os.path.abspath('../../../example_data/SANSONE')
        self.prefix = 'sans2023n00'
        self.extension = '.hdf'
        fileList = os.listdir(self.directory)
        self.fileList = []
        for file in fileList:
            if file.endswith('.hdf'):
                self.fileList.append(file)
        self.standards = dict()
        # GQ MQ TPQ
        self.standards['FD_trans'] = ['2086', '2086', '2086']
        self.standards['FD_center'] = ['2133', '2129', '2086']
        self.standards['B4C'] = [['2107', '2083'], ['2098', '2083'], ['2087', '2083']]
        self.standards['EC'] = [['2109', '2085'], ['2100', '2085'], ['2089', '2085']]
        # self.standards['H2O'] = [['2108', '2112'], ['2099', '2112'], ['2088', '2112']]
        self.standards['H2O'] = [['2108', '2112'], ['2099', '2112'], [None, None]]
        self.sample = dict()
        self.sample['HDT2'] = [['2111', '2081'],
                                      ['2096', '2081'],
                                      ['2092', '2081']
                               ]
        self.mask_file = ['mask_GQ.edf', 'mask_MQ.edf', 'mask_PQ.edf']
        self.norm_file = ['norm_GQ.nxs', 'norm_MQ.nxs', 'norm_GQ.nxs']
        self.sub_file = ['sous_GQ.nxs', 'sous_MQ.nxs', 'sous_PQ.nxs']

    def test_a_paxy2nxsas(self):
        for file in os.listdir(self.directory):
            if file.endswith('.nxs'):
                os.remove(os.path.join(self.directory, file))
        # for file in self.fileList:
        #     try:
        #         cansas.convert2nxsas(os.path.join(self.directory, file))
        #     except:
        #         print('file %s not converted' % (file))
        for key in self.sample:
            for i in range(len(self.sample[key])):
                scatt = self.prefix + self.sample[key][i][0] + self.extension
                trans = self.prefix + self.sample[key][i][1] + self.extension
                cansas.convert2nxsas(os.path.join(self.directory, scatt))
                cansas.convert2nxsas(os.path.join(self.directory, trans))
        for key in self.standards:
            for files in self.standards[key]:
                if type(files) == list:
                    for f in files:
                        if f is not None:
                            cansas.convert2nxsas(os.path.join(self.directory, 'sans2023n00' + f + '.hdf'))
                else:
                    if files is not None:
                        cansas.convert2nxsas(os.path.join(self.directory, 'sans2023n00' + files + '.hdf'))

    def test_b_transmission(self):
        for key in self.standards:
            if key != 'FD_trans' and key != 'FD_center':
                for i in range(len(self.standards[key])):
                    scatt = self.standards[key][i][0]
                    trans = self.standards[key][i][1]
    #
                    if scatt and trans:
                        scatt_file_path = os.path.join(self.directory, self.prefix + scatt + '.nxs')
                        trans_file_path = os.path.join(self.directory, self.prefix + self.standards[key][i][1] + '.nxs')
                        fd_trans_file = os.path.join(self.directory, self.prefix + self.standards['FD_trans'][i] + '.nxs')
                        sans.set_transmission(scatt_file_path, trans_file=trans_file_path,
                                              direct_beam_file=fd_trans_file,
                                              roi=[59, 59, 69, 69])
                        fd_center_file = os.path.join(self.directory,
                                                     self.prefix + self.standards['FD_center'][i] + '.nxs')
                        x0, y0 = sans.find_direct_beam(fd_center_file, roi=[59, 59, 69, 69])
                        sans.set_beam_center(scatt_file_path, x0=x0, y0=y0, detector_number=0)

        for key in self.sample:
            for i in range(len(self.sample[key])):
                scatt = self.sample[key][i][0]
                trans = self.sample[key][i][1]
                fd_trans = self.standards['FD_trans'][i]
                fd_center = self.standards['FD_center'][i]
                scatt_file_path = os.path.join(self.directory, self.prefix + scatt + '.nxs')
                trans_file_path = os.path.join(self.directory, self.prefix + trans + '.nxs')
                fd_trans_file = os.path.join(self.directory, self.prefix + fd_trans + '.nxs')
                fd_center_file = os.path.join(self.directory, self.prefix + fd_center + '.nxs')
                x0, y0 = sans.find_direct_beam(fd_center_file, roi=[59, 59, 69, 69])
                sans.set_beam_center(scatt_file_path, x0=x0, y0=y0, detector_number=0)
                sans.set_transmission(scatt_file_path, trans_file=trans_file_path,
                                      direct_beam_file=fd_trans_file,
                                      roi=[59, 59, 69, 69])

    def test_c_make_sub_package(self):
        #
        package_name = self.sub_file
        for i in range(3):
            dark = os.path.join(self.directory, self.prefix + self.standards['B4C'][i][0]+'.nxs')
            ec = os.path.join(self.directory, self.prefix + self.standards['EC'][i][0]+'.nxs')
            root_ec = nx.nxload(ec, mode='r')
            x0 = root_ec.entry0.instrument.detector0.beam_center_x.nxdata
            y0 = root_ec.entry0.instrument.detector0.beam_center_y.nxdata
            if self.mask_file[i]:
                mask_path = os.path.join(self.directory, self.mask_file[i])
            else:
                mask_path = None
            sans.make_reduction_package(os.path.join(self.directory, package_name[i]),
                                        dark_file=dark,
                                        empty_beam_file=None,
                                        empty_cell_file=ec,
                                        x0=x0,
                                        y0=y0,
                                        mask_files=mask_path
                                        )

    def test_d_make_norm_package(self):
        package_name = self.norm_file
        for i in range(3):
            dark = os.path.join(self.directory, self.prefix + self.standards['B4C'][i][0] + '.nxs')
            ec = os.path.join(self.directory, self.prefix + self.standards['EC'][i][0] + '.nxs')
            if self.standards['H2O'][i][0]:
                h2o = os.path.join(self.directory, self.prefix + self.standards['H2O'][i][0] + '.nxs')
                root_ec = nx.nxload(ec, mode='r')
                x0 = root_ec.entry0.instrument.detector0.beam_center_x.nxdata
                y0 = root_ec.entry0.instrument.detector0.beam_center_y.nxdata
                if self.mask_file[i]:
                    mask_path = os.path.join(self.directory, self.mask_file[i])
                else:
                    mask_path = None
                sans.make_reduction_package(os.path.join(self.directory, package_name[i]),
                                            dark_file=dark,
                                            empty_beam_file=None,
                                            empty_cell_file=ec,
                                            water_file=h2o,
                                            x0=x0,
                                            y0=y0,
                                            mask_files=mask_path
                                            )

    def test_e_reduction2D(self):
        for key in self.sample:
            for i in range(len(self.sample[key])):
                norm_file = [os.path.join(self.directory, i) for i in self.norm_file]
                sub_file = os.path.join(self.directory, self.sub_file[i])
                scat_file = os.path.join(self.directory, self.prefix + self.sample[key][i][0] + '.nxs')
                if os.path.exists(str(norm_file)):
                    sans.reduction2D(scat_file, sub_file=sub_file, norm_file=norm_file)
                else:
                    # sans.reduction2D(scat_file, sub_file=sub_file, norm_file=os.path.join(self.directory, 'norm_MQ.nxs'))
                    sans.reduction2D(scat_file, sub_file=sub_file, norm_file=os.path.join(self.directory, 'norm_MQ.nxs'))

    def test_f_azimutal(self):
        for key in self.sample:
            for i in range(len(self.sample[key])):
                scat_file = os.path.join(self.directory, self.prefix + self.sample[key][i][0] + '.nxs')
                sans.azimutal_integration(scat_file)

    def test_g_normalization_factor(self):
        norm_factor = [1, 1 , 15]
        for key in self.sample:
            for i in range(len(self.sample[key])):
                sans.normalization_factor(os.path.join(self.directory, self.prefix + self.sample[key][i][0]+'.nxs'),
                                          factor=norm_factor[i])

    def test_red_tabale(self):
        os.chdir(self.directory)
        sans.treat_table('redAuto_table.xlsx', prefix=self.prefix)
    # def test_h_cuts(self):
    #     xmin = [0.002, 0.015, 0.03, 0.1]
    #     xmax = [0.017, 0.04, 0.08 , 0.4]
    #     for key in self.sample:
    #         for i in range(len(self.sample[key])):
    #             scat_file = os.path.join(self.directory, self.sample[key][i][0] + '.nxs')
    #             sans.cut(scat_file,xmin=xmin[i], xmax=xmax[i], detector_number=0)
    #
    #
    # def test_i_concat(self):
    #     for key in self.sample:
    #         fileList = []
    #         for i in range(len(self.sample[key])):
    #             scat_file = os.path.join(self.directory, self.sample[key][i][0] + '.nxs')
    #             fileList.append(scat_file)
    #         output_file = os.path.join(self.directory, key + '_concat.nxs')
    #         sans.concat(output_file, *fileList)

if __name__ == '__main__':
    unittest.TestLoader.sortTestMethodsUsing = None
    # suite = unittest.TestSuite()
    # unittest.runner.TextTestRunner.run(TestPaxyTreatment.test_paxy2nxsas)
    # suite.addTest(TestPaxyTreatment('test_paxy2nxsas'))
    # suite.addTest(TestPaxyTreatment('test_transmission'))
    # suite.addTest(TestPaxyTreatment('test_make_reduction_package'))
    # suite.addTest(TestPaxyTreatment('test_reduction2D'))
    # runner = unittest.TextTestRunner(failfast=True)
    # runner.run(suite())
    unittest.main()
