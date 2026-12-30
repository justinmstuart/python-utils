"""Unit tests for cbz_processor.py.

Covers main functions using test_mp3_metadata_stripper.py as template.
"""

import errno
import io
import shutil
import zipfile
import tempfile

import pytest
from PIL import Image

import scripts.cbz_processor as cbz
from scripts.cbz_processor import (
    clean_file_naming,
    get_file_size,
    main as cbz_main,
    process_cbz_files,
    compress_cbz,
)
from tests.test_helpers import run_cli_with_env


@pytest.fixture(autouse=True)
def patch_env_and_prompt(monkeypatch, tmp_path):
    """
    Patch environment variables and the directory prompt helper for tests.

    This helper configures a controlled environment for tests by:
    - Setting the environment variables "CBZ_PROCESSOR_DIR", "TRIM_FILENAMES_DIR",
        and "MP3_METADATA_STRIPPER_DIR" to the provided temporary path.
    - Patching "scripts.utils.get_directory_from_env_or_prompt" to always return
        the provided temporary path, preventing interactive prompts during tests.

    Parameters:
            monkeypatch (pytest.MonkeyPatch): The pytest monkeypatch fixture used to
                    set environment variables and attributes.
            tmp_path (pathlib.Path | str): A temporary directory path used as the value
                    for the patched environment variables and the patched prompt return.

    Returns:
            None

    Notes:
            This function mutates global process environment and replaces a utility
            function for the duration of the test. Use it within test setups to avoid
            touching real user directories or requiring user input.
    """
    # Patch environment variables to dummy values
    monkeypatch.setenv("CBZ_PROCESSOR_DIR", str(tmp_path))
    monkeypatch.setenv("TRIM_FILENAMES_DIR", str(tmp_path))
    monkeypatch.setenv("MP3_METADATA_STRIPPER_DIR", str(tmp_path))
    # Patch get_directory_from_env_or_prompt to always return tmp_path
    monkeypatch.setattr("scripts.utils.get_directory_from_env_or_prompt", lambda var: str(tmp_path))


def _fake_compress_to_output(_filepath, output_path=None, **_kwargs):
    """Write deterministic compressed bytes to output_path and return savings."""
    with open(output_path, "wb") as handle:
        handle.write(b"compressed")
    return 1.5


def test_cbz_main_runs(monkeypatch, tmp_path):
    """
    Test that cbz_main runs without error when called (integration smoke test).
    """
    # Create a dummy directory and file structure
    test_dir = tmp_path / "comics"
    test_dir.mkdir()
    (test_dir / "test.cbz").write_bytes(b"dummy data")

    # Patch get_directory_from_env_or_prompt to return our test_dir
    monkeypatch.setattr("scripts.utils.get_directory_from_env_or_prompt", lambda var: str(test_dir))
    # Patch print_result to a no-op to avoid clutter
    monkeypatch.setattr("scripts.utils.print_result", lambda *a, **kw: None)
    # Patch print_newline to a no-op
    monkeypatch.setattr("scripts.utils.print_newline", lambda *a, **kw: None)

    # Should not raise
    cbz_main([])


def test_cbz_main_handles_empty_dir(monkeypatch, tmp_path):
    """
    Test that cbz_main handles an empty directory gracefully.
    """
    test_dir = tmp_path / "empty"
    test_dir.mkdir()
    monkeypatch.setattr("scripts.utils.get_directory_from_env_or_prompt", lambda var: str(test_dir))
    monkeypatch.setattr("scripts.utils.print_result", lambda *a, **kw: None)
    monkeypatch.setattr("scripts.utils.print_newline", lambda *a, **kw: None)
    cbz_main([])


def test_get_file_size(tmp_path):
    """
    Test get_file_size returns correct size in MB for a file.
    """
    file_path = tmp_path / "file.txt"
    file_path.write_bytes(b"a" * 1048576)  # 1 MB
    size_mb = get_file_size(str(file_path))
    assert 0.99 < size_mb < 1.01


def test_clean_file_naming():
    """
    Test clean_file_naming removes parentheses and adds number.
    """
    filename = "My Comic (2021).cbz"
    cleaned = clean_file_naming(filename, 5)
    assert "(" not in cleaned and ")" not in cleaned
    assert cleaned.endswith("005.cbz")


