from __future__ import annotations

import sys
from dataclasses import dataclass
from types import ModuleType, SimpleNamespace
from typing import Any

import numpy as np
import pytest

from core.gpu_worker import operations
from core.gpu_worker.context import WorkerContext
from core.voice import whisper_engine


@dataclass
class _Segment:
    text: str


class _FakeWhisperModel:
    instances: list[_FakeWhisperModel] = []

    def __init__(self, model_size: str, device: str, compute_type: str, num_workers: int) -> None:
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self.num_workers = num_workers
        self.calls: list[tuple[np.ndarray, str | None]] = []
        _FakeWhisperModel.instances.append(self)

    def transcribe(self, audio: np.ndarray, **kwargs: Any) -> tuple[list[_Segment], SimpleNamespace]:
        self.calls.append((audio, kwargs.get("language")))
        return [_Segment(" привет "), _Segment("мир")], SimpleNamespace(language="ru", language_probability=0.9)


class _FakeTensor:
    def __init__(self, values: list[float]) -> None:
        self._values = values

    def detach(self) -> _FakeTensor:
        return self

    def cpu(self) -> _FakeTensor:
        return self

    def numpy(self) -> np.ndarray:
        return np.asarray(self._values, dtype=np.float64)


class _FakeSileroModel:
    def __init__(self) -> None:
        self.moved_to: list[object] = []
        self.tts_calls: list[dict[str, Any]] = []

    def to(self, device: object) -> None:
        self.moved_to.append(device)

    def apply_tts(self, text: str, speaker: str, sample_rate: int) -> _FakeTensor:
        self.tts_calls.append({"text": text, "speaker": speaker, "sample_rate": sample_rate})
        return _FakeTensor([0.1, -0.2, 0.3])


class _FakeTorch:
    def __init__(self, cuda_available: bool) -> None:
        self.cuda = SimpleNamespace(is_available=lambda: cuda_available)
        self.threads: list[int] = []
        self.importers: list[str] = []
        self.model = _FakeSileroModel()
        outer = self

        class _Importer:
            def __init__(self, path: str) -> None:
                outer.importers.append(path)

            def load_pickle(self, package: str, resource: str) -> _FakeSileroModel:
                assert (package, resource) == ("tts_models", "model")
                return outer.model

        self.package = SimpleNamespace(PackageImporter=_Importer)

    def set_num_threads(self, count: int) -> None:
        self.threads.append(count)

    def device(self, name: str) -> str:
        return f"device:{name}"


class _FakeSentenceTransformer:
    instances: list[_FakeSentenceTransformer] = []

    def __init__(self, model_name: str, device: str) -> None:
        self.model_name = model_name
        self.device = device
        self.encode_calls: list[tuple[list[str], bool]] = []
        _FakeSentenceTransformer.instances.append(self)

    def encode(self, texts: list[str], normalize_embeddings: bool, convert_to_numpy: bool) -> np.ndarray:
        self.encode_calls.append((texts, normalize_embeddings))
        return np.ones((len(texts), 3), dtype=np.float64)


@pytest.fixture(autouse=True)
def _reset_fakes() -> None:
    _FakeWhisperModel.instances = []
    _FakeSentenceTransformer.instances = []


def _install_ctranslate2(monkeypatch: pytest.MonkeyPatch, count: int | Exception) -> None:
    fake = ModuleType("ctranslate2")

    def get_cuda_device_count() -> int:
        if isinstance(count, Exception):
            raise count
        return count

    fake.get_cuda_device_count = get_cuda_device_count  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "ctranslate2", fake)


def _install_whisper(monkeypatch: pytest.MonkeyPatch) -> list[bool]:
    blocked: list[bool] = []
    fake = ModuleType("faster_whisper")
    fake.WhisperModel = _FakeWhisperModel  # type: ignore[attr-defined]

    def importer(block_torch_import: bool) -> ModuleType:
        blocked.append(block_torch_import)
        return fake

    monkeypatch.setattr(operations, "import_faster_whisper", importer)
    monkeypatch.setattr(whisper_engine, "import_faster_whisper", importer)
    return blocked


