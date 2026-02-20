import os
import unittest

from pygdatax.instruments import sans


class TestMeasurementType(unittest.TestCase):
    def test_detect_transmission_vs_scattering(self):
        repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))

        transmission_file = os.path.join(repo_root, "example_data", "SANSONE", "sans2023n002080.nxs")
        scattering_file = os.path.join(repo_root, "example_data", "SANSLLB", "S1_P_PB_25_2mm_concat.nxs")
        if not (os.path.exists(transmission_file) and os.path.exists(scattering_file)):
            self.skipTest("example_data files missing in this checkout")

        self.assertEqual(sans.detect_measurement_type(transmission_file), "transmission")
        self.assertEqual(sans.detect_measurement_type(scattering_file), "scattering")


if __name__ == "__main__":
    unittest.main()