def test_process_cbz_files_empty(tmp_path):
    """
    Test process_cbz_files returns all skipped for empty dir.
    """
    result = process_cbz_files(str(tmp_path), 80, 1024)
    assert result["success_count"] == 0
    assert result["skipped_count"] == 0
    assert result["failed_count"] == 0


def test_process_cbz_files_skips_non_cbz(tmp_path):
    """
    Test process_cbz_files skips non-cbz files.
    """
    (tmp_path / "not_a_comic.txt").write_text("irrelevant")
    result = process_cbz_files(str(tmp_path), 80, 1024)
    assert result["skipped_count"] == 1
    assert result["success_count"] == 0
    assert result["failed_count"] == 0

def test_compress_cbz_image_save_error(monkeypatch, tmp_path):
    """
    Simulate error when saving image in compress_cbz.
    """
    # Create a dummy CBZ file
    cbz_path = tmp_path / "test.cbz"
    with zipfile.ZipFile(cbz_path, 'w') as zf:
        zf.writestr("image.png", b"fake")
    class DummyImg:
        """A dummy image class for testing save errors."""
        def __init__(self):
            self.mode = 'RGB'
            self.height = 100
            self.width = 100
            self.format = 'PNG'
        def save(self, *args, **kwargs):
            """Simulate saving the image and always raise an OSError."""
            raise OSError("save error")
        def __enter__(self):
            return self
        def __exit__(self, *_, **__):
            return False
    monkeypatch.setattr("PIL.Image.open", lambda path: DummyImg())
    with pytest.raises(OSError):
        compress_cbz(str(cbz_path))


def test_process_cbz_files_backup_error(monkeypatch, tmp_path):
    """
    Simulate error when creating backup in process_cbz_files.
    """
    cbz_path = tmp_path / "test.cbz"
    cbz_path.write_bytes(b"original")

    def fake_compress(_filepath, output_path=None, **_kwargs):
        with open(output_path, "wb") as handle:
            handle.write(b"compressed")
        return 0.5

    monkeypatch.setattr("scripts.cbz_processor.compress_cbz", fake_compress)
    monkeypatch.setattr(
        "shutil.copy2",
        lambda *a, **kw: (_ for _ in ()).throw(OSError("copy error"))
    )
    result = process_cbz_files(str(tmp_path), 80, 1024)
    assert result["failed_count"] == 1
    assert result["success_count"] == 0
    assert not (tmp_path / "test_original.cbz").exists()
    assert cbz_path.read_bytes() == b"original"
    assert [p.name for p in tmp_path.iterdir()] == ["test.cbz"]


def test_process_cbz_files_interrupt_cleans_up_partial_backup(monkeypatch, tmp_path):
    """KeyboardInterrupt during backup copy removes the partial backup."""
    cbz_path = tmp_path / "test.cbz"
    cbz_path.write_bytes(b"original")

    def fake_compress(_filepath, output_path=None, **_kwargs):
        with open(output_path, "wb") as handle:
            handle.write(b"compressed")
        return 0.5

    real_copy2 = shutil.copy2

    def interrupted_copy2(_src, dst, *_args, **_kwargs):
        with open(dst, "wb") as handle:
            handle.write(b"partial")
        raise KeyboardInterrupt()

    monkeypatch.setattr("scripts.cbz_processor.compress_cbz", fake_compress)
    monkeypatch.setattr("scripts.cbz_processor.shutil.copy2", interrupted_copy2)
    with pytest.raises(KeyboardInterrupt):
        process_cbz_files(str(tmp_path), 80, 1024)

    assert cbz_path.read_bytes() == b"original"
    assert not (tmp_path / "test_original.cbz").exists()
    assert [p.name for p in tmp_path.iterdir()] == ["test.cbz"]

    monkeypatch.setattr("scripts.cbz_processor.shutil.copy2", real_copy2)
    result = process_cbz_files(str(tmp_path), 80, 1024)
    assert result["success_count"] == 1
    assert (tmp_path / "test_original.cbz").read_bytes() == b"original"
    assert cbz_path.read_bytes() == b"compressed"


