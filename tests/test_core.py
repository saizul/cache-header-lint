import pytest

from cache_header_lint import guess_kind, lint, parse_cache_control, parse_headers


def hdr(*lines, status="HTTP/2 200"):
    return "\n".join([status, *lines]) + "\n"


def codes(raw, **kw):
    return [f.code for f in lint(raw, **kw).findings]


def test_parse_headers_last_response_wins():
    raw = "HTTP/1.1 301 Moved\nLocation: /x\n\nHTTP/2 200\ncache-control: max-age=60\n"
    status, h = parse_headers(raw)
    assert status == 200 and h["cache-control"] == ["max-age=60"]


def test_parse_headers_crlf_and_repeats():
    status, h = parse_headers("HTTP/1.1 200 OK\r\nVary: Accept\r\nVary: Origin\r\n")
    assert status == 200 and h["vary"] == ["Accept", "Origin"]


def test_parse_cache_control():
    assert parse_cache_control('public, max-age=600, s-maxage="60", Immutable') == {
        "public": None,
        "max-age": "600",
        "s-maxage": "60",
        "immutable": None,
    }


@pytest.mark.parametrize(
    ("url", "ct", "kind"),
    [
        ("https://e.com/", None, "html"),
        ("https://e.com/a.css?v=1", None, "asset"),
        (None, "image/webp", "asset"),
        (None, "text/html; charset=utf-8", "html"),
        ("https://e.com/wp-json/wp/v2/posts", "application/json", "api"),
        ("https://e.com/feed.xml", "application/rss+xml", "other"),
    ],
)
def test_guess_kind(url, ct, kind):
    assert guess_kind(url, ct) == kind


def test_good_versioned_asset():
    raw = hdr("content-type: text/css", "cache-control: public, max-age=31536000, immutable")
    assert codes(raw, url="https://e.com/app.3f9a1c2b.css") == []


def test_versioned_asset_short_ttl():
    raw = hdr("content-type: application/javascript", "cache-control: max-age=3600", "etag: x")
    assert "asset-short-ttl" in codes(raw, url="https://e.com/app.js?ver=6.4")


def test_versioned_asset_not_immutable_info():
    raw = hdr("content-type: font/woff2", "cache-control: max-age=31536000")
    assert codes(raw, url="https://e.com/f.woff2?v=2") == ["asset-not-immutable"]


def test_asset_no_store():
    assert "asset-no-store" in codes(hdr("content-type: image/png", "cache-control: no-store"))


def test_unversioned_long_ttl_no_validator():
    raw = hdr("content-type: image/png", "cache-control: max-age=2592000")
    assert "long-ttl-unversioned" in codes(raw, url="https://e.com/logo.png")


def test_no_cache_control():
    assert "no-cache-control" in codes(hdr("content-type: text/html"))


def test_expires_only():
    assert "expires-only" in codes(
        hdr("content-type: text/html", "expires: Thu, 01 Jan 2026 00:00:00 GMT")
    )


def test_pragma_only():
    assert "pragma-only" in codes(hdr("content-type: text/html", "pragma: no-cache"))


def test_conflicts():
    c = codes(
        hdr("content-type: text/html", "cache-control: no-store, max-age=60, public, private")
    )
    assert "conflict-no-store" in c and "conflict-public-private" in c


def test_bad_max_age():
    assert "bad-max-age" in codes(hdr("cache-control: max-age=abc"))


def test_cookie_with_shared_cache():
    raw = hdr(
        "content-type: text/html", "cache-control: public, max-age=60", "set-cookie: s=1", "etag: x"
    )
    assert "shared-cache-cookie" in codes(raw)


def test_html_cookie_cacheable():
    raw = hdr(
        "content-type: text/html",
        "cache-control: max-age=0, must-revalidate",
        "set-cookie: a=1",
        "etag: x",
    )
    assert "html-cookie-cacheable" in codes(raw)


def test_html_long_ttl_and_immutable():
    c = codes(hdr("content-type: text/html", "cache-control: max-age=86400, immutable", "etag: x"))
    assert "html-long-ttl" in c and "html-immutable" in c


def test_html_good():
    raw = hdr("content-type: text/html", "cache-control: no-cache", 'etag: "abc"')
    assert codes(raw) == []


def test_no_validator():
    assert "no-validator" in codes(hdr("content-type: text/html", "cache-control: max-age=300"))


def test_vary():
    assert "vary-star" in codes(hdr("cache-control: no-cache", "vary: *", "etag: x"))
    assert "vary-user-agent" in codes(
        hdr("cache-control: no-cache", "vary: Accept-Encoding, User-Agent", "etag: x")
    )


def test_immutable_without_max_age():
    assert "immutable-without-max-age" in codes(
        hdr("cache-control: public, immutable"), kind="asset"
    )


def test_api_cookie():
    raw = hdr("content-type: application/json", "cache-control: max-age=60", "set-cookie: x=1")
    assert "api-cookie-cacheable" in codes(raw, url="https://e.com/api/me")


def test_permanent_redirect_info():
    assert "permanent-redirect-uncached" in codes(
        "HTTP/1.1 301 Moved\nlocation: /new\n", kind="other"
    )


def test_stale_age():
    raw = hdr(
        "content-type: text/html", "cache-control: s-maxage=60, max-age=0", "age: 120", "etag: x"
    )
    assert "stale" in codes(raw)


def test_result_dict():
    d = lint(hdr("cache-control: no-store, max-age=5")).as_dict()
    assert d["errors"] == 1 and d["cache_control"]["no-store"] is None


def test_stale_while_revalidate():
    assert "swr-without-max-age" in codes(
        hdr("cache-control: stale-while-revalidate=60", "etag: x")
    )
    assert "bad-swr" in codes(hdr("cache-control: max-age=60, stale-while-revalidate", "etag: x"))
    assert "swr-without-max-age" not in codes(
        hdr("cache-control: max-age=60, stale-while-revalidate=30", "etag: x")
    )


def test_cdn_cache_control_info():
    raw = hdr(
        "content-type: text/html",
        "cache-control: no-cache",
        "etag: x",
        "cdn-cache-control: max-age=600",
    )
    assert "cdn-override" in codes(raw)


def test_cdn_status():
    raw = hdr(
        "content-type: image/png",
        "cache-control: public, max-age=31536000, immutable",
        "cf-cache-status: DYNAMIC",
    )
    c = codes(raw, url="https://e.com/a.1a2b3c4d.png")
    assert "cdn-status" in c and "asset-not-edge-cached" in c
    hit = hdr("content-type: text/html", "cache-control: no-cache", "etag: x", "x-cache: HIT")
    assert codes(hit) == ["cdn-status"]
