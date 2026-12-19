# Python Utils

[![Tests](https://github.com/justinmstuart/python-utils/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/justinmstuart/python-utils/actions/workflows/tests.yml)

This is a collection of Python scripts to automate tasks.

## Available Scripts

Scripts are fully tested, linted, and compatible with both direct execution and Python's module runner (-m).

- **scripts/trim_filenames.py**: Recursively removes a specified number of characters from the beginning of filenames in a directory and its subdirectories.
- **scripts/mp3_metadata_stripper.py**: Recursively removes metadata from mp3 and m4a files in a directory and its subdirectories.
- **scripts/cbz_processor.py**: Compresses and optimizes CBZ files in a directory (see script for details).
- **scripts/cbz_clean_up.py**: Recursively deletes CBZ backup files ending in `_original.cbz`.
- **scripts/pdf_to_cbz.py**: Recursively converts PDF files into CBZ archives, then optimizes them with the CBZ processor.
- **scripts/pdf_to_txt.py**: Recursively extracts text from PDF files into plain `.txt` files alongside each source PDF.

## Requirements

- Python 3.12+
- Poppler (required by `pdf2image` for `scripts/pdf_to_cbz.py`; provides `pdftoppm`/`pdftocairo`)

## Getting Started

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Running Scripts

You can run any script directly or as a module:

```bash
python -m scripts.trim_filenames
python -m scripts.mp3_metadata_stripper
python -m scripts.cbz_processor
python -m scripts.cbz_clean_up
python -m scripts.pdf_to_cbz
python -m scripts.pdf_to_txt
```

Optional CLI arguments are also supported (environment variables and interactive prompts still work as before):

```bash
python -m scripts.trim_filenames --directory /path/to/files --chars 3
python -m scripts.mp3_metadata_stripper --directory /path/to/audio
python -m scripts.cbz_processor --directory /path/to/comics --quality 80 --max-height 1024
python -m scripts.cbz_clean_up --directory /path/to/comics
python -m scripts.pdf_to_cbz --directory /path/to/pdfs --quality 100 --max-height 1024
python -m scripts.pdf_to_txt --directory /path/to/pdfs
```

## Linting & Code Quality

To check code quality and style (using your project's .pylintrc):

```bash
pylint --rcfile=.pylintrc scripts tests
```

## Running Tests

To run all tests:

```bash
pytest
```

## Running Tests with Coverage

To run all tests and check code coverage:

```bash
coverage run -m pytest && coverage report --include=scripts/*
```