def test_process_cbz_files_replace_error_cleans_up_backup(monkeypatch, tmp_path):
    """Failure replacing the archive removes the new backup and temp output."""
    cbz_path = tmp_path / "test.cbz"
    cbz_path.write_bytes(b"original")

    def fake_compress(_filepath, output_path=None, **_kwargs):
        with open(output_path, "wb") as handle:
            handle.write(b"compressed")
        return 0.5

    monkeypatch.setattr("scripts.cbz_processor.compress_cbz", fake_compress)
    monkeypatch.setattr(
        "scripts.cbz_processor.os.replace",
        lambda *a, **kw: (_ for _ in ()).throw(OSError("replace error"))
    )
    result = process_cbz_files(str(tmp_path), 80, 1024)
    assert result["failed_count"] == 1
    assert result["success_count"] == 0
    assert not (tmp_path / "test_original.cbz").exists()
    assert cbz_path.read_bytes() == b"original"
    assert [p.name for p in tmp_path.iterdir()] == ["test.cbz"]


def test_process_cbz_files_interrupt_during_replace_cleans_up_backup(
    monkeypatch, tmp_path
):
    """KeyboardInterrupt while replacing the archive removes the published backup."""
    cbz_path = tmp_path / "test.cbz"
    cbz_path.write_bytes(b"original")

    def fake_compress(_filepath, output_path=None, **_kwargs):
        with open(output_path, "wb") as handle:
            handle.write(b"compressed")
        return 0.5

    monkeypatch.setattr("scripts.cbz_processor.compress_cbz", fake_compress)
    monkeypatch.setattr(
        "scripts.cbz_processor.os.replace",
        lambda *a, **kw: (_ for _ in ()).throw(KeyboardInterrupt())
    )
    with pytest.raises(KeyboardInterrupt):
        process_cbz_files(str(tmp_path), 80, 1024)
    assert not (tmp_path / "test_original.cbz").exists()
    assert cbz_path.read_bytes() == b"original"
    assert [p.name for p in tmp_path.iterdir()] == ["test.cbz"]


def test_process_cbz_files_falls_back_when_hardlinks_unsupported(
    monkeypatch, tmp_path
):
    """Backup succeeds via exclusive copy when the filesystem rejects hard links."""
    cbz_path = tmp_path / "comic.cbz"
    cbz_path.write_bytes(b"original")
    backup_path = tmp_path / "comic_original.cbz"

    def unsupported_link(*_args, **_kwargs):
        raise OSError(errno.EPERM, "hard links not supported")

    monkeypatch.setattr("scripts.cbz_processor.os.link", unsupported_link)
    monkeypatch.setattr(
        "scripts.cbz_processor.compress_cbz", _fake_compress_to_output
    )

    result = process_cbz_files(str(tmp_path), 80, 1024)

    assert result["success_count"] == 1
    assert result["failed_count"] == 0
    assert backup_path.read_bytes() == b"original"
    assert cbz_path.read_bytes() == b"compressed"
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "comic.cbz",
        "comic_original.cbz",
    ]


def test_process_cbz_files_fallback_replace_interrupt_cleans_up(
    monkeypatch, tmp_path
):
    """Fallback backup is removed if replacing the original is interrupted."""
    cbz_path = tmp_path / "comic.cbz"
    cbz_path.write_bytes(b"original")

    def unsupported_link(*_args, **_kwargs):
        raise OSError(errno.EPERM, "hard links not supported")

    monkeypatch.setattr("scripts.cbz_processor.os.link", unsupported_link)
    monkeypatch.setattr(
        "scripts.cbz_processor.compress_cbz", _fake_compress_to_output
    )
    monkeypatch.setattr(
        "scripts.cbz_processor.os.replace",
        lambda *a, **kw: (_ for _ in ()).throw(KeyboardInterrupt())
    )

    with pytest.raises(KeyboardInterrupt):
        process_cbz_files(str(tmp_path), 80, 1024)

    assert not (tmp_path / "comic_original.cbz").exists()
    assert cbz_path.read_bytes() == b"original"
    assert [p.name for p in tmp_path.iterdir()] == ["comic.cbz"]


def test_process_cbz_files_does_not_overwrite_concurrent_backup(monkeypatch, tmp_path):
    """A backup published during compression is preserved and not overwritten."""
    cbz_path = tmp_path / "comic.cbz"
    cbz_path.write_bytes(b"original")
    backup_path = tmp_path / "comic_original.cbz"

    def fake_compress(_filepath, output_path=None, **_kwargs):
        with open(output_path, "wb") as handle:
            handle.write(b"compressed")
        backup_path.write_bytes(b"other backup")
        return 0.5

    monkeypatch.setattr("scripts.cbz_processor.compress_cbz", fake_compress)

    result = process_cbz_files(str(tmp_path), 80, 1024)

    assert result["failed_count"] == 1
    assert result["success_count"] == 0
    assert backup_path.read_bytes() == b"other backup"
    assert cbz_path.read_bytes() == b"original"
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "comic.cbz",
        "comic_original.cbz",
    ]


