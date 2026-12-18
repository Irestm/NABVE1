from __future__ import annotations

import ctypes
from pathlib import Path

import pytest

from core.gpu_worker import cuda_libraries


def test_without_the_package_nothing_is_loaded(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cuda_libraries, "_package_directory", lambda: None)

    assert cuda_libraries.preload_cublas() is False


def test_libraries_are_loaded_by_full_path_in_dependency_order(monkeypatch: pytest.MonkeyPatch) -> None:
    loaded: list[str] = []
    monkeypatch.setattr(cuda_libraries.sys, "platform", "linux")
    monkeypatch.setattr(cuda_libraries, "_package_directory", lambda: Path("/packages/nvidia/cublas"))
    monkeypatch.setattr(ctypes, "CDLL", lambda path, mode: loaded.append(path))

    assert cuda_libraries.preload_cublas() is True
    assert loaded == ["/packages/nvidia/cublas/lib/libcublasLt.so.12", "/packages/nvidia/cublas/lib/libcublas.so.12"]


def test_a_broken_library_leaves_the_cpu(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(path: str, mode: int) -> None:
        raise OSError("bad ELF")

    monkeypatch.setattr(cuda_libraries.sys, "platform", "linux")
    monkeypatch.setattr(cuda_libraries, "_package_directory", lambda: Path("/packages/nvidia/cublas"))
    monkeypatch.setattr(ctypes, "CDLL", broken)

    assert cuda_libraries.preload_cublas() is False
