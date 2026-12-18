from __future__ import annotations

import sys
from dataclasses import dataclass
from types import ModuleType, SimpleNamespace
from typing import Any

import numpy as np
import pytest

from core.voice import whisper_engine
from core.voice.transcription import EMPTY_TRANSCRIPTION
from core.voice.whisper_engine import WhisperEngine, is_cuda_library_error

_REAL_IMPORT_FASTER_WHISPER = whisper_engine.import_faster_whisper


@dataclass
class _Segment:
    text: str


class _FakeModel:
    instances: list[_FakeModel] = []
    failures: list[BaseException] = []

    def __init__(self, model_size: str, device: str, compute_type: str, num_workers: int) -> None:
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self.num_workers = num_workers
        self.calls: list[dict[str, Any]] = []
        _FakeModel.instances.append(self)

    def transcribe(self, audio: np.ndarray, **kwargs: Any) -> tuple[list[_Segment], SimpleNamespace]:
        self.calls.append(kwargs)
        if _FakeModel.failures:
            raise _FakeModel.failures.pop(0)
        language = kwargs.get("language") or "en"
        return [_Segment("  hello "), _Segment(" world  ")], SimpleNamespace(
            language=language, language_probability=0.75
        )


@pytest.fixture(autouse=True)
def fake_faster_whisper(monkeypatch: pytest.MonkeyPatch) -> list[bool]:
    _FakeModel.instances = []
    _FakeModel.failures = []
    imports: list[bool] = []
    module = ModuleType("faster_whisper")
    module.WhisperModel = _FakeModel  # type: ignore[attr-defined]

    def importer(block_torch_import: bool) -> ModuleType:
        imports.append(block_torch_import)
        return module

    monkeypatch.setattr(whisper_engine, "import_faster_whisper", importer)
    return imports


def _audio() -> np.ndarray:
    return np.full(1600, 0.1, dtype=np.float32)


def test_cpu_device_forces_int8_compute_type() -> None:
    engine = WhisperEngine("small", "cpu", "float16")

    engine.load()

    model = _FakeModel.instances[0]
    assert (model.model_size, model.device, model.compute_type, model.num_workers) == ("small", "cpu", "int8", 1)
    assert engine.device == "cpu"
    assert engine.model_size == "small"


def test_cuda_device_keeps_requested_compute_type_and_workers(fake_faster_whisper: list[bool]) -> None:
    engine = WhisperEngine("medium", "cuda", "float16", num_workers=2, block_torch_import=True)

    engine.load()

    model = _FakeModel.instances[0]
    assert (model.device, model.compute_type, model.num_workers) == ("cuda", "float16", 2)
    assert fake_faster_whisper == [True]


def test_model_is_loaded_lazily_and_only_once() -> None:
    engine = WhisperEngine("small", "cpu", "int8")
    assert _FakeModel.instances == []

    engine.transcribe(_audio())
    engine.transcribe(_audio())
    engine.load()

    assert len(_FakeModel.instances) == 1


def test_transcribe_joins_stripped_segments_and_reports_language() -> None:
    engine = WhisperEngine("small", "cpu", "int8")

    result = engine.transcribe(_audio())

    assert result.text == "hello world"
    assert result.detected_language == "en"
    assert result.language_probability == 0.75


def test_language_hint_is_passed_with_decoding_options() -> None:
    engine = WhisperEngine("small", "cpu", "int8")

    result = engine.transcribe(_audio(), "ru")

    assert result.detected_language == "ru"
    assert _FakeModel.instances[0].calls == [
        {
            "language": "ru",
            "beam_size": 5,
            "vad_filter": True,
            "condition_on_previous_text": False,
            "initial_prompt": None,
        }
    ]


def test_no_language_hint_means_autodetect() -> None:
    engine = WhisperEngine("small", "cpu", "int8")

    engine.transcribe(_audio())

    assert _FakeModel.instances[0].calls[0]["language"] is None


def test_empty_audio_returns_empty_result_without_loading_model() -> None:
    engine = WhisperEngine("small", "cpu", "int8")

    result = engine.transcribe(np.zeros(0, dtype=np.float32))

    assert result is EMPTY_TRANSCRIPTION
    assert _FakeModel.instances == []


def test_missing_faster_whisper_raises_helpful_runtime_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def missing(block_torch_import: bool) -> ModuleType:
        raise ImportError("No module named 'faster_whisper'")

    monkeypatch.setattr(whisper_engine, "import_faster_whisper", missing)
    engine = WhisperEngine("small", "cpu", "int8")

    with pytest.raises(RuntimeError, match="pip install faster-whisper"):
        engine.load()


def test_cuda_library_error_falls_back_to_cpu_and_retries() -> None:
    _FakeModel.failures = [RuntimeError("Library libcublas.so.12 is not found or cannot be loaded")]
    engine = WhisperEngine("small", "cuda", "float16")

    result = engine.transcribe(_audio(), "ru")

    assert result.text == "hello world"
    assert engine.device == "cpu"
    assert [(m.device, m.compute_type) for m in _FakeModel.instances] == [("cuda", "float16"), ("cpu", "int8")]