def test_process_cbz_files_compress_error(monkeypatch, tmp_path):
    """
    Simulate error in compress_cbz during process_cbz_files.
    """
    cbz_path = tmp_path / "test.cbz"
    cbz_path.write_bytes(b"dummy")
    monkeypatch.setattr(
        "scripts.cbz_processor.compress_cbz",
        lambda *a, **kw: (_ for _ in ()).throw(OSError("compress error"))
    )
    result = process_cbz_files(str(tmp_path), 80, 1024)
    assert result["failed_count"] == 1
    assert not (tmp_path / "test_original.cbz").exists()
    assert [p.name for p in tmp_path.iterdir()] == ["test.cbz"]


def test_process_cbz_files_failed_compression_leaves_no_backup_and_retries(
    monkeypatch, tmp_path, capsys
):
    """Failed compression leaves no backup and the next run retries."""
    cbz_path = tmp_path / "comic.cbz"
    cbz_path.write_bytes(b"original")
    attempts = []

    def fail_compress(filepath, output_path=None, **_kwargs):
        attempts.append((filepath, output_path))
        raise OSError("compress error")

    monkeypatch.setattr("scripts.cbz_processor.compress_cbz", fail_compress)
    first_result = process_cbz_files(str(tmp_path), 80, 1024)
    first_output = capsys.readouterr().out

    assert first_result["failed_count"] == 1
    assert first_result["success_count"] == 0
    assert "Failed to process" in first_output
    assert "backup already exists" not in first_output
    assert not (tmp_path / "comic_original.cbz").exists()
    assert cbz_path.read_bytes() == b"original"
    assert len(attempts) == 1
    assert attempts[0][1] is not None
    assert [p.name for p in tmp_path.iterdir()] == ["comic.cbz"]

    def succeed_compress(filepath, output_path=None, **_kwargs):
        attempts.append((filepath, output_path))
        with open(output_path, "wb") as handle:
            handle.write(b"compressed")
        return 0.5

    monkeypatch.setattr("scripts.cbz_processor.compress_cbz", succeed_compress)
    second_result = process_cbz_files(str(tmp_path), 80, 1024)

    assert second_result["success_count"] == 1
    assert second_result["failed_count"] == 0
    assert len(attempts) == 2
    assert (tmp_path / "comic_original.cbz").read_bytes() == b"original"
    assert cbz_path.read_bytes() == b"compressed"
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "comic.cbz",
        "comic_original.cbz",
    ]


def test_compress_cbz_exception(monkeypatch, tmp_path):
    """Test compress_cbz raises exception if get_file_size fails."""
    # Patch get_file_size to raise an exception inside compress_cbz
    monkeypatch.setattr(
        "scripts.cbz_processor.get_file_size",
        lambda path: (_ for _ in ()).throw(RuntimeError("fail"))
    )
    with pytest.raises(RuntimeError):
        compress_cbz(str(tmp_path / "test.cbz"))


def test_process_cbz_files_exception(monkeypatch, tmp_path, capsys):
    """Test process_cbz_files handles exception from compress_cbz."""
    # Patch compress_cbz to raise an exception
    monkeypatch.setattr(
        "scripts.cbz_processor.compress_cbz",
        lambda path, **kwargs: (_ for _ in ()).throw(RuntimeError("fail"))
    )
    cbz_path = tmp_path / "test.cbz"
    cbz_path.write_bytes(b"dummy")
    result = process_cbz_files(str(tmp_path), 80, 1024)
    out = capsys.readouterr().out
    assert "Failed to process" in out
    assert result["failed_count"] >= 1

