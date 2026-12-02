# Contributing to cache-header-lint

Thanks for helping out.

## Development setup

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
ruff check . && ruff format --check . && mypy && pytest
```

All four must pass; CI runs them on Python 3.11, 3.12 and 3.13. Tests never touch the network.

## Pull requests

- One change per PR, with a test.
- Update `CHANGELOG.md` under *Unreleased*.
- Keep the library dependency-free.

## Good first issues

- Read HAR files and lint every entry
- Batch mode: one URL per line with headers files
- Check `CDN-Cache-Control` and `Surrogate-Control`
- Recommend a header value for each finding
- Add Cloudflare `cf-cache-status` hints
- Add SARIF output
- Detect `stale-while-revalidate` misuse
- Add a GitHub Action example
