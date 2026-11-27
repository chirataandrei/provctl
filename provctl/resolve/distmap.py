"""Map an import name to the distribution(s) that provide it."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from importlib.metadata import packages_distributions

from provctl.naming import normalize

# Curated import-name -> distribution-name exceptions. Deliberately small and
# high-confidence: every entry here is a case where the normalization heuristic
# produces a name that either does not exist or belongs to a *different*
# project, which is the dangerous kind of wrong. A module whose heuristic name
# is already correct does not belong here.
CURATED_MAP: dict[str, tuple[str, ...]] = {
    "yaml": ("pyyaml",),
    "cv2": ("opencv-python",),
    "sklearn": ("scikit-learn",),
    "skimage": ("scikit-image",),
    "PIL": ("pillow",),
    "bs4": ("beautifulsoup4",),
    "dateutil": ("python-dateutil",),
    "dotenv": ("python-dotenv",),
    "jose": ("python-jose",),
    "magic": ("python-magic",),
    "serial": ("pyserial",),
    "usb": ("pyusb",),
    "OpenSSL": ("pyopenssl",),
    "Crypto": ("pycryptodome",),
    "Cryptodome": ("pycryptodomex",),
    "jwt": ("pyjwt",),
    "attr": ("attrs",),
    "google": ("protobuf",),
    "pkg_resources": ("setuptools",),
    "docx": ("python-docx",),
    "pptx": ("python-pptx",),
    "fitz": ("pymupdf",),
    "MySQLdb": ("mysqlclient",),
    "psycopg2": ("psycopg2-binary", "psycopg2"),
    "memcache": ("python-memcached",),
    "win32api": ("pywin32",),
    "win32com": ("pywin32",),
    "pythoncom": ("pywin32",),
    "gi": ("pygobject",),
    "cairo": ("pycairo",),
    "mpl_toolkits": ("matplotlib",),
    "ruamel": ("ruamel-yaml",),
    "grpc": ("grpcio",),
    "grpc_tools": ("grpcio-tools",),
    "pkg_config": ("pkgconfig",),
    "markdown_it": ("markdown-it-py",),
    "slugify": ("python-slugify",),
    "socks": ("pysocks",),
    "Xlib": ("python-xlib",),
    "nacl": ("pynacl",),
    "OpenGL": ("pyopengl",),
    "wx": ("wxpython",),
    "zmq": ("pyzmq",),
    "faiss": ("faiss-cpu", "faiss-gpu"),
    "cpuinfo": ("py-cpuinfo",),
    "ldap": ("python-ldap",),
    "snappy": ("python-snappy",),
}


class Confidence(str, Enum):
    """How the mapping was obtained. Reported with import findings."""

    INSTALLED = "installed"      # from the project's own environment
    CURATED = "curated"          # shipped exception map
    HEURISTIC = "heuristic"      # name normalization
    AMBIGUOUS = "ambiguous"      # several distributions provide this module
    UNKNOWN = "unknown"          # nothing provides it


@dataclass(frozen=True)
class Resolution:
    module: str
    candidates: tuple[str, ...]
    confidence: Confidence


def installed_packages_distributions() -> dict[str, tuple[str, ...]]:
    """Snapshot of `module -> distributions` for the running environment."""
    try:
        raw = packages_distributions()
    except Exception:
        return {}
    return {
        module: tuple(normalize(dist) for dist in dists)
        for module, dists in raw.items()
        if dists
    }


class DistributionResolver:
    def __init__(
        self,
        installed: dict[str, tuple[str, ...]] | None = None,
        overrides: dict[str, tuple[str, ...]] | None = None,
    ):
        # User overrides win over everything: they are the escape hatch for a
        # mapping we got wrong, and a tool that cannot be corrected gets
        # disabled rather than fixed.
        self._overrides = {k: tuple(normalize(v) for v in vs) for k, vs in (overrides or {}).items()}
        self._installed = installed if installed is not None else installed_packages_distributions()

    def resolve(self, module: str) -> Resolution:
        if module in self._overrides:
            candidates = self._overrides[module]
            return Resolution(
                module,
                candidates,
                Confidence.CURATED if len(candidates) == 1 else Confidence.AMBIGUOUS,
            )

        installed = self._installed.get(module)
        if installed:
            if len(installed) > 1:
                return Resolution(module, tuple(sorted(installed)), Confidence.AMBIGUOUS)
            return Resolution(module, installed, Confidence.INSTALLED)

        curated = CURATED_MAP.get(module)  # values are already normalized
        if curated:
            if len(curated) > 1:
                return Resolution(module, curated, Confidence.AMBIGUOUS)
            return Resolution(module, curated, Confidence.CURATED)

        # PEP 503 normalization already maps `_` to `-`.
        candidate = normalize(module)
        if not candidate:
            return Resolution(module, (), Confidence.UNKNOWN)
        return Resolution(module, (candidate,), Confidence.HEURISTIC)