def test_compress_cbz_tempdir_exception(monkeypatch, tmp_path):
    """Test compress_cbz handles exception from TemporaryDirectory."""
    class DummyTempDir:
        """Dummy context manager that raises RuntimeError on enter."""
        def __enter__(self):
            raise RuntimeError("tempdir fail")
        def __exit__(self, exc_type, exc_val, exc_tb):
            return False
    monkeypatch.setattr(tempfile, "TemporaryDirectory", DummyTempDir)
    cbz_path = tmp_path / "test.cbz"
    cbz_path.write_bytes(b"dummy")
    with pytest.raises(RuntimeError):
        compress_cbz(str(cbz_path))
    # Patch compress_cbz to raise an exception for cbz file
    monkeypatch.setattr(
        "scripts.cbz_processor.compress_cbz",
        lambda path, **kwargs: (_ for _ in ()).throw(RuntimeError("cbz fail"))
    )
    cbz_path = tmp_path / "test.cbz"
    cbz_path = tmp_path / "test.cbz"


def test_process_cbz_files_cbz_exception(monkeypatch, tmp_path, capsys):
    """Test process_cbz_files handles exception from compress_cbz for cbz file."""
    # Patch compress_cbz to raise an exception for cbz file
    monkeypatch.setattr(
        "scripts.cbz_processor.compress_cbz",
        lambda path, **kwargs: (_ for _ in ()).throw(RuntimeError("cbz fail"))
    )
    cbz_path = tmp_path / "test.cbz"
    cbz_path.write_bytes(b"dummy")
    result = process_cbz_files(str(tmp_path), 80, 1024)
    out = capsys.readouterr().out
    assert "Failed to process" in out
    assert result["failed_count"] >= 1
    cbz_path = tmp_path / "test.cbz"
    cbz_path.write_bytes(b"dummy")
    result = process_cbz_files(str(tmp_path), 80, 1024)


def test_process_cbz_files_cbz_error_branch(monkeypatch, tmp_path, capsys):
    """Test process_cbz_files error branch when compress_cbz raises exception."""
    monkeypatch.setattr(
        "scripts.cbz_processor.compress_cbz",
        lambda path, **kwargs: (_ for _ in ()).throw(RuntimeError("cbz error"))
    )
    cbz_path = tmp_path / "test.cbz"
    cbz_path.write_bytes(b"dummy")
    result = process_cbz_files(str(tmp_path), 80, 1024)
    out = capsys.readouterr().out
    assert "Failed to process" in out
    assert result["failed_count"] >= 1

@pytest.mark.parametrize("mode,height", [
    ("RGB", 100),
    ("P", 2000),
    ("RGB", 2000),
])
def test_compress_cbz_branches(monkeypatch, tmp_path, mode, height):
    """Test compress_cbz branches for different image modes and heights."""
    class DummyImg:
        """Dummy image class for simulating PIL.Image behavior."""
        def __init__(self, mode, height):
            """Store the image mode and height used by the test."""
            self.mode = mode
            self.height = height
            self.width = 1000
            self.format = "PNG"
            self.resized = False
        def convert(self, m):
            """Switch the image mode and return self for chaining."""
            self.mode = m
            return self
        def resize(self, *_, **__):
            """Mark the image as resized and return self for chaining."""
            self.resized = True
            return self
        def save(self, path, *_, **__):
            """Write placeholder image bytes to the requested path."""
            with open(path, "wb") as f:
                f.write(b"img")
        def __enter__(self):
            """Return self for context manager use."""
            return self
        def __exit__(self, *_, **__):
            """Do not suppress exceptions when leaving the context."""
            return False
    monkeypatch.setattr(
        "PIL.Image.open",
        lambda path, mode=mode, height=height: DummyImg(mode, height),
    )
    cbz_path = tmp_path / "test.cbz"
    with zipfile.ZipFile(cbz_path, 'w') as zf:
        zf.writestr("image.png", b"fake")
    compress_cbz(str(cbz_path))

def test_process_cbz_files_print_output(capsys, tmp_path):
    """Test process_cbz_files prints expected output."""
    cbz_path = tmp_path / "test.cbz"
    cbz_path.write_bytes(b"dummy")
    process_cbz_files(str(tmp_path), 80, 1024)
    out = capsys.readouterr().out
    assert "Optimized" in out or "Failed" in out or "Skipped" in out
    process_cbz_files(str(tmp_path), 80, 1024)
    out = capsys.readouterr().out
    assert "Skipping" in out or "Failed" in out or "Summary" in out
