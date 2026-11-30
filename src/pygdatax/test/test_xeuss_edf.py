import shutil
import tempfile
import unittest
from pathlib import Path

import fabio
import nexusformat.nexus as nx

from pygdatax.cansas import edf2nxsas
from pygdatax.nxlib import build_nexus_from_edf
from pygdatax.xeuss_edf import normalize_header


DATA_DIR = Path(__file__).parents[3] / "example_data"
OLD_FILE = DATA_DIR / "xeuss_old" / "2018-10-25-TP_SAXS_0_22581.edf"
NEW_FILE = DATA_DIR / "xeuss_new" / "2026_11_29_AC_test_macro8spec_0_00001.edf"


class TestXeussEdf(unittest.TestCase):
    def test_normalize_header_supports_both_formats(self):
        cases = [
            (OLD_FILE, 0, 3600.0, 0.0),
            (NEW_FILE, 1, 10.0, 0.0),
        ]
        for path, run, count_time, temperature in cases:
            with self.subTest(path=path):
                header = normalize_header(fabio.open(path).header, str(path))
                self.assertEqual(int(header["run"]), run)
                self.assertEqual(float(header["count_time"]), count_time)
                self.assertEqual(float(header["Temperature"]), temperature)
                self.assertGreater(float(header["WaveLength"]), 0)

    def test_normalize_header_maps_new_field_names(self):
        header = normalize_header(
            {
                "title": "sample_00042.edf",
                "Wavelength": "1.54e-10",
                "ExposureTime": "12.5",
            }
        )

        self.assertEqual(header["run"], 42)
        self.assertEqual(header["WaveLength"], "1.54e-10")
        self.assertEqual(header["count_time"], "12.5")

    def test_edf2nxsas_converts_both_formats(self):
        cases = [
            (OLD_FILE, 22581, 3600.0, 1.5),
            (NEW_FILE, 1, 10.0, 1.5),
        ]
        with tempfile.TemporaryDirectory() as directory:
            for source, expected_run, expected_time, expected_thickness in cases:
                with self.subTest(source=source):
                    target = Path(directory) / source.name
                    shutil.copyfile(source, target)
                    output = edf2nxsas(str(target))

                    root = nx.nxload(output, mode="r")
                    try:
                        entry = root.entry0 if "entry0" in root else root.raw_data
                        self.assertEqual(int(entry.run), expected_run)
                        self.assertEqual(
                            float(entry.monitor.count_time), expected_time
                        )
                        self.assertEqual(
                            float(entry.sample.thickness), expected_thickness
                        )
                        self.assertEqual(
                            entry.instrument.detector0.data.shape, (1043, 981)
                        )
                    finally:
                        root.close()

    def test_legacy_converter_supports_both_formats(self):
        cases = [
            (OLD_FILE, 0, 3600.0, 1.0),
            (NEW_FILE, 1, 10.0, 1.5),
        ]
        with tempfile.TemporaryDirectory() as directory:
            for source, expected_run, expected_time, expected_thickness in cases:
                with self.subTest(source=source):
                    target = Path(directory) / source.name
                    shutil.copyfile(source, target)
                    build_nexus_from_edf(str(target))

                    root = nx.nxload(target.with_suffix(".nxs"), mode="r")
                    try:
                        self.assertEqual(int(root.entry0.run), expected_run)
                        self.assertEqual(
                            float(root.entry0.sample.count_time), expected_time
                        )
                        self.assertEqual(
                            float(root.entry0.sample.thickness), expected_thickness
                        )
                        self.assertEqual(
                            root.entry0.instrument.detector.data.shape, (1043, 981)
                        )
                    finally:
                        root.close()


if __name__ == "__main__":
    unittest.main()
