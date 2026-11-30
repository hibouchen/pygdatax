"""Compatibility helpers for Xeuss EDF headers."""

from __future__ import annotations

import os
import re
from collections.abc import Mapping


def normalize_header(header: Mapping[str, object], filename: str | None = None) -> dict:
    """Return a Xeuss header using the legacy canonical field names.

    Recent Xeuss files use ``ExposureTime`` instead of ``count_time`` and no
    longer contain ``run`` or ``Temperature``.  Keeping the aliases here lets
    the EDF consumers support both generations without format checks spread
    throughout the package.
    """
    normalized = dict(header)

    if "WaveLength" not in normalized and "Wavelength" in normalized:
        normalized["WaveLength"] = normalized["Wavelength"]
    if "count_time" not in normalized and "ExposureTime" in normalized:
        normalized["count_time"] = normalized["ExposureTime"]

    title = str(normalized.get("title") or os.path.basename(filename or ""))
    normalized["title"] = title
    normalized.setdefault("Comment", os.path.splitext(title)[0])
    normalized.setdefault("Temperature", 0.0)

    if "run" not in normalized:
        match = re.search(r"(\d+)(?=\.edf$|$)", title, flags=re.IGNORECASE)
        normalized["run"] = int(match.group(1)) if match else 0

    return normalized