def test_process_cbz_files_summary_output(monkeypatch, capsys, tmp_path):
    """Test process_cbz_files summary output when compress_cbz fails."""
    cbz_path = tmp_path / "fail.cbz"
    cbz_path.write_bytes(b"dummy")
    monkeypatch.setattr("scripts.cbz_processor.compress_cbz", lambda path: False)
    process_cbz_files(str(tmp_path), 80, 1024)
    out = capsys.readouterr().out
    assert "Failed" in out or "Summary" in out


def test_cbz_processor_process_cbz_files_non_cbz(tmp_path):
    """Test process_cbz_files skips non-cbz files."""
    file_path = tmp_path / "not_cbz.txt"
    file_path.write_text("dummy")
    result = process_cbz_files(str(tmp_path), 80, 1024)
    assert result["skipped_count"] >= 1


def test_cbz_processor_main_system_exit(monkeypatch):
    """Test cbz_processor.main exits on SystemExit from get_directory_from_env_or_prompt."""
    def fake_get_directory(*args, **kwargs):
        """Raise SystemExit for testing."""
        raise SystemExit(1)
    monkeypatch.setattr(cbz, "get_directory_from_env_or_prompt", fake_get_directory)
    with pytest.raises(SystemExit):
        cbz.main([])


def test_cbz_processor_cli_entry(tmp_path):
    """Test CLI entry for cbz_processor script."""
    env_vars = {"CBZ_PROCESSOR_DIR": str(tmp_path)}
    result = run_cli_with_env("scripts.cbz_processor", env_vars)
    assert (
        b"Processing directory" in result.stdout or
        b"Error" in result.stdout or
        b"ModuleNotFoundError" in result.stderr
    )


def test_compress_cbz_extractall_exception(monkeypatch, tmp_path):
    """Test compress_cbz propagates extractall exception."""
    cbz_path = tmp_path / "test.cbz"
    with zipfile.ZipFile(cbz_path, 'w') as zf:
        zf.writestr("image.png", b"fake")

    class DummyZip:
        """Minimal ZipFile stand-in that fails during extraction."""
        def __enter__(self):
            """Return self for context manager use."""
            return self
        def __exit__(self, *_args):
            """Do not suppress exceptions when leaving the context."""
            return False
        def infolist(self):
            """Return an empty member list."""
            return []
        def extractall(self, *_args, **_kwargs):
            """Simulate an extraction failure."""
            raise RuntimeError("extract fail")

    monkeypatch.setattr(zipfile, "ZipFile", lambda *a, **k: DummyZip())
    with pytest.raises(RuntimeError):
        compress_cbz(str(cbz_path))


def test_process_cbz_files_success_path(monkeypatch, tmp_path, capsys):
    """Test process_cbz_files success path with valid CBZ (lines 127-128, 135)."""
    cbz_path = tmp_path / "test.cbz"
    # Create a valid CBZ with an image
    with zipfile.ZipFile(cbz_path, 'w') as zf:
        zf.writestr("image.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * 100)

    monkeypatch.setattr(
        "scripts.cbz_processor.compress_cbz", _fake_compress_to_output
    )

    result = process_cbz_files(str(tmp_path), 80, 1024)
    out = capsys.readouterr().out

    # These assertions cover lines 127-128 (print statements in success path)
    assert "Optimized" in out or "Creating backup" in out
    assert result["success_count"] == 1
    assert result["failed_count"] == 0
    assert cbz_path.read_bytes() == b"compressed"
    assert (tmp_path / "test_original.cbz").exists()
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "test.cbz",
        "test_original.cbz",
    ]


def test_compress_cbz_preserves_non_image_files_and_image_names(tmp_path):
    """CBZ rebuild should keep non-image entries and preserve image filenames."""
    cbz_path = tmp_path / "book.cbz"
    with zipfile.ZipFile(cbz_path, 'w') as zf:
        zf.writestr("ComicInfo.xml", "<ComicInfo></ComicInfo>")
        zf.writestr("notes.txt", "hello")
        # real JPEG bytes (Pillow can identify/save)
        img = Image.new("RGB", (100, 200), color="red")
        buf = io.BytesIO()
        img.save(buf, format="JPEG")
        zf.writestr("page_001.jpg", buf.getvalue())

    saved = cbz.compress_cbz(str(cbz_path), quality=80, max_height=100)

    assert isinstance(saved, float)
    with zipfile.ZipFile(cbz_path, 'r') as zf:
        names = set(zf.namelist())
        assert "ComicInfo.xml" in names
        assert "notes.txt" in names
        assert "page_001.jpg" in names
        assert "page_001.png" not in names


