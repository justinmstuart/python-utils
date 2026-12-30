# Python Utils

[![Tests](https://github.com/justinmstuart/python-utils/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/justinmstuart/python-utils/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

This is a collection of Python scripts to automate tasks.

## Demo

Trim a prefix from every filename in a folder tree with `trim_filenames.py`:

```bash
python -m scripts.trim_filenames --directory /tmp/demo --chars 5
```

![Terminal demo: trim_filenames renames 0001_report.txt to report.txt and other prefixed files, skips ab.txt as too short, then prints a summary of 4 trimmed, 1 skipped and 0 failed](docs/demo.png)

## Table of Contents

- [Demo](#demo)
- [Available Scripts](#available-scripts)
- [Requirements](#requirements)
- [Getting Started](#getting-started)
- [Running Scripts and Configuration](#running-scripts-and-configuration)
- [Script Reference](#script-reference)
  - [trim_filenames.py](#trim_filenamespy)
  - [mp3_metadata_stripper.py](#mp3_metadata_stripperpy)
  - [cbz_processor.py](#cbz_processorpy)
  - [cbz_clean_up.py](#cbz_clean_uppy)
  - [pdf_to_cbz.py](#pdf_to_cbzpy)
  - [pdf_to_txt.py](#pdf_to_txtpy)
- [Linting & Code Quality](#linting--code-quality)
- [Running Tests](#running-tests)
- [Running Tests with Coverage](#running-tests-with-coverage)
- [License](#license)

## Available Scripts

Scripts are fully tested, linted, and run as Python modules from the repository root (`python -m scripts.<name>`).

- **scripts/trim_filenames.py**: Recursively removes a specified number of characters from the beginning of filenames in a directory and its subdirectories.
- **scripts/mp3_metadata_stripper.py**: Recursively removes metadata from mp3 and m4a files in a directory and its subdirectories.
- **scripts/cbz_processor.py**: Compresses and optimizes CBZ files in a directory.
- **scripts/cbz_clean_up.py**: Recursively deletes CBZ backup files ending in `_original.cbz`.
- **scripts/pdf_to_cbz.py**: Recursively converts PDF files into CBZ archives, then optimizes them with the CBZ processor.
- **scripts/pdf_to_txt.py**: Recursively extracts text from PDF files into plain `.txt` files alongside each source PDF.

## Requirements

- Python 3.12+
- Poppler (required by `pdf2image` for `scripts/pdf_to_cbz.py`; provides `pdftoppm`/`pdftocairo`)
- The pinned runtime Python packages in `requirements.txt` (Pillow, pdf2image, pdfplumber, mutagen, python-dotenv)
- The pinned development tools in `requirements.dev.txt` (pylint, pytest, coverage) for linting and tests

## Getting Started

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
# Install development tools for linting and tests:
pip install -r requirements.dev.txt
```

## Running Scripts and Configuration

Run scripts as modules from the repository root. Direct execution (`python scripts/<script>.py`) is not supported because the scripts import from the `scripts` package:

```bash
python -m scripts.trim_filenames
python -m scripts.mp3_metadata_stripper
python -m scripts.cbz_processor
python -m scripts.cbz_clean_up
python -m scripts.pdf_to_cbz
python -m scripts.pdf_to_txt
```

Each script resolves its target directory in this order:

1. The `--directory` CLI argument (when provided)
2. The script's directory environment variable (from the shell or a `.env` file loaded with `python-dotenv`)
3. An interactive prompt (`Enter the directory path:`)

Optional CLI arguments are also supported (environment variables and interactive prompts still work as before):

```bash
python -m scripts.trim_filenames --directory /path/to/files --chars 3
python -m scripts.mp3_metadata_stripper --directory /path/to/audio
python -m scripts.cbz_processor --directory /path/to/comics --quality 80 --max-height 1024
python -m scripts.cbz_clean_up --directory /path/to/comics
python -m scripts.pdf_to_cbz --directory /path/to/pdfs --quality 100 --max-height 1024
python -m scripts.pdf_to_txt --directory /path/to/pdfs
```

| Script | Directory environment variable | Other CLI options |
| --- | --- | --- |
| `trim_filenames.py` | `TRIM_FILENAMES_DIR` | `--chars N` (prompts interactively if omitted) |
| `mp3_metadata_stripper.py` | `MP3_METADATA_STRIPPER_DIR` | none |
| `cbz_processor.py` | `CBZ_PROCESSOR_DIR` | `--quality N` (default `80`), `--max-height N` (default `1024`) |
| `cbz_clean_up.py` | `CBZ_PROCESSOR_DIR` | none |
| `pdf_to_cbz.py` | `PDF_TO_CBZ_DIR` | `--quality N` (default `100`), `--max-height N` (default `1024`) |
| `pdf_to_txt.py` | `PDF_TO_TXT_DIR` | none |

## Script Reference

> **Safety note:** Several scripts modify, overwrite, or delete files in place. Test them on a copy of your files first, and keep backups of anything irreplaceable.

### trim_filenames.py

**Purpose:** Recursively removes the first N characters from every filename in a directory tree.

**Arguments and environment:**
- `--directory PATH` (or `TRIM_FILENAMES_DIR`; otherwise prompted)
- `--chars N` (or prompted interactively if omitted); must be a positive integer

**Example:**

```bash
python -m scripts.trim_filenames --directory ~/downloads --chars 4
```

**Behavior and output:** Renames files in place and reports each rename, then a summary. Files whose name is too short, whose new base name is shorter than 3 characters or starts with `.`, or whose destination filename already exists are skipped.

```text
📁 Processing directory: /home/user/downloads
Renamed: /home/user/downloads/0001_report.txt → /home/user/downloads/report.txt
Renamed: /home/user/downloads/0002_notes.txt → /home/user/downloads/notes.txt

Processing complete. 🥳

----------------------------------------
✅ Successfully trimmed chars from 2
⚠️ Skipped trimming chars from 0
🛑 Failed to trim chars from 0
```

**Safety:** Renames files in place without a backup. Test on a copied directory before running on irreplaceable files.

### mp3_metadata_stripper.py

**Purpose:** Recursively removes all tags/metadata from `.mp3` and `.m4a` files using `mutagen`.

**Arguments and environment:**
- `--directory PATH` (or `MP3_METADATA_STRIPPER_DIR`; otherwise prompted)

**Example:**

```bash
python -m scripts.mp3_metadata_stripper --directory ~/Music
```

**Behavior and output:** Removes metadata from files that have tags, skips files with no metadata and files it cannot open/parse, and prints progress and a summary. Tag removal deletes the existing tags directly without writing a new empty ID3v2 header back to MP3 files.

```text
📁 Processing directory: /home/user/Music

Starting to process audio files 🎵

Metadata removed from: /home/user/Music/song.mp3

Processing complete. 🥳

----------------------------------------
✅ Successfully removed metadata from 1
⚠️ No metadata found in 1
🛑 Failed to process 0
```

**Safety:** Metadata removal is permanent and no backup copy is created. Use a copy of your library if you may need the tags again.

### cbz_processor.py

**Purpose:** Recursively compresses (and optionally resizes) images inside `.cbz` comic archives, preserving non-image archive entries.

**Arguments and environment:**
- `--directory PATH` (or `CBZ_PROCESSOR_DIR`; otherwise prompted)
- `--quality N` — JPEG quality, default `80`
- `--max-height N` — maximum image height in pixels, default `1024`

**Example:**

```bash
python -m scripts.cbz_processor --directory ~/comics --quality 80 --max-height 1024
```

**Behavior and output:** For each `.cbz` file without an existing backup, compresses the archive to a temporary file, creates a backup named `<filename>_original.cbz` only after compression succeeds, replaces the original with the optimized archive, and reports the space saved in MB. If compression fails, the original archive is left untouched, no backup is created, and a later run retries the file. Backup archives (`*_original.cbz`) and files whose backup already exists are skipped. Non-CBZ files are counted as skipped.

```text
📁 Processing directory: /home/user/comics
Creating backup: /home/user/comics/issue1_original.cbz
✅ Optimized issue1.cbz | Size saved: 3.42 MB

Processing complete. 🥳

----------------------------------------
✅ Successfully optimized 1
⚠️ Skipped file 0
🛑 Failed to process 0
```

**Safety:** Overwrites the original `.cbz` in place only when no backup exists yet; creates the `<filename>_original.cbz` backup only after compression succeeds, and never overwrites an existing backup. A failed attempt does not leave a backup behind, so the archive is retried on the next run. Verify the optimized archive before deleting backups with `cbz_clean_up.py`. Zip extraction rejects unsafe paths (zip-slip).

### cbz_clean_up.py

**Purpose:** Recursively deletes backup CBZ files whose names end in `_original.cbz` (extension matching is case-insensitive).

**Arguments and environment:**
- `--directory PATH` (or `CBZ_PROCESSOR_DIR`; otherwise prompted)

**Example:**

```bash
python -m scripts.cbz_clean_up --directory ~/comics
```

**Behavior and output:** Deletes only matching `_original.cbz` backups, leaves all other files untouched, continues past delete errors, and prints a summary.

```text
Processing directory: /home/user/comics
Deleted: /home/user/comics/issue1_original.cbz

Processing complete. 🥳

----------------------------------------
✅ Successfully deleted 1
⚠️ Skipped file 1
🛑 Failed to delete 0
```

**Safety:** Deletion is permanent. Only files matching `*_original.cbz` are removed; make sure you no longer need the backups before running.

### pdf_to_cbz.py

**Purpose:** Recursively converts each `.pdf` into a CBZ archive and optimizes the result.

**Arguments and environment:**
- `--directory PATH` (or `PDF_TO_CBZ_DIR`; otherwise prompted)
- `--quality N` — JPEG quality passed to the CBZ optimizer, default `100`
- `--max-height N` — maximum image height passed to the CBZ optimizer, default `1024`

**Example:**

```bash
python -m scripts.pdf_to_cbz --directory ~/pdfs --quality 100 --max-height 1024
```

**Behavior and output:** Requires Poppler. For each PDF, creates a sibling directory named after the PDF and writes page images (`<pdf_name>_001.png`, `<pdf_name>_002.png`, …), zips the directory into `<pdf_name>.cbz`, then runs the CBZ optimizer on it. Existing generated page images in that directory are cleaned before conversion; the source PDF is not modified. Non-PDF files are skipped.

```text
Processing directory: /home/user/pdfs
✅ Converted: /home/user/pdfs/issue.pdf

Processing complete. 🥳

----------------------------------------
✅ Successfully converted 1
⚠️ Skipped file 0
🛑 Failed to convert 0
```

**Safety:** Writes new files (`.cbz` and the page-image directory) alongside the source PDFs; it does not delete source PDFs. Re-running overwrites the generated CBZ and matching generated PNGs.

### pdf_to_txt.py

**Purpose:** Recursively extracts text from PDFs using `pdfplumber` and writes a plain-text file next to each source PDF.

**Arguments and environment:**
- `--directory PATH` (or `PDF_TO_TXT_DIR`; otherwise prompted)

**Example:**

```bash
python -m scripts.pdf_to_txt --directory ~/pdfs
```

**Behavior and output:** Writes `<pdf_name>.txt` alongside each PDF, using layout-aware extraction where possible and separating pages with a blank line. Non-PDF files are skipped.

```text
Processing directory: /home/user/pdfs
✅ Converted: /home/user/pdfs/sample.pdf

Processing complete. 🥳

----------------------------------------
✅ Successfully converted 1
⚠️ Skipped file 0
🛑 Failed to convert 0
```

**Safety:** Does not modify the PDF, but overwrites any existing `<pdf_name>.txt` file with the same name as a source PDF.

## Linting & Code Quality

Install the development requirements first (`pip install -r requirements.dev.txt`), then check code quality and style using the project's .pylintrc:

```bash
pylint --rcfile=.pylintrc scripts tests
```

## Running Tests

Install the development requirements first (`pip install -r requirements.dev.txt`), then run all tests:

```bash
pytest
```

## Running Tests with Coverage

With the development requirements installed, run all tests and check code coverage:

```bash
coverage run -m pytest && coverage report --include=scripts/*
```

## License

This project is licensed under the [MIT License](LICENSE).
