# Contributing to envguard

Thanks for taking the time to contribute!

## Getting started

```bash
git clone https://github.com/IvanowGG/envguard.git
cd envguard
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
python -m pip install -e ".[dev]"
```

## Before opening a pull request

1. Add or update tests in `tests/` for any behaviour change.
2. Make sure everything passes locally:

   ```bash
   python -m pytest
   ruff check .
   ruff format --check .
   ```

3. Add a line under `## [Unreleased]` in `CHANGELOG.md`.
4. Use [Conventional Commits](https://www.conventionalcommits.org/) for commit messages,
   e.g. `feat: add list type` or `fix: handle empty quoted values`.

## Adding a new value type

1. Write a validator in `src/envguard/validators.py` and register it in `VALIDATORS`.
2. Declare its allowed options in `_TYPE_KEYS` in `src/envguard/schema.py`.
3. Teach `infer.py` and `example.py` about it if it makes sense.
4. Add valid and invalid cases to `tests/test_validators.py` and document it in the README.

## Reporting bugs

Please open an issue with the envguard version (`envguard --version`), your OS, a minimal
schema and `.env` that reproduce the problem (with any real secrets removed), and the output
you expected.