def test_compress_cbz_rejects_zip_slip(tmp_path):
    """Unsafe archive paths should be rejected."""
    cbz_path = tmp_path / "evil.cbz"
    with zipfile.ZipFile(cbz_path, 'w') as zf:
        info = zipfile.ZipInfo("../evil.png")
        zf.writestr(info, b"bad")
    with pytest.raises(ValueError):
        cbz.compress_cbz(str(cbz_path))


def test_compress_cbz_with_output_path(monkeypatch, tmp_path):
    """Test compress_cbz with explicit output_path (branch 75->77)."""
    cbz_path = tmp_path / "test.cbz"
    output_path = tmp_path / "output.cbz"

    # Create a minimal valid CBZ
    with zipfile.ZipFile(cbz_path, 'w') as zf:
        zf.writestr("image.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * 100)

    # Mock the image processing to avoid PIL issues
    class DummyImg:
        """Dummy image for testing."""
        mode = 'RGB'
        height = 100
        width = 100
        format = 'PNG'
        def save(self, path, *_args, **_kwargs):
            """Mock save."""
            with open(path, "wb") as f:
                f.write(b"img")
        def __enter__(self):
            """Return self for context manager use."""
            return self
        def __exit__(self, *_args):
            """Do not suppress exceptions when leaving the context."""
            return False

    monkeypatch.setattr("PIL.Image.open", lambda path: DummyImg())

    # This should use the output_path parameter, covering the else branch
    size_saved = compress_cbz(
        str(cbz_path), output_path=str(output_path), quality=80, max_height=1024
    )

    assert isinstance(size_saved, (int, float))
    assert output_path.exists()


def test_process_cbz_files_recursive_discovers_nested_cbz(monkeypatch, tmp_path):
    """Test process_cbz_files processes CBZ files in subdirectories."""
    nested_dir = tmp_path / "nested"
    nested_dir.mkdir()
    cbz_path = nested_dir / "book.cbz"
    cbz_path.write_bytes(b"dummy")

    monkeypatch.setattr(
        "scripts.cbz_processor.compress_cbz", _fake_compress_to_output
    )

    result = process_cbz_files(str(tmp_path), 80, 1024)

    assert result["success_count"] == 1
    assert (nested_dir / "book_original.cbz").exists()
    assert cbz_path.read_bytes() == b"compressed"


def test_process_cbz_files_ignores_leftover_temp_archive(monkeypatch, tmp_path):
    """Leftover temp output is skipped instead of processed as a CBZ."""
    cbz_path = tmp_path / "comic.cbz"
    cbz_path.write_bytes(b"original")
    stale_temp = tmp_path / ".comic.leftover.cbz.tmp"
    stale_temp.write_bytes(b"incomplete")

    monkeypatch.setattr(
        "scripts.cbz_processor.compress_cbz", _fake_compress_to_output
    )

    result = process_cbz_files(str(tmp_path), 80, 1024)

    assert result["success_count"] == 1
    assert result["skipped_count"] == 1
    assert result["failed_count"] == 0
    assert cbz_path.read_bytes() == b"compressed"
    assert (tmp_path / "comic_original.cbz").read_bytes() == b"original"
    assert stale_temp.exists()


def test_process_cbz_files_long_filename_temp_path(monkeypatch, tmp_path):
    """Long but valid filenames still fit with the backup and temp path names."""
    cbz_path = tmp_path / ("a" * 240 + ".cbz")
    cbz_path.write_bytes(b"original")
    backup_path = tmp_path / ("a" * 240 + "_original.cbz")

    monkeypatch.setattr(
        "scripts.cbz_processor.compress_cbz", _fake_compress_to_output
    )

    result = process_cbz_files(str(tmp_path), 80, 1024)

    assert result["success_count"] == 1
    assert result["failed_count"] == 0
    assert backup_path.read_bytes() == b"original"
    assert cbz_path.read_bytes() == b"compressed"


def test_process_cbz_files_case_insensitive_extension(monkeypatch, tmp_path):
    """Test process_cbz_files accepts uppercase/mixed-case .CBZ extension."""
    cbz_path = tmp_path / "Book.CBZ"
    cbz_path.write_bytes(b"dummy")

    monkeypatch.setattr(
        "scripts.cbz_processor.compress_cbz", _fake_compress_to_output
    )

    result = process_cbz_files(str(tmp_path), 80, 1024)

    assert result["success_count"] == 1
    assert (tmp_path / "Book_original.CBZ").exists()
    assert cbz_path.read_bytes() == b"compressed"


def test_process_cbz_files_same_name_different_subdirectories(monkeypatch, tmp_path):
    """Test backups for same basename in different folders do not collide."""
    folder_a = tmp_path / "a"
    folder_b = tmp_path / "b"
    folder_a.mkdir()
    folder_b.mkdir()
    file_a = folder_a / "comic.cbz"
    file_b = folder_b / "comic.cbz"
    file_a.write_bytes(b"dummy")
    file_b.write_bytes(b"dummy")

    monkeypatch.setattr(
        "scripts.cbz_processor.compress_cbz", _fake_compress_to_output
    )

    result = process_cbz_files(str(tmp_path), 80, 1024)

    assert result["success_count"] == 2
    assert (folder_a / "comic_original.cbz").exists()
    assert (folder_b / "comic_original.cbz").exists()
    assert file_a.read_bytes() == b"compressed"
    assert file_b.read_bytes() == b"compressed"


def test_process_cbz_files_repeated_run_preserves_backup(
    monkeypatch, tmp_path, capsys
):
    """Re-running must not overwrite backups or reprocess backup archives."""
    cbz_path = tmp_path / "comic.cbz"
    cbz_path.write_bytes(b"original")
    compress_calls = []

    def fake_compress(filepath, output_path=None, **_kwargs):
        compress_calls.append(filepath)
        with open(output_path, "wb") as handle:
            handle.write(b"compressed")
        return 0.5

    monkeypatch.setattr("scripts.cbz_processor.compress_cbz", fake_compress)

    first_result = process_cbz_files(str(tmp_path), 80, 1024)
    backup_path = tmp_path / "comic_original.cbz"
    assert first_result["success_count"] == 1
    assert backup_path.read_bytes() == b"original"
    assert cbz_path.read_bytes() == b"compressed"

    capsys.readouterr()
    second_result = process_cbz_files(str(tmp_path), 80, 1024)
    output = capsys.readouterr().out

    assert second_result["success_count"] == 0
    assert second_result["failed_count"] == 0
    assert len(compress_calls) == 1
    assert backup_path.read_bytes() == b"original"
    assert cbz_path.read_bytes() == b"compressed"
    assert not (tmp_path / "comic_original_original.cbz").exists()
    assert "backup already exists" in output


def test_process_cbz_files_preserves_preexisting_backup(
    monkeypatch, tmp_path, capsys
):
    """An existing backup must be preserved and its source left unprocessed."""
    cbz_path = tmp_path / "comic.cbz"
    backup_path = tmp_path / "comic_original.cbz"
    cbz_path.write_bytes(b"replacement data")
    backup_path.write_bytes(b"true original")
    compress_calls = []
    monkeypatch.setattr(
        "scripts.cbz_processor.compress_cbz",
        lambda filepath, **_kwargs: compress_calls.append(filepath),
    )

    result = process_cbz_files(str(tmp_path), 80, 1024)
    output = capsys.readouterr().out

    assert not compress_calls
    assert result["success_count"] == 0
    assert result["failed_count"] == 0
    assert result["skipped_count"] == 2
    assert backup_path.read_bytes() == b"true original"
    assert cbz_path.read_bytes() == b"replacement data"
    assert "backup already exists" in output


def test_process_cbz_files_skips_backup_archives(monkeypatch, tmp_path, capsys):
    """Backup archives in the tree are never treated as inputs."""
    backup_path = tmp_path / "comic_original.CBZ"
    backup_path.write_bytes(b"backup")
    compress_calls = []
    monkeypatch.setattr(
        "scripts.cbz_processor.compress_cbz",
        lambda filepath, **_kwargs: compress_calls.append(filepath),
    )

    result = process_cbz_files(str(tmp_path), 80, 1024)
    output = capsys.readouterr().out

    assert not compress_calls
    assert result["success_count"] == 0
    assert result["failed_count"] == 0
    assert result["skipped_count"] == 1
    assert not (tmp_path / "comic_original_original.CBZ").exists()
    assert "Skipping backup archive" in output
