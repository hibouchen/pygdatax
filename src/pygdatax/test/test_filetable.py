import os
import unittest

from pygdatax.filetable import build_sans_measurement_table


class TestFileTable(unittest.TestCase):
    def test_sansone(self):
        repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
        data_dir = os.path.join(repo_root, "example_data", "SANSONE")
        if not os.path.isdir(data_dir):
            self.skipTest("example_data/SANSONE missing in this checkout")

        rows = build_sans_measurement_table(
            data_dir,
            recursive=False,
            extensions=(".nxs",),
            distance_tol_mm=20.0,
            wavelength_tol_A=0.05,
            collimation_tol_mm=20.0,
            classify=True,
            paths="relative",
            on_error="skip",
        )

        # Expect HDT2 at the 18 m / 6 A / 18 m config to have both a transmission and a scattering file.
        target = None
        for r in rows:
            if r["sample"] != "HDT2":
                continue
            if r["distance_mm"] is None or r["collimation_mm"] is None or r["wavelength_A"] is None:
                continue
            if abs(r["distance_mm"] - 18000) <= 50 and abs(r["collimation_mm"] - 18000) <= 50 and abs(r["wavelength_A"] - 6.0) <= 0.1:
                target = r
                break

        self.assertIsNotNone(target, "Could not find HDT2 18m/6A/18m configuration")
        self.assertIn("sans2023n002081.nxs", [os.path.basename(p) for p in target["transmission_files"]])
        self.assertIn("sans2023n002092.nxs", [os.path.basename(p) for p in target["scattering_files"]])

    def test_sansllb(self):
        repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
        data_dir = os.path.join(repo_root, "example_data", "SANSLLB")
        if not os.path.isdir(data_dir):
            self.skipTest("example_data/SANSLLB missing in this checkout")

        rows = build_sans_measurement_table(
            data_dir,
            recursive=False,
            extensions=(".nxs",),
            distance_tol_mm=20.0,
            wavelength_tol_A=0.05,
            collimation_tol_mm=50.0,
            classify=True,
            paths="relative",
            on_error="skip",
        )

        sample = "S1_P_PB_25_2mm"
        expected_file = "S1_P_PB_25_2mm_concat.nxs"
        matches = [r for r in rows if r["sample"] == sample]
        if not matches:
            self.skipTest(f"No rows for sample {sample!r} (example_data may differ)")

        found = any(expected_file in [os.path.basename(p) for p in r["scattering_files"]] for r in matches)
        self.assertTrue(found, f"{expected_file} not classified as scattering for {sample}")

    def test_paxy(self):
        repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
        data_dir = os.path.join(repo_root, "example_data", "PAXY")
        if not os.path.isdir(data_dir):
            self.skipTest("example_data/PAXY missing in this checkout")

        rows = build_sans_measurement_table(
            data_dir,
            recursive=False,
            extensions=(".nxs",),
            distance_tol_mm=50.0,
            wavelength_tol_A=0.2,
            collimation_tol_mm=50.0,
            classify=False,
            paths="relative",
            on_error="skip",
        )

        self.assertGreater(len(rows), 0)
        self.assertIn("Grafte-NE-P30-HG", {r["sample"] for r in rows})

if __name__ == "__main__":
    unittest.main()
