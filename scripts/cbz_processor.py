"""
CBZ Processor

This script compresses and optionally renames .cbz files in a specified directory.
It creates a backup of each original file before processing,
compresses images inside CBZ archives,
and can rename files according to user input.

Features:
    - Creates a backup of each original .cbz file as filename_original.cbz
    - Skips backup archives and files that already have a backup
    - Compresses images inside CBZ archives and optionally resizes them
    - Skips non-CBZ files
    - Reports the amount of space saved for each file
    - Prints a summary of processed, skipped, and failed files

Requirements:
    - Python 3.12+
    - Pillow (pip install pillow)

Usage:
    python -m scripts.cbz_processor
    # Then enter the directory and other options when prompted

Environment Variables:
    CBZ_PROCESSOR_DIR (optional): Directory path to process CBZ files in
"""

import argparse
import errno
import os
import re
import shutil
import tempfile
import zipfile

from PIL import Image
from dotenv import load_dotenv

from scripts.utils import get_directory_from_env_or_prompt, print_result

TITLES = {
    "success": "Successfully optimized",
    "warning": "Skipped file",
    "failed": "Failed to process"
}

VALID_IMAGE_EXTENSIONS = {'.png', '.jpg', '.jpeg'}

HARDLINK_UNSUPPORTED_ERRNOS = {
    errno.EACCES,
    errno.ENOSYS,
    errno.ENOTSUP,
    errno.EOPNOTSUPP,
    errno.EPERM,
    errno.EXDEV,
}


def _file_identity(path):
    """Return the (device, inode) identity for a path."""
    stat_result = os.stat(path)
    return (stat_result.st_dev, stat_result.st_ino)


def _remove_if_owned(path, owned_identities):
    """Remove path only when its identity belongs to this process."""
    try:
        identity = _file_identity(path)
    except OSError:
        return
    if identity in owned_identities:
        os.remove(path)


def _publish_backup(temp_backup_path, original_copy_path, owned_identities):
    """Publish a completed temp backup without overwriting an existing backup."""
    try:
        os.link(temp_backup_path, original_copy_path)
        return
    except OSError as exc:
        if exc.errno not in HARDLINK_UNSUPPORTED_ERRNOS:
            raise
    backup_fd = None
    try:
        backup_fd = os.open(
            original_copy_path,
            os.O_CREAT | os.O_EXCL | os.O_WRONLY,
            0o600,
        )
        stat_result = os.fstat(backup_fd)
        owned_identities.add((stat_result.st_dev, stat_result.st_ino))
        with os.fdopen(backup_fd, 'wb') as destination:
            backup_fd = None
            with open(temp_backup_path, 'rb') as source:
                shutil.copyfileobj(source, destination)
        shutil.copystat(temp_backup_path, original_copy_path)
    except BaseException:
        if backup_fd is not None:
            try:
                stat_result = os.fstat(backup_fd)
                owned_identities.add((stat_result.st_dev, stat_result.st_ino))
            finally:
                os.close(backup_fd)
        _remove_if_owned(original_copy_path, owned_identities)
        raise


def get_file_size(file_path):
    """
    Returns the file size in megabytes.
    """
    size_in_bytes = os.path.getsize(file_path)
    return size_in_bytes / (1024 * 1024)


def _safe_extract_zip(zip_ref, temp_dir):
    """Safely extract zip entries, preventing path traversal (zip-slip)."""
    temp_root = os.path.realpath(temp_dir)
    for member in zip_ref.infolist():
        member_path = os.path.realpath(os.path.join(temp_dir, member.filename))
        if not (member_path == temp_root or member_path.startswith(temp_root + os.sep)):
            raise ValueError(f"Unsafe path in archive: {member.filename}")
    zip_ref.extractall(temp_dir)


def _image_save_kwargs(img_format, quality):
    """Return format-appropriate save options."""
    fmt = (img_format or "PNG").upper()
    if fmt in {"JPEG", "JPG"}:
        return {"format": "JPEG", "quality": quality, "optimize": True}
    if fmt == "PNG":
        # PNG is lossless here; Pillow uses compress_level (not JPEG-style quality).
        return {"format": "PNG", "optimize": True}
    return {"format": fmt}


def _compress_and_write_image(img_path, arcname, zipf, quality, max_height):
    """
    Compress and optionally resize an image, then write it to the zip archive.
    Preserves the original image format/extension where possible.
    """
    with Image.open(img_path) as img:
        img_format = (img.format or os.path.splitext(img_path)[1].lstrip(".") or "PNG").upper()
        if img_format == "JPG":
            img_format = "JPEG"

        # JPEG cannot store alpha/palette in the same way; convert when needed.
        if img_format == "JPEG" and img.mode not in ("RGB", "L"):
            img = img.convert("RGB")
        elif img.mode == "P" and img_format != "PNG":
            img = img.convert("RGBA" if "A" in img.getbands() else "RGB")

        if img.height > max_height:
            aspect_ratio = img.width / img.height
            new_width = max(1, int(aspect_ratio * max_height))
            img = img.resize((new_width, max_height), Image.Resampling.LANCZOS)

        with tempfile.NamedTemporaryFile(suffix=os.path.splitext(arcname)[1], delete=False) as tmp:
            img_compressed_path = tmp.name
        try:
            img.save(img_compressed_path, **_image_save_kwargs(img_format, quality))
            zipf.write(img_compressed_path, arcname)
        finally:
            if os.path.exists(img_compressed_path):
                os.remove(img_compressed_path)


