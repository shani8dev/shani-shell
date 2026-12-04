"""bridge/torrent_stream.py against a real libtorrent seeder on loopback.

What a person would see: the player is handed an address before the whole
file is here, the bytes it reads are the file's own (the start, the middle,
the end - a player reads the end first), and stopping leaves nothing behind
unless "keep" was asked for. libtorrent's Python bindings come with
libtorrent-rasterbar; where they are missing (a bare host) only the
"says what is missing" check runs - the rest run in the dev container.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BRIDGE = ROOT / "bridge" / "torrent_stream.py"
SEEDER = ROOT / "dev" / "fake-seeder.py"
try:
    import libtorrent  # noqa: F401
    HAVE_LT = True
except ImportError:
    HAVE_LT = False
needs_lt = pytest.mark.skipif(not HAVE_LT, reason="libtorrent's Python bindings are not installed here")


def test_without_libtorrent_it_says_what_is_missing(tmp_path):
    # -S: no site-packages, so libtorrent cannot be imported even where it is installed
    p = subprocess.run([sys.executable, "-S", str(BRIDGE), "serve", "magnet:?xt=urn:btih:" + "a" * 40],
                       capture_output=True, text=True, timeout=30)
    ev = [json.loads(l) for l in p.stdout.splitlines()]
    assert p.returncode == 1 and "libtorrent" in ev[-1]["error"]


@pytest.fixture
def seeded(tmp_path):
    clip = tmp_path / "seed" / "Holiday clip.mp4"
    clip.parent.mkdir()
    # bigger than the 4 MB the player is handed it at, and slow enough that the
    # middle and the end are not here yet then: reading them must wait
    clip.write_bytes(os.urandom(12 * 1024 * 1024))
    s = subprocess.Popen([sys.executable, str(SEEDER), str(clip), "--rate", "2000"],
                         stdout=subprocess.PIPE, text=True)
    info = json.loads(s.stdout.readline())
    yield clip, info
    s.kill()
    s.wait()


class Streamer:
    def __init__(self, source, port, tmp_path, *extra):
        env = dict(os.environ, XDG_CACHE_HOME=str(tmp_path / "cache"))
        (tmp_path / "cache").mkdir(exist_ok=True)
        self.p = subprocess.Popen([sys.executable, str(BRIDGE), "serve", source, "--peer", f"127.0.0.1:{port}", *extra],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=env)
        self.events = []

    def until(self, event, timeout=120):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            line = self.p.stdout.readline()
            if not line:
                break
            m = json.loads(line)
            self.events.append(m)
            if m["event"] == event:
                return m
            if m["event"] == "error":
                raise AssertionError(m["error"])
        raise AssertionError(f"no {event}: {self.events[-3:]}")

    def stop(self):
        self.p.stdin.write("stop\n")
        self.p.stdin.flush()
        rest = self.p.communicate(timeout=30)[0]
        self.events += [json.loads(l) for l in rest.splitlines() if l.startswith("{")]
        return self.p.returncode


def read(url, a, b):
    req = urllib.request.Request(url, headers={"Range": f"bytes={a}-{b}"})
    with urllib.request.urlopen(req, timeout=90) as r:
        assert r.status == 206
        return r.read()


@needs_lt
def test_a_torrent_plays_before_it_is_all_here(seeded, tmp_path):
    clip, info = seeded
    s = Streamer(info["torrent"], info["port"], tmp_path)
    meta = s.until("meta")
    assert meta["file"] == "Holiday clip.mp4" and meta["size"] == clip.stat().st_size
    ready = s.until("ready")
    have = [e["have"] for e in s.events if e["event"] == "progress"]
    assert have and have[-1] < meta["size"]                 # handed over before it was all here
    data = clip.read_bytes()
    assert read(ready["url"], 0, 63) == data[:64]
    assert read(ready["url"], len(data) - 64, len(data) - 1) == data[-64:]   # the end: an MP4's index
    mid = len(data) // 2
    assert read(ready["url"], mid, mid + 4095) == data[mid:mid + 4096]       # a seek waits for its pieces
    s.until("done")
    cache = tmp_path / "cache"
    assert any(cache.iterdir())
    assert s.stop() == 0
    assert not any(cache.iterdir())                         # nothing left behind


@needs_lt
def test_a_magnet_link_finds_its_file_through_the_peer(seeded, tmp_path):
    clip, info = seeded
    s = Streamer(info["magnet"], info["port"], tmp_path)
    assert s.until("meta")["file"] == "Holiday clip.mp4"
    ready = s.until("ready")
    assert read(ready["url"], 0, 15) == clip.read_bytes()[:16]
    s.stop()


@needs_lt
def test_keep_moves_the_finished_file_where_asked(seeded, tmp_path):
    clip, info = seeded
    keep = tmp_path / "Videos"
    s = Streamer(info["torrent"], info["port"], tmp_path, "--keep", str(keep))
    s.until("done")
    s.stop()
    kept = [e for e in s.events if e["event"] == "kept"]
    assert kept and Path(kept[0]["path"]).read_bytes() == clip.read_bytes()


@needs_lt
def test_a_range_past_the_end_is_refused(seeded, tmp_path):
    clip, info = seeded
    s = Streamer(info["torrent"], info["port"], tmp_path)
    ready = s.until("ready")
    size = clip.stat().st_size
    req = urllib.request.Request(ready["url"], headers={"Range": f"bytes={size + 10}-"})
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(req, timeout=10)
    assert e.value.code == 416
    s.stop()


@needs_lt
def test_a_torrent_with_nothing_to_play_says_so(tmp_path):
    doc = tmp_path / "seed" / "notes.txt"
    doc.parent.mkdir()
    doc.write_text("just text\n" * 1000)
    seeder = subprocess.Popen([sys.executable, str(SEEDER), str(doc)], stdout=subprocess.PIPE, text=True)
    try:
        info = json.loads(seeder.stdout.readline())
        s = Streamer(info["torrent"], info["port"], tmp_path)
        with pytest.raises(AssertionError, match="no video or sound"):
            s.until("ready")
        s.p.kill()
    finally:
        seeder.kill()


@needs_lt
def test_keep_can_be_chosen_while_it_plays(seeded, tmp_path):
    clip, info = seeded
    keep = tmp_path / "Videos"
    s = Streamer(info["torrent"], info["port"], tmp_path)
    s.until("ready")
    s.p.stdin.write(f"keep {keep}\n")
    s.p.stdin.flush()
    s.until("done")
    s.stop()
    kept = [e for e in s.events if e["event"] == "kept"]
    assert kept and Path(kept[0]["path"]).parent == keep
