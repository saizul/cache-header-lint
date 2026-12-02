# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- Reports `cf-cache-status` / `X-Cache` and warns when a static asset is not cached at the edge
- `stale-while-revalidate` checks and notes for `CDN-Cache-Control` / `Surrogate-Control`

## [0.1.0] - 2026-12-02

### Added

- Raw header parser for curl -I output with redirect chains
- Error, warning and info checks for HTML, assets and APIs
- Text/JSON output with CI exit codes
