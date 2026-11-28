from __future__ import annotations

from pathlib import Path

import pytest

from core.safe_paths import safe_child_path


def test_plain_name_stays_inside_base(tmp_path: Path) -> None:
    assert safe_child_path(tmp_path, "song.mp3", "attachment") == tmp_path.resolve() / "song.mp3"


def test_empty_name_uses_fallback(tmp_path: Path) -> None:
    assert safe_child_path(tmp_path, "", "upload") == tmp_path.resolve() / "upload"
    assert safe_child_path(tmp_path, None, "upload") == tmp_path.resolve() / "upload"


@pytest.mark.parametrize(
    ("filename", "expected"),
    [
        ("../x", "x"),
        ("..\\x", "x"),
        ("../../plugins/evil.py", "evil.py"),
        ("..\\..\\plugins\\evil.py", "evil.py"),
        ("/etc/passwd", "passwd"),
        ("C:\\Windows\\system32\\evil.dll", "evil.dll"),
        ("sub/dir/file.txt", "file.txt"),
    ],
)
def test_directory_components_are_stripped(tmp_path: Path, filename: str, expected: str) -> None:
    result = safe_child_path(tmp_path, filename, "upload")

    assert result == tmp_path.resolve() / expected
    assert result.parent == tmp_path.resolve()


@pytest.mark.parametrize("filename", [".", "..", "../", "..\\", "foo/..", "/", "\\", "  ", "a\x00b"])
def test_unsafe_names_are_rejected(tmp_path: Path, filename: str) -> None:
    with pytest.raises(ValueError):
        safe_child_path(tmp_path, filename, "upload")


def test_empty_name_without_fallback_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        safe_child_path(tmp_path, "", "")


def test_symlink_pointing_outside_base_is_rejected(tmp_path: Path) -> None:
    base = tmp_path / "base"
    base.mkdir()
    outside = tmp_path / "outside.txt"
    outside.write_text("x")
    (base / "link.txt").symlink_to(outside)

    with pytest.raises(ValueError):
        safe_child_path(base, "link.txt", "upload")
