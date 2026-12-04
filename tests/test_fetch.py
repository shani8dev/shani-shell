"""bridge/fetch.py against a real local web server and the yt-dlp stand-in.

Each test reads what a person would see: the bytes on disk, the events the
Downloads window shows, the words of an error. The server records the requests
it was sent, so "it carried on from the bytes it had" is a Range header seen,
not a hope.
"""
from __future__ import annotations

import http.server
import json
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import shutil

import pytest

# files are fetched by aria2c (shani-tools-network); where it is not installed
# (a bare host) these run in the dev container: sh dev/check.sh shell=downloads
needs_aria2 = pytest.mark.skipif(not shutil.which("aria2c"), reason="aria2c is not installed here")

ROOT = Path(__file__).resolve().parents[1]
FETCH = ROOT / "bridge" / "fetch.py"
FAKE = ROOT / "dev" / "fake-yt-dlp.py"
BLOB = bytes(range(256)) * 4000            # 1 MB, every byte value
SEEN: list[dict] = []


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def body(self, data: bytes, ctype="application/octet-stream", ranges=True, extra=None, slow=False):
        rng = self.headers.get("Range")
        start, status = 0, 200
        if ranges and rng and rng.startswith("bytes="):
            a, _, b = rng[6:].partition("-")
            start = int(a)
            end = int(b) if b else len(data) - 1
            status = 206
            part = data[start:end + 1]
        else:
            part = data
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(part)))
        if status == 206:
            self.send_header("Content-Range", f"bytes {start}-{start + len(part) - 1}/{len(data)}")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command == "HEAD":
            return
        if slow:
            for i in range(0, len(part), 16384):
                self.wfile.write(part[i:i + 16384])
                time.sleep(0.05)              # ~320 KB/s: a pause lands part-way
        else:
            self.wfile.write(part)

    def do_GET(self):
        SEEN.append({"path": self.path, "range": self.headers.get("Range")})
        if self.path == "/file.bin":
            self.body(BLOB)
        elif self.path == "/noresume.bin":
            self.body(BLOB, ranges=False)
        elif self.path == "/slow.bin":
            self.body(BLOB, slow=True)
        elif self.path == "/clip.mp4":
            self.body(BLOB[:200000], ctype="video/mp4")
        elif self.path == "/named":
            self.body(b"report", extra={"Content-Disposition": 'attachment; filename="Quarterly report.pdf"'})
        elif self.path.startswith("/watch") or self.path.startswith("/live") or self.path.startswith("/unsupported"):
            self.body(b"<html>a page</html>", ctype="text/html", ranges=False)
        else:
            self.send_error(404)


@pytest.fixture(scope="module")
def server():
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def env(server, **kw):
    e = dict(os.environ, SHANI_YTDLP=f"{sys.executable} {FAKE}", FAKE_YTDLP_MEDIA=f"{server}/clip.mp4")
    e.update(kw)
    return e


def run(args, e, timeout=30):
    p = subprocess.run([sys.executable, str(FETCH)] + args, capture_output=True, text=True, env=e, timeout=timeout)
    return p.returncode, [json.loads(l) for l in p.stdout.splitlines() if l.startswith("{")]


@needs_aria2
def test_a_file_arrives_whole_under_its_own_name(server, tmp_path):
    code, ev = run(["get", f"{server}/file.bin", str(tmp_path)], env(server))
    assert code == 0, ev
    assert ev[0] == {"event": "start", "name": "file.bin", "total": len(BLOB)}
    assert ev[-1] == {"event": "done", "path": str(tmp_path / "file.bin")}
    assert (tmp_path / "file.bin").read_bytes() == BLOB
    assert not list(tmp_path.glob("*.part"))


@needs_aria2
def test_the_name_the_server_gives_wins(server, tmp_path):
    code, ev = run(["get", f"{server}/named", str(tmp_path)], env(server))
    assert code == 0 and (tmp_path / "Quarterly report.pdf").read_bytes() == b"report"


@needs_aria2
def test_a_name_in_use_is_never_written_over(server, tmp_path):
    (tmp_path / "file.bin").write_bytes(b"mine")
    code, ev = run(["get", f"{server}/file.bin", str(tmp_path)], env(server))
    assert code == 0
    assert (tmp_path / "file.bin").read_bytes() == b"mine"
    assert (tmp_path / "file (2).bin").read_bytes() == BLOB


@needs_aria2
def test_a_server_that_will_not_resume_starts_over_cleanly(server, tmp_path):
    # stopped part-way, then the server refuses ranges: what is on disk must be
    # the file, not stale bytes in front of a fresh copy
    p = subprocess.Popen([sys.executable, str(FETCH), "get", f"{server}/noresume.bin", str(tmp_path)],
                         stdout=subprocess.PIPE, text=True, env=env(server))
    p.stdout.readline()
    p.send_signal(signal.SIGTERM)
    p.communicate(timeout=10)
    code, ev = run(["get", f"{server}/noresume.bin", str(tmp_path), "--name", "noresume.bin"], env(server))
    assert code == 0, ev
    assert (tmp_path / "noresume.bin").read_bytes() == BLOB


