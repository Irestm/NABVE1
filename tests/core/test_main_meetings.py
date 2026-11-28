from __future__ import annotations

import dataclasses
from pathlib import Path
from typing import Any, Callable

import pytest
from fastapi.testclient import TestClient

import core.main as main_module
from core.config import settings
from core.main import app
from modules.meeting_recorder import service_layer as meeting_service_layer
from modules.meeting_recorder.domain import RecordingStatus, SummaryStatus, TranscriptStatus
from modules.meeting_recorder.uow import MeetingRecordingUnitOfWork

client: TestClient = TestClient(app)
AUTH: dict[str, str] = {"X-Assistant-Token": settings.api_token}
BASE: str = "/api/meetings/recordings"
OCTET: dict[str, str] = {**AUTH, "Content-Type": "application/octet-stream"}
DIR_PATH_BUG: str = (
    "BUG: modules/meeting_recorder/repository.py update() never persists dir_path, so "
    "service_layer.create_recording stores dir_path='' and every recording reads/writes raw.webm, "
    "audio.ogg, transcript.txt, summary.txt in the backend's CWD, shared across recordings; "
    "delete/size-limit rmtree('') removes nothing"
)


@pytest.fixture
def uow_factory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Callable[[], MeetingRecordingUnitOfWork]:
    db_path: Path = tmp_path / "assistant.db"
    stray_cwd: Path = tmp_path / "cwd"
    stray_cwd.mkdir()
    monkeypatch.chdir(stray_cwd)
    monkeypatch.setattr(meeting_service_layer, "MEETING_RECORDINGS_DIR", tmp_path / "meeting_recordings")

    def factory() -> MeetingRecordingUnitOfWork:
        return MeetingRecordingUnitOfWork(db_path)

    monkeypatch.setattr(main_module, "MeetingRecordingUnitOfWork", factory)
    return factory


def _create(label: str | None = None) -> int:
    response = client.post(BASE, json={"context_label": label}, headers=AUTH)
    assert response.status_code == 200
    recording_id: int = response.json()["id"]
    return recording_id


def _mutate(factory: Callable[[], MeetingRecordingUnitOfWork], recording_id: int, **changes: Any) -> Path:
    uow: MeetingRecordingUnitOfWork = factory()
    with uow:
        recording = uow.recordings.get(recording_id)
        assert recording is not None
        for key, value in changes.items():
            setattr(recording, key, value)
        uow.recordings.update(recording)
        uow.commit()
        return Path(recording.dir_path)


def test_create_allocates_directory_and_returns_id(uow_factory: Callable[[], MeetingRecordingUnitOfWork], tmp_path: Path) -> None:
    recording_id: int = _create("планёрка")

    assert (tmp_path / "meeting_recordings" / str(recording_id)).is_dir()
    response = client.get(f"{BASE}/{recording_id}", headers=AUTH)
    assert response.status_code == 200
    body: dict[str, Any] = response.json()
    assert body["status"] == "uploading"
    assert body["context_label"] == "планёрка"
    assert body["size_bytes"] == 0


@pytest.mark.xfail(reason=DIR_PATH_BUG, strict=True)
def test_append_chunks_are_written_to_raw_file_in_order(
    uow_factory: Callable[[], MeetingRecordingUnitOfWork], tmp_path: Path
) -> None:
    recording_id: int = _create()

    first = client.post(f"{BASE}/{recording_id}/chunk", content=b"abc", headers=OCTET)
    second = client.post(f"{BASE}/{recording_id}/chunk", content=b"defg", headers=OCTET)

    assert first.status_code == 200
    assert first.json() == {"size_bytes": 3}
    assert second.json() == {"size_bytes": 7}
    raw: Path = tmp_path / "meeting_recordings" / str(recording_id) / "raw.webm"
    assert raw.read_bytes() == b"abcdefg"


@pytest.mark.xfail(reason=DIR_PATH_BUG, strict=True)
def test_chunks_of_two_recordings_are_kept_separate(uow_factory: Callable[[], MeetingRecordingUnitOfWork]) -> None:
    first: int = _create()
    second: int = _create()

    client.post(f"{BASE}/{first}/chunk", content=b"first", headers=OCTET)
    client.post(f"{BASE}/{second}/chunk", content=b"second", headers=OCTET)

    first_dir: Path = _mutate(uow_factory, first)
    second_dir: Path = _mutate(uow_factory, second)
    assert first_dir != second_dir
    assert (first_dir / "raw.webm").read_bytes() == b"first"
    assert (second_dir / "raw.webm").read_bytes() == b"second"


