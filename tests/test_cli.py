import io
import json

from cache_header_lint.cli import main

GOOD = "HTTP/2 200\ncontent-type: text/html\ncache-control: no-cache\netag: x\n"


def test_stdin_ok(monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO(GOOD))
    assert main([]) == 0
    assert "kind html" in capsys.readouterr().out


def test_file_json_error(tmp_path, capsys):
    f = tmp_path / "h.txt"
    f.write_text("HTTP/2 200\ncache-control: public, private\n")
    assert main([str(f), "--json"]) == 1
    assert json.loads(capsys.readouterr().out)["errors"] == 1


def test_strict_and_kind(tmp_path):
    f = tmp_path / "h.txt"
    f.write_text("HTTP/2 200\ncache-control: max-age=60\netag: x\n")
    assert main([str(f), "--kind", "asset"]) == 0
    assert main([str(f), "--kind", "asset", "--strict"]) == 1


def test_empty_and_missing(monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO("  "))
    assert main([]) == 2
    assert main(["/nonexistent/headers.txt"]) == 2
