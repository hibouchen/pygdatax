from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Iterable

import nexusformat.nexus as nx

from pygdatax.instruments import sans


def _decode_nexus_str(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, bytes):
        return value.decode(errors="ignore").strip()
    if isinstance(value, str):
        return value.strip()
    try:
        # common in some files: [b"..."] or numpy arrays with a single element
        if hasattr(value, "__len__") and len(value) == 1:
            return _decode_nexus_str(value[0])
    except Exception:
        pass
    return str(value).strip()


def _get_first_existing(root: nx.NXroot, paths: Iterable[str]) -> Any | None:
    for p in paths:
        try:
            return root[p]
        except Exception:
            continue
    return None


def _select_entry_key(root: nx.NXroot) -> str:
    if "entry0" in root and isinstance(root["entry0"], nx.NXentry):
        return "entry0"

    entry_keys: list[tuple[int, str]] = []
    for k in root.keys():
        if not isinstance(root[k], nx.NXentry):
            continue
        if k.startswith("entry"):
            try:
                entry_keys.append((int(k.replace("entry", "")), k))
            except Exception:
                continue
    if entry_keys:
        entry_keys.sort()
        return entry_keys[-1][1]

    # fallback: first NXentry
    for k in root.keys():
        if isinstance(root[k], nx.NXentry):
            return k

    raise KeyError("No NXentry found in file")


def extract_sans_metadata(file: str, *, detector_number: int = 0) -> dict[str, Any]:
    """
    Extract sample name + (distance, wavelength, collimation) from a NeXus file.

    Returns a dict with keys:
      - sample_name (str)
      - distance_mm (float | None)
      - wavelength_A (float | None)
      - collimation_mm (float | None)
    """
    root = nx.nxload(file, mode="r")
    try:
        entry_key = _select_entry_key(root)
        entry = root[entry_key]

        sample_name = None
        for p in (f"{entry_key}/sample/name", f"{entry_key}/title"):
            node = _get_first_existing(root, [p])
            if node is not None and hasattr(node, "nxdata"):
                sample_name = _decode_nexus_str(node.nxdata)
                if sample_name:
                    break
        if not sample_name:
            sample_name = os.path.splitext(os.path.basename(file))[0]

        det = None
        try:
            det = entry.instrument[f"detector{detector_number}"]
        except Exception:
            pass

        distance_mm = None
        if det is not None:
            try:
                distance_mm = float(det.distance.nxdata)
            except Exception:
                distance_mm = None
        if distance_mm is None:
            node = _get_first_existing(
                root,
                [
                    f"{entry_key}/instrument/detector{detector_number}/distance",
                    f"{entry_key}/instrument/detector/distance",
                ],
            )
            if node is not None and hasattr(node, "nxdata"):
                try:
                    distance_mm = float(node.nxdata)
                except Exception:
                    distance_mm = None

        wavelength_A = None
        node = _get_first_existing(
            root,
            [
                f"{entry_key}/instrument/source/incident_wavelength",
                f"{entry_key}/instrument/source/wavelength",
                f"{entry_key}/instrument/velocity_selector/wavelength",
                f"{entry_key}/instrument/monochromator/wavelength",
            ],
        )
        if node is not None and hasattr(node, "nxdata"):
            try:
                wavelength_A = float(node.nxdata)
            except Exception:
                wavelength_A = None

        collimation_mm = None
        node = _get_first_existing(
            root,
            [
                f"{entry_key}/instrument/collimator/length",
                f"{entry_key}/instrument/collimator/collimation_length",
                f"{entry_key}/instrument/collimator/distance",
            ],
        )
        if node is not None and hasattr(node, "nxdata"):
            try:
                collimation_mm = float(node.nxdata)
            except Exception:
                collimation_mm = None

        # Heuristic unit normalization: many files store distances in mm.
        # If a distance is suspiciously small (< 50), assume meters and convert to mm.
        if distance_mm is not None and 0 < distance_mm < 50:
            distance_mm *= 1000.0
        if collimation_mm is not None and 0 < collimation_mm < 50:
            collimation_mm *= 1000.0

        return {
            "sample_name": sample_name,
            "distance_mm": distance_mm,
            "wavelength_A": wavelength_A,
            "collimation_mm": collimation_mm,
        }
    finally:
        root.close()


def _within_tol(a: float | None, b: float | None, tol: float) -> bool:
    if a is None or b is None:
        return a is b
    return abs(a - b) <= tol


@dataclass
class _ConfigBucket:
    distance_mm: float | None
    wavelength_A: float | None
    collimation_mm: float | None
    scattering_files: list[str] = field(default_factory=list)
    transmission_files: list[str] = field(default_factory=list)
    unknown_files: list[str] = field(default_factory=list)
    _n: int = 0

    def add(self, file: str, kind: str | None, meta: dict[str, Any]) -> None:
        if kind == "scattering":
            self.scattering_files.append(file)
        elif kind == "transmission":
            self.transmission_files.append(file)
        else:
            self.unknown_files.append(file)

        self._n += 1
        # update representative values with a running mean (only when both are not None)
        for key in ("distance_mm", "wavelength_A", "collimation_mm"):
            v = meta.get(key)
            cur = getattr(self, key)
            if v is None or cur is None:
                continue
            setattr(self, key, cur + (float(v) - cur) / self._n)


