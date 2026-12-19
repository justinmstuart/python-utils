## Summary

<!-- What changed and why. Reference the issue with "Closes #N" when one exists. -->

## Testing

<!-- How you verified the change. CI runs:

pylint --rcfile=.pylintrc scripts tests
pytest

-->

## Checklist

- [ ] Tests were added or updated for script behavior changes.
- [ ] `pylint --rcfile=.pylintrc scripts tests` and `pytest` pass.
- [ ] README usage examples and destructive-operation warnings were updated if behavior changed.
- [ ] No generated media, PDFs, CBZ backups, or `.env` files are committed.
