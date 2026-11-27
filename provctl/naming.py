"""Name normalization, shared by every layer that compares package names."""

from __future__ import annotations

import re
from functools import cache

from packaging.utils import canonicalize_name


@cache
def normalize(name: str) -> str:
    """PEP 503 normalized distribution name (lowercase, runs of -_. -> -)."""
    try:
        return canonicalize_name(name)
    except Exception:
        # canonicalize_name is strict about some inputs; fall back to the
        # documented regex rather than raising out of a lookup path.
        return re.sub(r"[-_.]+", "-", name).lower()
