# Security Policy

## Supported versions

python-utils is actively developed. Security fixes land on `main` and ship with the next release where releases exist.

| Version | Supported |
| --- | --- |
| Latest release | ✅ |
| `main` | ✅ |
| Older releases | ❌ |

## Reporting a vulnerability

Please do not open a public issue for security problems. Report privately through GitHub's **Report a vulnerability** form:

<https://github.com/justinmstuart/python-utils/security/advisories/new>

Include how you found the issue and, if you can, the exact steps or configuration that triggers it. Expect a response within a few days.

## Scope notes

- These scripts operate locally on directories you specify and make no network requests.
- Some scripts modify or delete files. `cbz_processor.py` writes `*_original.cbz` backups before rewriting archives; `cbz_clean_up.py` recursively deletes `*_original.cbz` files; `trim_filenames.py` renames files. Review the README and test on a copy of important files first.
- Scripts read directory paths from CLI flags, environment variables, or interactive prompts; do not commit `.env` files or personal file paths.