def build_sans_measurement_table(
    directory: str,
    *,
    recursive: bool = True,
    extensions: tuple[str, ...] = (".nxs", ".hdf", ".h5", ".hdf5"),
    detector_number: int = 0,
    distance_tol_mm: float = 10.0,
    wavelength_tol_A: float = 0.05,
    collimation_tol_mm: float = 20.0,
    classify: bool = True,
    paths: str = "relative",
    on_error: str = "skip",
) -> list[dict[str, Any]]:
    """
    Build a table grouping raw SANS files by sample name and measurement configuration.

    A configuration is defined by (detector distance, wavelength, collimation length),
    grouped using tolerances to absorb motor backlash/mechanical play.

    Args:
        directory: folder containing raw files.
        recursive: scan subfolders too.
        extensions: file extensions to include.
        detector_number: detector index used for distance and beamstop detection.
        distance_tol_mm, wavelength_tol_A, collimation_tol_mm: matching tolerances.
        classify: if True, classify files as 'scattering' vs 'transmission' using beamstop detection.
        paths: 'relative' (to directory) or 'absolute'.

    Returns:
        List of rows. Each row contains:
          sample, config_id, distance_mm, wavelength_A, collimation_mm,
          scattering_files, transmission_files, unknown_files
    """
    directory = os.path.abspath(directory)
    if paths not in ("relative", "absolute"):
        raise ValueError("paths must be 'relative' or 'absolute'")
    if on_error not in ("skip", "raise"):
        raise ValueError("on_error must be 'skip' or 'raise'")

    file_paths: list[str] = []
    if recursive:
        for root_dir, _, files in os.walk(directory):
            for fn in files:
                if fn.lower().endswith(tuple(e.lower() for e in extensions)):
                    file_paths.append(os.path.join(root_dir, fn))
    else:
        for fn in os.listdir(directory):
            p = os.path.join(directory, fn)
            if os.path.isfile(p) and fn.lower().endswith(tuple(e.lower() for e in extensions)):
                file_paths.append(p)

    file_paths.sort()

    by_sample: dict[str, list[_ConfigBucket]] = {}

    for fp in file_paths:
        try:
            meta = extract_sans_metadata(fp, detector_number=detector_number)
        except Exception:
            if on_error == "raise":
                raise
            continue
        sample = meta["sample_name"]
        configs = by_sample.setdefault(sample, [])

        kind = None
        if classify:
            try:
                kind = sans.detect_measurement_type(fp, detector_number=detector_number)
            except Exception:
                kind = None

        matched = None
        for cfg in configs:
            if (
                _within_tol(meta["distance_mm"], cfg.distance_mm, distance_tol_mm)
                and _within_tol(meta["wavelength_A"], cfg.wavelength_A, wavelength_tol_A)
                and _within_tol(meta["collimation_mm"], cfg.collimation_mm, collimation_tol_mm)
            ):
                matched = cfg
                break

        if matched is None:
            matched = _ConfigBucket(
                distance_mm=meta["distance_mm"],
                wavelength_A=meta["wavelength_A"],
                collimation_mm=meta["collimation_mm"],
            )
            configs.append(matched)

        store_path = fp
        if paths == "relative":
            try:
                store_path = os.path.relpath(fp, directory)
            except Exception:
                store_path = fp
        matched.add(store_path, kind, meta)

    rows: list[dict[str, Any]] = []
    for sample, configs in sorted(by_sample.items(), key=lambda kv: kv[0]):
        for config_id, cfg in enumerate(configs):
            rows.append(
                {
                    "sample": sample,
                    "config_id": config_id,
                    "distance_mm": cfg.distance_mm,
                    "wavelength_A": cfg.wavelength_A,
                    "collimation_mm": cfg.collimation_mm,
                    "scattering_files": sorted(cfg.scattering_files),
                    "transmission_files": sorted(cfg.transmission_files),
                    "unknown_files": sorted(cfg.unknown_files),
                }
            )
    return rows


def write_sans_measurement_table_xlsx(rows: list[dict[str, Any]], output_file: str) -> None:
    """
    Write the measurement table to an Excel file (XLSX).
    """
    import openpyxl as xl

    wb = xl.Workbook()
    ws = wb.active
    ws.title = "SANS table"

    headers = [
        "sample",
        "config_id",
        "distance_mm",
        "wavelength_A",
        "collimation_mm",
        "n_scattering",
        "n_transmission",
        "n_unknown",
        "scattering_files",
        "transmission_files",
        "unknown_files",
    ]
    ws.append(headers)

    for r in rows:
        scattering_files = r["scattering_files"]
        transmission_files = r["transmission_files"]
        unknown_files = r["unknown_files"]
        ws.append(
            [
                r["sample"],
                r["config_id"],
                r["distance_mm"],
                r["wavelength_A"],
                r["collimation_mm"],
                len(scattering_files),
                len(transmission_files),
                len(unknown_files),
                "\n".join(scattering_files),
                "\n".join(transmission_files),
                "\n".join(unknown_files),
            ]
        )

    wb.save(output_file)


def generate_sans_measurement_table_xlsx(
    directory: str,
    output_file: str,
    *,
    recursive: bool = True,
    extensions: tuple[str, ...] = (".nxs", ".hdf", ".h5", ".hdf5"),
    detector_number: int = 0,
    distance_tol_mm: float = 10.0,
    wavelength_tol_A: float = 0.05,
    collimation_tol_mm: float = 20.0,
    classify: bool = True,
    paths: str = "relative",
    on_error: str = "skip",
) -> list[dict[str, Any]]:
    """
    Convenience wrapper: build the table and write it to an XLSX file.

    Returns the rows (same as `build_sans_measurement_table`).
    """
    rows = build_sans_measurement_table(
        directory,
        recursive=recursive,
        extensions=extensions,
        detector_number=detector_number,
        distance_tol_mm=distance_tol_mm,
        wavelength_tol_A=wavelength_tol_A,
        collimation_tol_mm=collimation_tol_mm,
        classify=classify,
        paths=paths,
        on_error=on_error,
    )
    write_sans_measurement_table_xlsx(rows, output_file)
    return rows