def test_append_chunk_status_size_counts_bytes(uow_factory: Callable[[], MeetingRecordingUnitOfWork]) -> None:
    recording_id: int = _create()

    client.post(f"{BASE}/{recording_id}/chunk", content=b"abc", headers=OCTET)
    client.post(f"{BASE}/{recording_id}/chunk", content=b"defg", headers=OCTET)

    assert client.get(f"{BASE}/{recording_id}", headers=AUTH).json()["size_bytes"] == 7


def test_append_chunk_to_missing_recording_is_400(uow_factory: Callable[[], MeetingRecordingUnitOfWork]) -> None:
    response = client.post(f"{BASE}/999/chunk", content=b"abc", headers=OCTET)

    assert response.status_code == 400


def test_append_chunk_with_non_integer_id_is_422(uow_factory: Callable[[], MeetingRecordingUnitOfWork]) -> None:
    response = client.post(f"{BASE}/abc/chunk", content=b"abc", headers=OCTET)

    assert response.status_code == 422


def test_append_chunk_after_finish_is_400(uow_factory: Callable[[], MeetingRecordingUnitOfWork]) -> None:
    recording_id: int = _create()
    client.post(f"{BASE}/{recording_id}/finish", json={}, headers=AUTH)

    response = client.post(f"{BASE}/{recording_id}/chunk", content=b"abc", headers=OCTET)

    assert response.status_code == 400


