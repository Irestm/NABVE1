from __future__ import annotations

import ctypes
import importlib.util
import os
import sys
from pathlib import Path

from core.logger import get_logger

logger = get_logger(__name__)

_LINUX_LIBRARIES: tuple[str, ...] = ("libcublasLt.so.12", "libcublas.so.12")
_WINDOWS_LIBRARIES: tuple[str, ...] = ("cublasLt64_12.dll", "cublas64_12.dll")


def _package_directory() -> Path | None:
    """The nvidia-cublas-cu12 package, installed only where there is an
    NVIDIA GPU (requirements-cuda.txt)."""
    try:
        spec = importlib.util.find_spec("nvidia.cublas")
    except (ImportError, ValueError):
        return None
    locations = list(spec.submodule_search_locations or []) if spec is not None else []
    return Path(locations[0]) if locations else None


def preload_cublas() -> bool:
    """ctranslate2 looks cuBLAS up by name on the system path, where a pip
    package is not; a library that is already loaded is found by name."""
    package = _package_directory()
    if package is None:
        return False
    if sys.platform == "win32":
        directory, names = package / "bin", _WINDOWS_LIBRARIES
        os.add_dll_directory(str(directory))
    else:
        directory, names = package / "lib", _LINUX_LIBRARIES
    try:
        for name in names:
            ctypes.CDLL(str(directory / name), mode=ctypes.RTLD_GLOBAL)
    except OSError:
        logger.warning("Could not load cuBLAS from %s; speech recognition may use the CPU", directory, exc_info=True)
        return False
    return True
