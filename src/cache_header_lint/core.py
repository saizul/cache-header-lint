"""Lint HTTP caching headers (Cache-Control, ETag, Vary, Expires) for a response."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlsplit

ASSET_EXT = (
    ".css",
    ".js",
    ".mjs",
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".avif",
    ".svg",
    ".ico",
    ".woff",
    ".woff2",
    ".ttf",
    ".otf",
    ".mp4",
    ".webm",
)
DAY = 86400
_VERSIONED = re.compile(r"([.\-_][0-9a-f]{6,}\.)|([?&](v|ver|version|hash)=)", re.I)


@dataclass
class Finding:
    code: str
    level: str  # error | warning | info
    message: str

    def __str__(self) -> str:
        return f"{self.level}: {self.code}: {self.message}"


@dataclass
class Result:
    kind: str
    status: int | None
    cache_control: dict[str, str | None] = field(default_factory=dict)
    findings: list[Finding] = field(default_factory=list)

    @property
    def errors(self) -> int:
        return sum(f.level == "error" for f in self.findings)

    @property
    def warnings(self) -> int:
        return sum(f.level == "warning" for f in self.findings)

    def as_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "status": self.status,
            "cache_control": self.cache_control,
            "errors": self.errors,
            "warnings": self.warnings,
            "findings": [f.__dict__ for f in self.findings],
        }


def parse_headers(raw: str) -> tuple[int | None, dict[str, list[str]]]:
    """Parse ``curl -I`` style text. With several responses (redirects) the last one wins."""
    blocks = re.split(r"\r?\n\s*\r?\n", raw.strip())
    block = [b for b in blocks if b.strip()][-1] if raw.strip() else ""
    status: int | None = None
    headers: dict[str, list[str]] = {}
    for line in block.splitlines():
        line = line.rstrip("\r")
        m = re.match(r"^HTTP/\S+\s+(\d{3})", line)
        if m:
            status = int(m.group(1))
            continue
        if ":" in line:
            k, v = line.split(":", 1)
            headers.setdefault(k.strip().lower(), []).append(v.strip())
    return status, headers


def parse_cache_control(value: str) -> dict[str, str | None]:
    out: dict[str, str | None] = {}
    for part in value.split(","):
        part = part.strip()
        if not part:
            continue
        if "=" in part:
            k, v = part.split("=", 1)
            out[k.strip().lower()] = v.strip().strip('"')
        else:
            out[part.lower()] = None
    return out


def _int(v: str | None) -> int | None:
    try:
        return int(v) if v is not None else None
    except ValueError:
        return None


def guess_kind(url: str | None, content_type: str | None) -> str:
    ct = (content_type or "").lower()
    path = urlsplit(url).path.lower() if url else ""
    if "text/html" in ct or path.endswith((".html", ".htm")):
        return "html"
    if (
        path.endswith(ASSET_EXT)
        or ct.startswith(("image/", "font/", "video/", "text/css"))
        or "javascript" in ct
    ):
        return "asset"
    if "json" in ct or "/api/" in path or "/wp-json/" in path:
        return "api"
    return "html" if not path or path.endswith("/") else "other"


def lint(raw_headers: str, url: str | None = None, kind: str | None = None) -> Result:
    status, h = parse_headers(raw_headers)
    first = {k: v[0] for k, v in h.items()}
    cc_raw = ", ".join(h.get("cache-control", []))
    cc = parse_cache_control(cc_raw) if cc_raw else {}
    k = kind or guess_kind(url, first.get("content-type"))
    res = Result(kind=k, status=status, cache_control=cc)
    add = res.findings.append
    max_age = _int(cc.get("max-age"))
    s_maxage = _int(cc.get("s-maxage"))
    versioned = bool(url and _VERSIONED.search(url))

    if "max-age" in cc and max_age is None:
        add(Finding("bad-max-age", "error", f"max-age={cc['max-age']!r} is not an integer"))
    if not cc:
        if "expires" in h:
            add(Finding("expires-only", "warning", "only Expires is set; add Cache-Control"))
        else:
            add(
                Finding(
                    "no-cache-control",
                    "warning",
                    "no Cache-Control; caches will guess (heuristic freshness)",
                )
            )
    if "no-store" in cc and (max_age or s_maxage or "public" in cc):
        add(
            Finding("conflict-no-store", "error", "no-store conflicts with max-age/s-maxage/public")
        )
    if "public" in cc and "private" in cc:
        add(Finding("conflict-public-private", "error", "both public and private are set"))
    if "set-cookie" in h and ("public" in cc or s_maxage):
        add(
            Finding(
                "shared-cache-cookie", "error", "response sets a cookie but allows shared caching"
            )
        )
    swr = _int(cc.get("stale-while-revalidate"))
    if "stale-while-revalidate" in cc and swr is None:
        add(Finding("bad-swr", "error", "stale-while-revalidate needs a number of seconds"))
    elif swr is not None and max_age is None and s_maxage is None:
        add(
            Finding(
                "swr-without-max-age",
                "warning",
                "stale-while-revalidate has no effect without max-age",
            )
        )
    for cdn_h in ("cdn-cache-control", "surrogate-control"):
        if cdn_h in h:
            add(
                Finding(
                    "cdn-override",
                    "info",
                    f"{cdn_h} is set; the CDN uses it instead of Cache-Control",
                )
            )
    if "immutable" in cc and not max_age:
        add(
            Finding(
                "immutable-without-max-age", "warning", "immutable has no effect without max-age"
            )
        )
    vary = ",".join(h.get("vary", [])).lower()
    if vary.strip() == "*":
        add(Finding("vary-star", "warning", "Vary: * makes the response effectively uncacheable"))
    elif "user-agent" in vary:
        add(
            Finding(
                "vary-user-agent",
                "warning",
                "Vary: User-Agent fragments caches; vary on a smaller header",
            )
        )
    if "pragma" in h and not cc:
        add(Finding("pragma-only", "info", "Pragma is HTTP/1.0 only; use Cache-Control"))
    if status in (301, 308) and (max_age is None or max_age == 0):
        add(Finding("permanent-redirect-uncached", "info", "permanent redirect without max-age"))

    if k == "asset":
        if "no-store" in cc:
            add(Finding("asset-no-store", "warning", "static asset is never cached"))
        elif max_age is not None and versioned and max_age < 30 * DAY:
            add(
                Finding(
                    "asset-short-ttl",
                    "warning",
                    f"versioned asset cached {max_age}s; use 1 year + immutable",
                )
            )
        elif max_age is not None and max_age < DAY and "no-cache" not in cc:
            add(Finding("asset-short-ttl", "warning", f"asset cached only {max_age}s"))
        if versioned and max_age and max_age >= 30 * DAY and "immutable" not in cc:
            add(
                Finding(
                    "asset-not-immutable", "info", "add immutable to skip revalidation on reload"
                )
            )
        if (
            not versioned
            and max_age
            and max_age > 7 * DAY
            and "etag" not in h
            and "last-modified" not in h
        ):
            add(
                Finding(
                    "long-ttl-unversioned",
                    "warning",
                    "long cache on an unversioned URL with no validator",
                )
            )
    elif k == "html":
        if max_age and max_age > 3600 and "must-revalidate" not in cc and "no-cache" not in cc:
            add(
                Finding(
                    "html-long-ttl",
                    "warning",
                    f"HTML cached {max_age}s in browsers; updates appear late",
                )
            )
        if "immutable" in cc:
            add(Finding("html-immutable", "error", "HTML marked immutable"))
        if "set-cookie" in h and "private" not in cc and "no-store" not in cc and cc:
            add(
                Finding(
                    "html-cookie-cacheable",
                    "warning",
                    "HTML sets a cookie; consider private or no-store",
                )
            )
    elif k == "api" and "set-cookie" in h and "private" not in cc and "no-store" not in cc:
        add(
            Finding(
                "api-cookie-cacheable",
                "warning",
                "API response sets a cookie without private/no-store",
            )
        )

    revalidates = "no-cache" in cc or (max_age is not None and max_age <= 3600)
    if (
        revalidates
        and "etag" not in h
        and "last-modified" not in h
        and "no-store" not in cc
        and k != "api"
    ):
        add(
            Finding("no-validator", "warning", "short-lived response without ETag or Last-Modified")
        )
    cdn = (first.get("cf-cache-status") or first.get("x-cache") or "").upper()
    if cdn:
        res.findings.append(Finding("cdn-status", "info", f"CDN cache status: {cdn}"))
        if k == "asset" and any(s in cdn for s in ("DYNAMIC", "BYPASS")):
            add(
                Finding(
                    "asset-not-edge-cached",
                    "warning",
                    f"static asset not cached at the edge ({cdn})",
                )
            )
    age = _int(first.get("age"))
    limit = s_maxage if s_maxage is not None else max_age
    if age is not None and limit is not None and age > limit:
        add(Finding("stale", "info", f"Age {age}s is beyond the freshness lifetime {limit}s"))
    return res
