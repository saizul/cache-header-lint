# cache-header-lint

[![CI](https://github.com/saizul/cache-header-lint/actions/workflows/ci.yml/badge.svg)](https://github.com/saizul/cache-header-lint/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/saizul/cache-header-lint?sort=semver)](https://github.com/saizul/cache-header-lint/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Stars](https://img.shields.io/github/stars/saizul/cache-header-lint?style=social)](https://github.com/saizul/cache-header-lint/stargazers)

**Pipe in `curl -sI` and get a clear verdict on your caching headers: what is wrong, why it matters, and what to set instead.**

Caching bugs are expensive in both directions: an HTML page cached for a day hides your fixes, a versioned CSS file cached for an hour wastes bandwidth, and a page that sets a cookie but says `public` can leak one visitor's session to the next through a CDN. `cache-header-lint` reads raw response headers and flags these mistakes.

## Checks

- **Errors:** `no-store` mixed with `max-age`/`public`; `public` and `private` together; `Set-Cookie` with shared caching; HTML marked `immutable`; invalid `max-age`
- **Warnings:** no `Cache-Control`; only `Expires`; short TTL on versioned assets; long TTL on unversioned assets with no validator; HTML cached for hours without revalidation; HTML or API responses that set cookies without `private`; `Vary: *` and `Vary: User-Agent`; short-lived responses without `ETag`/`Last-Modified`
- **Info:** add `immutable` to fingerprinted assets; `Pragma`-only; uncached permanent redirects; `Age` beyond the freshness lifetime

The response kind (HTML, asset, API) is detected from the URL and `Content-Type`, or set with `--kind`. With redirect chains (`curl -sIL`) the last response is checked.

## Quick start

```bash
curl -sI https://example.com/ | cache-header-lint --url https://example.com/
curl -sI "https://example.com/wp-content/themes/x/style.css?ver=6.4" | cache-header-lint --url "https://example.com/wp-content/themes/x/style.css?ver=6.4"
cache-header-lint headers.txt --kind asset --json
```

```python
from cache_header_lint import lint

result = lint(raw_headers, url=url)
print(result.findings)
```

The tool never makes network requests itself.

## Exit codes

`0` no errors, `1` errors (or warnings with `--strict`), `2` no input.

## Install

```bash
pip install git+https://github.com/saizul/cache-header-lint@v0.1.0
```

Python 3.11+, no runtime dependencies. Wheels and an sdist are attached to each [GitHub release](https://github.com/saizul/cache-header-lint/releases).

## Roadmap and good first issues

- Read HAR files and lint every entry
- Batch mode: one URL per line with headers files
- Check `CDN-Cache-Control` and `Surrogate-Control`
- Recommend a header value for each finding
- Add Cloudflare `cf-cache-status` hints
- Add SARIF output
- Detect `stale-while-revalidate` misuse
- Add a GitHub Action example

## Contributing

Issues and pull requests are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md). Security reports: [SECURITY.md](SECURITY.md).

## License

MIT, Saizul Amin.
