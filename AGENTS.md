# AGENTS.md

## Project overview

Python Utils is a collection of Python 3.12+ scripts for recursive file operations: trimming filename prefixes, stripping MP3/M4A metadata, converting PDFs to CBZ or text, compressing CBZ archives, and cleaning up CBZ backup files. Scripts live under `scripts/` and are invoked as modules with `python -m scripts.<name>`.

## Repository map

- `scripts/`: CLI scripts and shared helpers.
  - `trim_filenames.py`: renames files by removing leading characters.
  - `mp3_metadata_stripper.py`: strips metadata from MP3/M4A files.
  - `cbz_processor.py`: backs up, compresses, and optionally resizes images inside CBZ archives.
  - `cbz_clean_up.py`: removes `*_original.cbz` backup files.
  - `pdf_to_cbz.py`: converts PDF pages to images and builds a CBZ archive.
  - `pdf_to_txt.py`: extracts PDF text into `.txt` files.
  - `utils.py`: shared directory resolution, summary, and printing helpers.
- `tests/`: pytest suite covering each script and shared helper.
- `requirements.txt`: Python dependencies.
- `.pylintrc`, `pytest.ini`, `.coveragerc`: lint and test configuration.
- `.github/workflows/tests.yml`: required CI install, lint, and test sequence.
- `README.md`: user-facing script reference, examples, and safety notes.

## Setup and development commands

Use Python 3.12 or later. Run commands from the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Run the same lint and test commands as CI:

```bash
pylint --rcfile=.pylintrc scripts tests
pytest
```

Optional coverage run (matching the README):

```bash
coverage run -m pytest && coverage report --include=scripts/*
```

`pdf_to_cbz.py` also requires Poppler (`pdftoppm`, `pdftocairo`, `pdfinfo`) on the host.

## Coding conventions and safeguards

- Follow `.editorconfig` and `.pylintrc`; use four-space indentation and keep functions focused.
- Preserve the target-directory precedence: `--directory`, then the script's environment variable, then interactive prompt.
- Use `python -m scripts.<name>` for module imports; keep `from scripts...` imports working.
- Destructive scripts modify files in place. Never run them against real user files during testing or debugging; use `tmp_path` copies and temporary directories.
- Keep archive extraction path-traversal checks in place. Be cautious with zip extraction limits, overwrite behavior, and partial-failure cleanup.
- Keep `README.md` command examples, safety notes, and overwrite behavior in sync with the code.
- Do not commit virtual environments, generated files, or local `.env` files.

## Testing guidance

- Tests use pytest under `tests/` with `tmp_path`, `monkeypatch`, and lightweight mocks for external dependencies.
- Add or update tests for every behavior change, especially filename edge cases, overwrite/backup behavior, error paths, and CLI argument parsing.
- Tests must not depend on real user files or live network access.
- Run the full pylint and pytest commands above before finishing.

## Adversarial review workflow

Self-review is not sufficient. Before finishing any change:

1. Run the relevant linter and test suite.
2. Spawn one or more fresh adversarial reviewer subagent(s) with the diff, changed files, and issue context. Ask them to try to break the change: correctness bugs, edge cases, data-loss risks, path traversal or resource-exhaustion issues, security problems, regressions, CLI/documentation mismatches, and missing tests.
3. Address every finding, or explicitly document why a finding is not applicable or is out of scope.
4. Rerun the lint and test commands after making fixes.
5. Do not report the change as complete until the adversarial review is finished and its findings are resolved or documented.

## Contribution checklist

Before submitting a change:

1. Review the diff for unrelated edits, generated files, and local configuration.
2. Confirm documentation and tests reflect any changed behavior.
3. Run `pylint --rcfile=.pylintrc scripts tests` and `pytest`.
4. Complete the adversarial review workflow above.
5. Use concise conventional commit messages, such as `docs: add agent instructions` or `fix: preserve original CBZ backups`.
6. Reference the relevant GitHub issue in the pull request.