def test_after_fallback_engine_stays_on_cpu() -> None:
    _FakeModel.failures = [RuntimeError("cuDNN failed to initialize")]
    engine = WhisperEngine("small", "cuda", "float16")

    engine.transcribe(_audio())
    engine.transcribe(_audio())

    assert len(_FakeModel.instances) == 2
    assert engine.device == "cpu"


def test_non_cuda_runtime_error_on_gpu_is_not_swallowed() -> None:
    _FakeModel.failures = [RuntimeError("out of memory")]
    engine = WhisperEngine("small", "cuda", "float16")

    with pytest.raises(RuntimeError, match="out of memory"):
        engine.transcribe(_audio())
    assert engine.device == "cuda"


def test_cuda_like_error_on_cpu_is_reraised() -> None:
    _FakeModel.failures = [RuntimeError("libcuda.so not found")]
    engine = WhisperEngine("small", "cpu", "int8")

    with pytest.raises(RuntimeError, match="libcuda"):
        engine.transcribe(_audio())
    assert len(_FakeModel.instances) == 1


def test_non_runtime_model_exception_propagates() -> None:
    _FakeModel.failures = [ValueError("bad audio shape")]
    engine = WhisperEngine("small", "cuda", "float16")

    with pytest.raises(ValueError, match="bad audio shape"):
        engine.transcribe(_audio())
    assert engine.device == "cuda"


def test_cuda_error_twice_raises_after_single_fallback() -> None:
    _FakeModel.failures = [RuntimeError("cublas error"), RuntimeError("cublas error again")]
    engine = WhisperEngine("small", "cuda", "float16")

    with pytest.raises(RuntimeError, match="again"):
        engine.transcribe(_audio())
    assert engine.device == "cpu"


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("Library libcublas.so.12 is not found", True),
        ("Could not load library cudnn_ops_infer64_8.dll", True),
        ("CUDA driver version is insufficient", True),
        ("libcuda.so.1: cannot open shared object file", True),
        ("CUDA out of memory", False),
        ("unexpected token", False),
    ],
)
def test_is_cuda_library_error(message: str, expected: bool) -> None:
    assert is_cuda_library_error(RuntimeError(message)) is expected


def test_import_faster_whisper_blocks_torch_only_during_import(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[object] = []
    monkeypatch.delitem(sys.modules, "torch", raising=False)
    monkeypatch.delitem(sys.modules, "faster_whisper", raising=False)

    class _Finder:
        def find_spec(self, name: str, path: object = None, target: object = None) -> None:
            if name == "faster_whisper":
                seen.append(sys.modules.get("torch", "absent"))
                raise ImportError("stop real import")
            return None

    monkeypatch.setattr(sys, "meta_path", [_Finder(), *sys.meta_path])

    with pytest.raises(ImportError, match="stop real import"):
        _REAL_IMPORT_FASTER_WHISPER(True)

    assert seen == [None]
    assert "torch" not in sys.modules


def test_import_faster_whisper_does_not_block_torch_when_not_asked(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[object] = []
    monkeypatch.delitem(sys.modules, "torch", raising=False)
    monkeypatch.delitem(sys.modules, "faster_whisper", raising=False)

    class _Finder:
        def find_spec(self, name: str, path: object = None, target: object = None) -> None:
            if name == "faster_whisper":
                seen.append(sys.modules.get("torch", "absent"))
                raise ImportError("stop real import")
            return None

    monkeypatch.setattr(sys, "meta_path", [_Finder(), *sys.meta_path])

    with pytest.raises(ImportError):
        _REAL_IMPORT_FASTER_WHISPER(False)

    assert seen == ["absent"]


def test_import_faster_whisper_returns_already_imported_module(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = ModuleType("faster_whisper")
    monkeypatch.setitem(sys.modules, "faster_whisper", fake)

    assert _REAL_IMPORT_FASTER_WHISPER(True) is fake


def test_the_hint_of_the_spoken_language_is_given_to_the_model() -> None:
    engine = WhisperEngine("small", "cpu", "int8")

    engine.transcribe(_audio(), "ru", {"ru": "Команды", "en": "Commands"})
    engine.transcribe(_audio(), "de", {"ru": "Команды", "en": "Commands"})

    assert [call["initial_prompt"] for call in _FakeModel.instances[0].calls] == ["Команды", None]


def test_an_unknown_language_is_detected_before_a_hint_is_chosen(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(_FakeModel, "detect_language", lambda self, audio, vad_filter: ("uk", 0.6, []), raising=False)
    engine = WhisperEngine("small", "cpu", "int8")

    result = engine.transcribe(_audio(), None, {"ru": "Команды", "uk": "Команди"})

    call = _FakeModel.instances[0].calls[0]
    assert (call["language"], call["initial_prompt"]) == ("uk", "Команди")
    assert (result.detected_language, result.language_probability) == ("uk", 0.6)