def test_append_chunk_over_request_ceiling_is_413(
    uow_factory: Callable[[], MeetingRecordingUnitOfWork], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(main_module, "settings", dataclasses.replace(settings, meeting_recording_max_size_bytes=4))
    recording_id: int = _create()

    response = client.post(f"{BASE}/{recording_id}/chunk", content=b"0123456789", headers=OCTET)

    assert response.status_code == 413
    assert not (tmp_path / "meeting_recordings" / str(recording_id) / "raw.webm").exists()


@pytest.mark.xfail(reason=DIR_PATH_BUG, strict=True)
def test_append_chunk_over_cumulative_limit_is_413_and_marks_error(
    uow_factory: Callable[[], MeetingRecordingUnitOfWork], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    original: Callable[..., int] = meeting_service_layer.append_chunk

    def limited(uow: MeetingRecordingUnitOfWork, recording_id: int, chunk: bytes) -> int:
        return original(uow, recording_id, chunk, max_size_bytes=5)

    monkeypatch.setattr(main_module.meeting_service_layer, "append_chunk", limited)
    recording_id: int = _create()
    assert client.post(f"{BASE}/{recording_id}/chunk", content=b"abc", headers=OCTET).status_code == 200

    response = client.post(f"{BASE}/{recording_id}/chunk", content=b"def", headers=OCTET)

    assert response.status_code == 413
    status = client.get(f"{BASE}/{recording_id}", headers=AUTH).json()
    assert status["status"] == "error"
    assert not (tmp_path / "meeting_recordings" / str(recording_id)).exists()


def test_finish_moves_recording_to_processing_with_mic_only(uow_factory: Callable[[], MeetingRecordingUnitOfWork]) -> None:
    recording_id: int = _create()
    client.post(f"{BASE}/{recording_id}/chunk", content=b"abc", headers=OCTET)

    response = client.post(f"{BASE}/{recording_id}/finish", json={"mic_only": True}, headers=AUTH)

    assert response.status_code == 200
    body: dict[str, Any] = response.json()
    assert body["status"] == "processing"
    assert body["mic_only"] is True
    assert body["size_bytes"] == 3


def test_finish_twice_is_400(uow_factory: Callable[[], MeetingRecordingUnitOfWork]) -> None:
    recording_id: int = _create()
    assert client.post(f"{BASE}/{recording_id}/finish", json={}, headers=AUTH).status_code == 200

    response = client.post(f"{BASE}/{recording_id}/finish", json={}, headers=AUTH)

    assert response.status_code == 400


def test_finish_missing_recording_is_400(uow_factory: Callable[[], MeetingRecordingUnitOfWork]) -> None:
    response = client.post(f"{BASE}/999/finish", json={}, headers=AUTH)

    assert response.status_code == 400


def test_finish_with_invalid_body_is_422(uow_factory: Callable[[], MeetingRecordingUnitOfWork]) -> None:
    recording_id: int = _create()

    response = client.post(f"{BASE}/{recording_id}/finish", json={"mic_only": "maybe"}, headers=AUTH)

    assert response.status_code == 422


def test_get_missing_recording_is_404(uow_factory: Callable[[], MeetingRecordingUnitOfWork]) -> None:
    assert client.get(f"{BASE}/999", headers=AUTH).status_code == 404


def test_list_returns_all_recordings(uow_factory: Callable[[], MeetingRecordingUnitOfWork]) -> None:
    first: int = _create("a")
    second: int = _create("b")

    response = client.get(BASE, headers=AUTH)

    assert response.status_code == 200
    assert sorted(item["id"] for item in response.json()) == sorted([first, second])


def test_transcript_is_404_until_done_then_returns_file_text(
    uow_factory: Callable[[], MeetingRecordingUnitOfWork],
) -> None:
    recording_id: int = _create()
    assert client.get(f"{BASE}/{recording_id}/transcript", headers=AUTH).status_code == 404

    dir_path: Path = _mutate(uow_factory, recording_id, transcript_status=TranscriptStatus.DONE)
    (dir_path / "transcript.txt").write_text("Привет, команда.", encoding="utf-8")

    response = client.get(f"{BASE}/{recording_id}/transcript", headers=AUTH)

    assert response.status_code == 200
    assert response.json() == {"text": "Привет, команда."}


def test_summary_is_404_until_done_then_returns_file_text(
    uow_factory: Callable[[], MeetingRecordingUnitOfWork],
) -> None:
    recording_id: int = _create()
    _mutate(uow_factory, recording_id, summary_status=SummaryStatus.GENERATING)
    assert client.get(f"{BASE}/{recording_id}/summary", headers=AUTH).status_code == 404

    dir_path: Path = _mutate(uow_factory, recording_id, summary_status=SummaryStatus.DONE)
    (dir_path / "summary.txt").write_text("Итоги: всё хорошо.", encoding="utf-8")

    response = client.get(f"{BASE}/{recording_id}/summary", headers=AUTH)

    assert response.status_code == 200
    assert response.json() == {"text": "Итоги: всё хорошо."}


def test_transcript_and_summary_of_missing_recording_are_404(
    uow_factory: Callable[[], MeetingRecordingUnitOfWork],
) -> None:
    assert client.get(f"{BASE}/999/transcript", headers=AUTH).status_code == 404
    assert client.get(f"{BASE}/999/summary", headers=AUTH).status_code == 404


def test_audio_served_only_when_ready(uow_factory: Callable[[], MeetingRecordingUnitOfWork]) -> None:
    recording_id: int = _create()
    dir_path: Path = _mutate(uow_factory, recording_id, status=RecordingStatus.PROCESSING)
    (dir_path / "audio.ogg").write_bytes(b"OggS-partial")
    assert client.get(f"{BASE}/{recording_id}/audio", headers=AUTH).status_code == 404

    _mutate(uow_factory, recording_id, status=RecordingStatus.READY)
    response = client.get(f"{BASE}/{recording_id}/audio", params={"token": settings.api_token})

    assert response.status_code == 200
    assert response.content == b"OggS-partial"
    assert response.headers["content-type"] == "audio/ogg"


@pytest.mark.xfail(reason=DIR_PATH_BUG, strict=True)
def test_delete_idle_recording_removes_row_and_directory(
    uow_factory: Callable[[], MeetingRecordingUnitOfWork], tmp_path: Path
) -> None:
    recording_id: int = _create()

    response = client.delete(f"{BASE}/{recording_id}", headers=AUTH)

    assert response.status_code == 200
    assert response.json() == {"deleted": True, "pending": False}
    assert not (tmp_path / "meeting_recordings" / str(recording_id)).exists()
    assert client.get(f"{BASE}/{recording_id}", headers=AUTH).status_code == 404


def test_delete_while_processing_is_deferred(uow_factory: Callable[[], MeetingRecordingUnitOfWork]) -> None:
    recording_id: int = _create()
    client.post(f"{BASE}/{recording_id}/finish", json={}, headers=AUTH)

    response = client.delete(f"{BASE}/{recording_id}", headers=AUTH)

    assert response.status_code == 200
    assert response.json() == {"deleted": False, "pending": True}
    assert client.get(f"{BASE}/{recording_id}", headers=AUTH).status_code == 200


def test_delete_missing_recording_is_404(uow_factory: Callable[[], MeetingRecordingUnitOfWork]) -> None:
    assert client.delete(f"{BASE}/999", headers=AUTH).status_code == 404


def test_http_layer_never_invokes_transcription_or_summary(
    uow_factory: Callable[[], MeetingRecordingUnitOfWork], monkeypatch: pytest.MonkeyPatch
) -> None:
    def forbidden(*args: object, **kwargs: object) -> None:
        raise AssertionError("background job must not run inside a request")

    monkeypatch.setattr(meeting_service_layer, "process_next", forbidden)
    monkeypatch.setattr(meeting_service_layer, "transcribe_next", forbidden)
    recording_id: int = _create()
    client.post(f"{BASE}/{recording_id}/chunk", content=b"abc", headers=OCTET)

    response = client.post(f"{BASE}/{recording_id}/finish", json={}, headers=AUTH)

    assert response.status_code == 200