def _install_torch(monkeypatch: pytest.MonkeyPatch, cuda_available: bool) -> _FakeTorch:
    torch = _FakeTorch(cuda_available)
    monkeypatch.setattr(operations, "import_torch", lambda: torch)
    return torch


def _install_sentence_transformers(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = ModuleType("sentence_transformers")
    fake.SentenceTransformer = _FakeSentenceTransformer  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "sentence_transformers", fake)


def test_operations_registry_lists_every_operation() -> None:
    assert set(operations.OPERATIONS) == {
        "stt.load",
        "stt.transcribe",
        "tts.silero_load",
        "tts.silero",
        "embeddings.load",
        "embeddings.encode",
    }


def test_primary_device_is_cpu_without_gpu_permission(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(operations, "import_faster_whisper", lambda block_torch_import: pytest.fail("no probe"))

    assert operations.primary_device(WorkerContext(gpu_allowed=False)) == "cpu"


def test_primary_device_is_cuda_when_ctranslate2_sees_a_gpu(monkeypatch: pytest.MonkeyPatch) -> None:
    blocked = _install_whisper(monkeypatch)
    _install_ctranslate2(monkeypatch, 1)

    assert operations.primary_device(WorkerContext(gpu_allowed=True)) == "cuda"
    assert blocked == [True]


def test_primary_device_is_cpu_when_no_cuda_devices(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_whisper(monkeypatch)
    _install_ctranslate2(monkeypatch, 0)

    assert operations.primary_device(WorkerContext(gpu_allowed=True)) == "cpu"


def test_primary_device_falls_back_to_cpu_when_probe_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_whisper(monkeypatch)
    _install_ctranslate2(monkeypatch, RuntimeError("driver missing"))

    assert operations.primary_device(WorkerContext(gpu_allowed=True)) == "cpu"


def test_cuda_probe_result_is_cached_per_context(monkeypatch: pytest.MonkeyPatch) -> None:
    blocked = _install_whisper(monkeypatch)
    _install_ctranslate2(monkeypatch, 2)
    context = WorkerContext(gpu_allowed=True)

    operations.primary_device(context)
    operations.primary_device(context)

    assert blocked == [True]


def test_stt_load_creates_engine_on_cpu_when_requested(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_whisper(monkeypatch)
    _install_ctranslate2(monkeypatch, 1)

    result = operations.stt_load(WorkerContext(gpu_allowed=True), {"model_size": "small", "device": "cpu"})

    assert result == {"device": "cpu"}
    model = _FakeWhisperModel.instances[0]
    assert (model.model_size, model.device, model.compute_type) == ("small", "cpu", "int8")
    assert model.num_workers == operations.WHISPER_NUM_WORKERS


def test_stt_load_uses_cuda_for_auto_when_available(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_whisper(monkeypatch)
    _install_ctranslate2(monkeypatch, 1)

    result = operations.stt_load(WorkerContext(gpu_allowed=True), {"model_size": "small", "compute_type": "float16"})

    assert result == {"device": "cuda"}
    assert _FakeWhisperModel.instances[0].compute_type == "float16"


def test_stt_load_ignores_cuda_request_when_gpu_forbidden(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_whisper(monkeypatch)

    result = operations.stt_load(WorkerContext(gpu_allowed=False), {"model_size": "small", "device": "cuda"})

    assert result == {"device": "cpu"}


def test_stt_transcribe_reuses_cached_engine_and_reports_device(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_whisper(monkeypatch)
    context = WorkerContext(gpu_allowed=False)
    args: dict[str, Any] = {"model_size": "base", "audio": [0.0, 0.5, -0.5], "language": "ru"}

    first = operations.stt_transcribe(context, args)
    second = operations.stt_transcribe(context, args)

    assert first == {
        "text": "привет мир",
        "detected_language": "ru",
        "language_probability": 0.9,
        "device": "cpu",
    }
    assert second == first
    assert len(_FakeWhisperModel.instances) == 1
    audio, language = _FakeWhisperModel.instances[0].calls[0]
    assert audio.dtype == np.float32
    assert language == "ru"


def test_stt_transcribe_with_empty_audio_skips_the_model(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_whisper(monkeypatch)

    result = operations.stt_transcribe(WorkerContext(gpu_allowed=False), {"model_size": "base", "audio": []})

    assert result["text"] == ""
    assert result["detected_language"] is None
    assert _FakeWhisperModel.instances == []


def test_stt_transcribe_requires_model_size() -> None:
    with pytest.raises(KeyError):
        operations.stt_transcribe(WorkerContext(gpu_allowed=False), {"audio": [0.0]})


def test_tts_silero_loads_model_on_cpu_and_returns_float32(monkeypatch: pytest.MonkeyPatch) -> None:
    torch = _install_torch(monkeypatch, cuda_available=True)
    context = WorkerContext(gpu_allowed=False)
    args: dict[str, Any] = {
        "model_path": "/models/v4_ru.pt",
        "text": "привет",
        "speaker": "eugene",
        "sample_rate": 48000,
    }

    audio, sample_rate = operations.tts_silero(context, args)
    operations.tts_silero(context, args)

    assert sample_rate == 48000
    assert audio.dtype == np.float32
    assert np.allclose(audio, [0.1, -0.2, 0.3])
    assert torch.threads == [operations.SILERO_THREADS]
    assert torch.importers == ["/models/v4_ru.pt"]
    assert torch.model.moved_to == []
    assert torch.model.tts_calls[0] == {"text": "привет", "speaker": "eugene", "sample_rate": 48000}


def test_tts_silero_load_moves_model_to_cuda_when_available(monkeypatch: pytest.MonkeyPatch) -> None:
    torch = _install_torch(monkeypatch, cuda_available=True)

    operations.tts_silero_load(WorkerContext(gpu_allowed=True), {"model_path": "/models/v4_ru.pt"})

    assert torch.model.moved_to == ["device:cuda"]


def test_tts_silero_stays_on_cpu_when_torch_has_no_cuda(monkeypatch: pytest.MonkeyPatch) -> None:
    torch = _install_torch(monkeypatch, cuda_available=False)

    operations.tts_silero_load(WorkerContext(gpu_allowed=True), {"model_path": "/models/v4_ru.pt"})

    assert torch.model.moved_to == []


def test_torch_probe_failure_falls_back_to_cpu(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken() -> Any:
        raise RuntimeError("cuda init failed")

    monkeypatch.setattr(operations, "import_torch", broken)

    assert operations._torch_device(WorkerContext(gpu_allowed=True)) == "cpu"


def test_embeddings_encode_uses_cached_model_and_returns_float32(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_torch(monkeypatch, cuda_available=True)
    _install_sentence_transformers(monkeypatch)
    context = WorkerContext(gpu_allowed=True)

    operations.embeddings_load(context, {"model_name": "mini"})
    vectors = operations.embeddings_encode(context, {"model_name": "mini", "texts": ["a", 2], "normalize": 1})

    assert vectors.dtype == np.float32
    assert vectors.shape == (2, 3)
    assert len(_FakeSentenceTransformer.instances) == 1
    model = _FakeSentenceTransformer.instances[0]
    assert model.device == "cuda"
    assert model.encode_calls == [(["a", "2"], True)]


def test_embeddings_encode_defaults_to_no_normalisation_on_cpu(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_torch(monkeypatch, cuda_available=True)
    _install_sentence_transformers(monkeypatch)

    operations.embeddings_encode(WorkerContext(gpu_allowed=False), {"model_name": "mini", "texts": ["x"]})

    model = _FakeSentenceTransformer.instances[0]
    assert model.device == "cpu"
    assert model.encode_calls == [(["x"], False)]
