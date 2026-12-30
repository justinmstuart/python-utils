"""
Audio Metadata Stripper

This script recursively removes metadata from MP3 and M4A files in a specified directory.
It traverses through all subdirectories to find and process all audio files.

Requirements:
    - Python 3.12+
    - mutagen library (pip install mutagen)

Example usage:
    python -m scripts.mp3_metadata_stripper
    # Then enter the directory path when prompted
"""

import argparse
import os
from mutagen.mp3 import MP3
from mutagen.mp4 import MP4
from mutagen.id3 import ID3, error
from dotenv import load_dotenv
from scripts.utils import print_newline, print_result, get_directory_from_env_or_prompt
from scripts.utils import make_summary_dict

def remove_metadata(audio_file):
    """
    Remove all metadata from the given audio file.
    Mutagen's delete() persists the change on its own: MP3 removes ID3v1/ID3v2
    tags from disk, and MP4 clears and saves the tag atom. Calling save()
    afterward would re-add an empty ID3v2 tag (with padding) to MP3 files.
    Args:
        audio_file (MP3 | MP4): The audio file object from which to remove metadata.
    """
    audio_file.delete()

TITLES = {
    "success": "Successfully removed metadata from",
    "warning": "No metadata found in",
    "failed": "Failed to process"
}

def create_audio_file(file_path):
    """
    Create and return a Mutagen audio file object for MP3 or M4A files.
    Returns None if the file type is unsupported or cannot be opened.
    """
    ext = os.path.splitext(file_path)[1].lower()
    if ext == ".mp3":
        try:
            return MP3(file_path, ID3=ID3)
        except Exception:
            return None
    if ext == ".m4a":
        try:
            return MP4(file_path)
        except Exception:
            return None
    return None

def remove_metadata_from_audio(directory_path):
    """
    Recursively removes metadata from all MP3 and M4A files in the specified directory
    and its subdirectories.

    Args:
        directory_path (str): Path to the directory containing audio files.
            The path can be absolute or relative to the current working directory.

    Returns:
        dict: Statistics about processed files including counts of metadata removed,
            files without metadata, and failures.

    Notes:
        - This function uses os.walk to recursively traverse all subdirectories.
        - Files with '.mp3' and '.m4a' extensions (case-insensitive) will be processed.
        - Progress messages are printed to the console.
    """
    success_count = 0
    skipped_count = 0
    failed_count = 0

    if not os.path.isdir(directory_path):
        print(f"Error: {directory_path} is not a valid directory.")
        return make_summary_dict(success_count, skipped_count, 1)

    # Recursively traverse the directory structure
    for root, _, files in os.walk(directory_path):
        for file in files:
            file_path = os.path.join(root, file)
            try:
                audio_file = create_audio_file(file_path)

                if audio_file is None:
                    skipped_count += 1
                    continue

                if audio_file.tags or isinstance(audio_file.tags, ID3):
                    remove_metadata(audio_file)
                    success_count += 1
                    print(f"Metadata removed from: {file_path}")
                else:
                    skipped_count += 1
                    print(f"No metadata found in: {file_path}")
            except error as e:
                failed_count += 1
                print(f"Failed to process {file_path}: {e}")
            except OSError as e:
                failed_count += 1
                print(f"File system error processing {file_path}: {e}")
            except KeyboardInterrupt:
                print("Process interrupted by user.")
                raise
            except Exception as e:
                failed_count += 1
                print(f"Unexpected error processing {file_path}: {str(e)}")

    return make_summary_dict(success_count, skipped_count, failed_count)

def parse_args(argv=None):
    """Parse optional CLI arguments for non-interactive use."""
    parser = argparse.ArgumentParser(description="Remove metadata from MP3/M4A files recursively.")
    parser.add_argument("--directory", help="Directory to process (overrides env/prompt).")
    return parser.parse_args(argv)


def main(argv=None):
    """
    Main entry point for the audio metadata stripper script.

    This function handles user interaction to gather the directory path,
    executes the metadata removal operation, and displays results.

    The function will:
    1. Load environment variables from .env file if it exists
    2. Check for CLI arg, then MP3_METADATA_STRIPPER_DIR, otherwise prompt for directory
    3. Execute the metadata removal operation on all MP3 and M4A files
    4. Display progress messages and final results summary

    Environment Variables:
        MP3_METADATA_STRIPPER_DIR (optional): Directory path to process audio files in

    Returns:
        None: This function handles user interaction and calls other functions
    """
    # Load environment variables from .env file if it exists
    load_dotenv()
    args = parse_args(argv)

    # Get the target directory from the user
    directory = get_directory_from_env_or_prompt(
        'MP3_METADATA_STRIPPER_DIR',
        cli_value=args.directory,
    )
    print(f"📁 Processing directory: {directory}")

    print_newline()
    print("Starting to process audio files 🎵")
    print_newline()

    result = remove_metadata_from_audio(directory)
    print_result(result, TITLES)


if __name__ == "__main__":
    main()
