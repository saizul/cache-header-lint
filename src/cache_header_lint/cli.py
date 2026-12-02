"""Command line interface: cache-header-lint [FILE] [--url URL] [--kind KIND]."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .core import lint


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="cache-header-lint",
        description="Lint HTTP caching headers. Pipe in `curl -sI URL` output.",
    )
    p.add_argument("--version", action="version", version=f"cache-header-lint {__version__}")
    p.add_argument(
        "file", nargs="?", default="-", help="file with response headers (default stdin)"
    )
    p.add_argument("--url", help="the URL the headers came from (helps classify the response)")
    p.add_argument("--kind", choices=["html", "asset", "api", "other"], help="override detection")
    p.add_argument("--json", action="store_true")
    p.add_argument("--strict", action="store_true", help="fail on warnings too")
    args = p.parse_args(argv)
    try:
        raw = sys.stdin.read() if args.file == "-" else Path(args.file).read_text(encoding="utf-8")
    except OSError as exc:
        print(f"cache-header-lint: {exc}", file=sys.stderr)
        return 2
    if not raw.strip():
        print("cache-header-lint: no headers given", file=sys.stderr)
        return 2
    r = lint(raw, url=args.url, kind=args.kind)
    if args.json:
        print(json.dumps(r.as_dict(), indent=2))
    else:
        print(f"status {r.status} kind {r.kind} cache-control {r.cache_control or '-'}")
        for f in r.findings:
            print(f"  {f}")
        print(f"  {r.errors} error(s), {r.warnings} warning(s)")
    return 1 if r.errors or (args.strict and r.warnings) else 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
