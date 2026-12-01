"""Release qualification for pure-Python packages."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("pkgflight")
except PackageNotFoundError:
    __version__ = None