def compress_cbz(file_path, output_path=None, quality=100, max_height=1024):
    """
    Compress images in a CBZ file and optionally resize them.
    Preserves non-image entries and original archive structure.
    Returns the size saved in MB.
    """
    if output_path is None:
        output_path = file_path
    original_size = get_file_size(file_path)
    with tempfile.TemporaryDirectory() as temp_dir:
        with zipfile.ZipFile(file_path, 'r') as zip_ref:
            _safe_extract_zip(zip_ref, temp_dir)
        compressed_path = os.path.join(temp_dir, "compressed.cbz")
        with zipfile.ZipFile(compressed_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for root, _, files in os.walk(temp_dir):
                for file in files:
                    img_path = os.path.join(root, file)
                    arcname = os.path.relpath(img_path, temp_dir)
                    if os.path.abspath(img_path) == os.path.abspath(compressed_path):
                        continue
                    if file.lower().endswith(tuple(VALID_IMAGE_EXTENSIONS)):
                        _compress_and_write_image(img_path, arcname, zipf, quality, max_height)
                    else:
                        zipf.write(img_path, arcname)
        size_saved = original_size - get_file_size(compressed_path)
        shutil.move(compressed_path, output_path)
    return size_saved



def clean_file_naming(filename, start_number):
    """
    Clean and rename the filename using the specified prefix and number.
    Currently not used in the main processing loop.
    """
    # Remove content inside parentheses
    cleaned_name = re.sub(r'\(.*?\)', '', filename)
    # Remove multiple consecutive spaces
    cleaned_name = re.sub(r'\s+', ' ', cleaned_name)
    # Rename the file using the specified naming format
    _, extension = os.path.splitext(cleaned_name)
    cleaned_name = f"{cleaned_name} {start_number:03}{extension}"
    return cleaned_name
def process_cbz_files(directory, quality, max_height):
    """
    Compress .cbz files in the given directory.
    For each file:
        - Skip backup archives and files whose backup already exists
        - Create a backup as filename_original.cbz if none exists
        - Compress images inside the CBZ
        - Print the amount of space saved
    Returns a summary dict for print_result.
    """
    counts = {
        "success_count": 0,
        "skipped_count": 0,
        "failed_count": 0
    }

    def backup_and_compress_cbz(filepath, filename, source_directory):
        base, ext = os.path.splitext(filename)
        original_copy_path = os.path.join(source_directory, f"{base}_original{ext}")
        fd, temp_output_path = tempfile.mkstemp(
            prefix=".cbz-", suffix=".tmp", dir=source_directory
        )
        temp_backup_path = None
        try:
            os.close(fd)
            backup_fd, temp_backup_path = tempfile.mkstemp(
                prefix=".cbz-", suffix=".bak", dir=source_directory
            )
            os.close(backup_fd)
            size_saved = compress_cbz(
                filepath,
                output_path=temp_output_path,
                quality=quality,
                max_height=max_height,
            )
            print(f"Creating backup: {original_copy_path}")
            owned_identities = set()
            try:
                shutil.copy2(filepath, temp_backup_path)
                owned_identities.add(_file_identity(temp_backup_path))
                _publish_backup(
                    temp_backup_path, original_copy_path, owned_identities
                )
                os.replace(temp_output_path, filepath)
            except (Exception, KeyboardInterrupt, SystemExit):
                replaced = not os.path.exists(temp_output_path)
                if not replaced:
                    _remove_if_owned(original_copy_path, owned_identities)
                raise
            print(
                f"✅ Optimized {os.path.basename(filepath)} | "
                f"Size saved: {size_saved:.2f} MB"
            )
            return size_saved
        finally:
            for temp_path in (temp_output_path, temp_backup_path):
                if temp_path and os.path.exists(temp_path):
                    os.remove(temp_path)

    for source_directory, _, filenames in os.walk(directory):
        for filename in filenames:
            filepath = os.path.join(source_directory, filename)
            if filename.lower().endswith('.cbz'):
                base, ext = os.path.splitext(filename)
                if base.endswith('_original'):
                    print(f"⏭️ Skipping backup archive: {filename}")
                    counts["skipped_count"] += 1
                    continue
                original_copy_path = os.path.join(
                    source_directory, f"{base}_original{ext}"
                )
                if os.path.lexists(original_copy_path):
                    print(
                        f"⏭️ Skipping {filename}: backup already exists at "
                        f"{original_copy_path}"
                    )
                    counts["skipped_count"] += 1
                    continue
                try:
                    backup_and_compress_cbz(filepath, filename, source_directory)
                    counts["success_count"] += 1
                except Exception as e:
                    print(f"🛑 Failed to process {filename}: {e}")
                    counts["failed_count"] += 1
            else:
                counts["skipped_count"] += 1
    return counts

def parse_args(argv=None):
    """Parse optional CLI arguments for non-interactive use."""
    parser = argparse.ArgumentParser(description="Compress and optimize CBZ files recursively.")
    parser.add_argument("--directory", help="Directory to process (overrides env/prompt).")
    parser.add_argument("--quality", type=int, default=80, help="Image quality (default: 80).")
    parser.add_argument(
        "--max-height",
        type=int,
        default=1024,
        help="Maximum image height in pixels (default: 1024).",
    )
    return parser.parse_args(argv)


def main(argv=None):
    """
    Main entry point for the CBZ processor script.
    Handles user interaction, compression, backup creation, and summary output.
    """
    load_dotenv()
    args = parse_args(argv)
    directory = get_directory_from_env_or_prompt('CBZ_PROCESSOR_DIR', cli_value=args.directory)
    quality = args.quality
    max_height = args.max_height
    print(f"📁 Processing directory: {directory}")
    result = process_cbz_files(directory, quality, max_height)
    print_result(result, TITLES)

if __name__ == "__main__":
    main()