@needs_aria2
def test_pause_keeps_what_arrived_and_a_second_run_carries_on(server, tmp_path):
    p = subprocess.Popen([sys.executable, str(FETCH), "get", f"{server}/slow.bin", str(tmp_path)],
                         stdout=subprocess.PIPE, text=True, env=env(server))
    for line in p.stdout:
        if '"progress"' in line:
            break
    p.send_signal(signal.SIGTERM)
    rest = p.stdout.read()
    assert p.wait(timeout=10) == 143
    assert '"paused"' in rest
    assert (tmp_path / "slow.bin.aria2").exists()             # aria2 can carry on from here
    SEEN.clear()
    code, ev = run(["get", f"{server}/slow.bin", str(tmp_path), "--name", "slow.bin"], env(server), timeout=60)
    assert code == 0 and (tmp_path / "slow.bin").read_bytes() == BLOB
    # the file's bytes were asked for from where it stopped, not from byte 0 (the
    # 0-0 read is fetch.py looking at what the link is, before aria2 starts)
    data = [r["range"] for r in SEEN if r["path"] == "/slow.bin" and r["range"] and r["range"] != "bytes=0-0"]
    assert data and all(int(r[6:].split("-")[0]) > 0 for r in data), SEEN


@needs_aria2
def test_a_missing_file_says_so_and_leaves_nothing(server, tmp_path):
    code, ev = run(["get", f"{server}/nothing-here.zip", str(tmp_path)], env(server))
    assert code == 1
    assert ev[-1]["event"] == "error" and "404" in ev[-1]["error"]
    assert not list(tmp_path.iterdir())


def test_an_unknown_site_is_named_as_such(tmp_path):
    code, ev = run(["get", "http://no-such-host.invalid/x.zip", str(tmp_path)], dict(os.environ))
    assert code == 1 and "could not find that site" in ev[-1]["error"]


@pytest.mark.parametrize("bad", ["file:///etc/passwd", "-x", "ftp://example.com/a", "data:text/plain,hi"])
def test_only_web_links_are_fetched(bad, tmp_path):
    code, ev = run(["get", bad, str(tmp_path)], dict(os.environ))
    assert code == 2 and "only web links" in ev[-1]["error"]
    code, ev = run(["resolve", bad], dict(os.environ))
    assert code == 1 and not ev[-1]["ok"]


def test_a_video_page_is_got_through_yt_dlp(server, tmp_path):
    log = tmp_path / "yt.log"
    code, ev = run(["get", f"{server}/watch?v=abc", str(tmp_path)], env(server, FAKE_YTDLP_LOG=str(log)))
    assert code == 0, ev
    assert ev[0] == {"event": "start", "name": "Test clip", "total": 0}
    assert any(e["event"] == "progress" and e["total"] == 200000 for e in ev)
    assert (tmp_path / "Test clip.mp4").read_bytes() == BLOB[:200000]
    argv = json.loads(log.read_text().splitlines()[0])["argv"]
    assert argv[-2:] == ["--", f"{server}/watch?v=abc"]       # never read as an option
    assert "bv*+ba/b" in argv


def test_the_sound_only_from_a_page(server, tmp_path):
    code, ev = run(["get", f"{server}/watch?v=abc", str(tmp_path), "--audio"], env(server))
    assert code == 0 and (tmp_path / "Test clip.mp3").exists()


def test_a_page_with_nothing_to_get_says_so(server, tmp_path):
    code, ev = run(["get", f"{server}/unsupported", str(tmp_path)], env(server))
    assert code == 1 and "web page, not a file" in ev[-1]["error"]


def test_a_page_without_yt_dlp_says_what_is_missing(server, tmp_path):
    e = dict(os.environ, PATH="/nonexistent")
    e.pop("SHANI_YTDLP", None)
    code, ev = run(["get", f"{server}/watch?v=abc", str(tmp_path)], e)
    assert code == 1 and "yt-dlp, which is not installed" in ev[-1]["error"]


def test_resolve_hands_a_media_link_back_as_it_is(server):
    code, ev = run(["resolve", f"{server}/clip.mp4"], env(server))
    assert code == 0 and ev[0]["via"] == "direct" and ev[0]["url"] == f"{server}/clip.mp4"


def test_resolve_reads_a_page_for_its_stream(server):
    code, ev = run(["resolve", f"{server}/live/news"], env(server))
    assert code == 0, ev
    assert ev[0] == {"ok": True, "url": f"{server}/clip.mp4", "title": "Test clip",
                     "thumbnail": "https://example.invalid/t.jpg", "live": True, "via": "yt-dlp"}


def test_resolve_a_page_with_nothing_playable(server):
    code, ev = run(["resolve", f"{server}/unsupported"], env(server))
    assert code == 1 and "nothing" in ev[0]["error"] or "no video" in ev[0]["error"]
