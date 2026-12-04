#!/usr/bin/env python3
"""torrent_stream - a torrent played while it downloads, in the Media Player.

    torrent_stream.py serve SOURCE [--keep DIR] [--peer HOST:PORT ...]
        SOURCE: a magnet link, or a .torrent file's path.
        JSON lines:
          {"event": "meta", "name", "file", "size"}     the video chosen in it
          {"event": "ready", "url"}                     play this (http://127.0.0.1:PORT/...)
          {"event": "progress", "have", "size", "peers", "speed", "buffered"}
          {"event": "done", "path"}                     all of it is here
          {"event": "error", "error"}                   in words
        stdin "stop" (or the pipe closing): the torrent goes. Its download is
        thrown away unless --keep DIR (or "keep DIR" on stdin while it plays;
        "nokeep" undoes it), where the finished file is moved.

How (what makes a torrent playable, as peerflix and Popcorn Time do it): the
largest video or sound file in the torrent is the only one fetched; its pieces
come in order (sequential download), and the first and last ones before all
the rest - a player reads a file's end for its index (an MP4's moov) before it
plays a frame. A small web server on 127.0.0.1 hands the player the file: a
read waits for the pieces under it, and asks libtorrent for those first
(piece deadlines), so seeking jumps the queue. "ready" once the start (an
eighth of the file, 512 KB to 4 MB) and the last piece are in.

libtorrent's Python bindings come with libtorrent-rasterbar (qBittorrent's
library). --peer adds a peer by hand (the tests' local seeder; real torrents
find theirs through trackers and the DHT).
"""

from __future__ import annotations

import http.server
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import time
import urllib.parse
import warnings

# libtorrent 2.x deprecates names it still serves; its warnings are not ours to show
warnings.filterwarnings("ignore", category=DeprecationWarning)
try:
    import libtorrent as lt
except ImportError:                     # said in words by main()
    lt = None

PLAYABLE = re.compile(r"\.(mp4|m4v|mkv|webm|mov|avi|mpe?g|ts|wmv|flv|mp3|m4a|flac|ogg|opus|wav|aac)$", re.I)
READY_BYTES = 4 * 1024 * 1024


def ready_at(size: int) -> int:
    """how much must be here, in order from the start, before the player gets
    it: an eighth of the file, at least 512 KB and at most 4 MB - a short clip
    starts before it is all here, a film once a few seconds are"""
    return min(READY_BYTES, size, max(512 * 1024, size // 8))
_lock = threading.Lock()


def say(**kw) -> None:
    with _lock:
        print(json.dumps(kw), flush=True)


class Stream:
    def __init__(self, source: str, cache: str, peers: list[str]):
        self.ses = lt.session({"listen_interfaces": "0.0.0.0:0,[::]:0",
                               "enable_dht": not peers, "enable_lsd": not peers,
                               "alert_mask": lt.alert.category_t.error_notification})
        if source.startswith("magnet:"):
            params = lt.parse_magnet_uri(source)
        else:
            params = lt.add_torrent_params()
            params.ti = lt.torrent_info(source)
        params.save_path = cache
        self.h = self.ses.add_torrent(params)
        for p in peers:
            host, _, port = p.rpartition(":")
            self.h.connect_peer((host, int(port)))
        self.cache = cache
        self.index = -1
        self.offset = self.size = 0
        self.first = self.last = 0
        self.piece_len = 0
        self.path = ""

    def wait_meta(self, timeout: float) -> bool:
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if self.h.status().has_metadata:
                return True
            time.sleep(0.2)
        return False

    def choose(self) -> str | None:
        ti = self.h.torrent_file()
        fs = ti.files()
        files = [(fs.file_size(i), i) for i in range(fs.num_files()) if PLAYABLE.search(fs.file_path(i))]
        if not files:
            return None
        self.size, self.index = max(files)
        self.h.prioritize_files([4 if i == self.index else 0 for i in range(fs.num_files())])
        self.h.set_flags(lt.torrent_flags.sequential_download)
        self.piece_len = ti.piece_length()
        self.offset = fs.file_offset(self.index)
        self.first = self.offset // self.piece_len
        self.last = (self.offset + self.size - 1) // self.piece_len
        self.path = os.path.join(self.cache, fs.file_path(self.index))
        self.urgent()
        return fs.file_path(self.index)

    def urgent(self) -> None:
        """the start and the end before the rest: a player reads the index at
        the end (an MP4's moov) before it plays a frame. Asked again each
        second until they are here - the file priorities just set apply later
        and would leave the end for last."""
        want = list(range(self.first, min(self.first + 8, self.last + 1))) + [self.last]
        for n, piece in enumerate(want):
            if not self.h.have_piece(piece):
                self.h.set_piece_deadline(piece, 300 + n * 100)

    def piece_of(self, pos: int) -> int:
        return (self.offset + pos) // self.piece_len

    def have(self, a: int, b: int) -> bool:
        return all(self.h.have_piece(p) for p in range(self.piece_of(a), self.piece_of(b) + 1))

    def wait(self, a: int, b: int, timeout: float = 60) -> bool:
        for n, p in enumerate(range(self.piece_of(a), self.piece_of(b) + 1)):
            if not self.h.have_piece(p):
                self.h.set_piece_deadline(p, 200 + n * 50)
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if self.have(a, b):
                return True
            time.sleep(0.1)
        return False

    def buffered(self) -> int:
        """bytes in order from the start of the file that are here"""
        n = 0
        for p in range(self.first, self.last + 1):
            if not self.h.have_piece(p):
                break
            n += 1
        return min(self.size, max(0, n * self.piece_len - (self.offset - self.first * self.piece_len)))


def handler_for(stream: Stream, name: str):
    class H(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def do_HEAD(self):
            self.serve(body=False)

        def do_GET(self):
            self.serve(body=True)

        def serve(self, body: bool):
            size = stream.size
            start, end, status = 0, size - 1, 200
            rng = self.headers.get("Range", "")
            m = re.match(r"bytes=(\d*)-(\d*)$", rng)
            if m and (m.group(1) or m.group(2)):
                if m.group(1):
                    start = int(m.group(1))
                    end = int(m.group(2)) if m.group(2) else size - 1
                else:
                    start = size - int(m.group(2))
                end = min(end, size - 1)
                if start > end or start >= size:
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{size}")
                    self.end_headers()
                    return
                status = 206
            self.send_response(status)
            ctype = {"mkv": "video/x-matroska", "webm": "video/webm", "mp3": "audio/mpeg", "mp4": "video/mp4"}.get(
                name.rsplit(".", 1)[-1].lower(), "application/octet-stream")
            self.send_header("Content-Type", ctype)
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(end - start + 1))
            if status == 206:
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.end_headers()
            if not body:
                return
            pos = start
            try:
                while pos <= end:
                    chunk_end = min(end, pos + stream.piece_len - 1)
                    if not stream.wait(pos, chunk_end):
                        return                      # no peer has it: the player sees the stream stall
                    with open(stream.path, "rb") as f:
                        f.seek(pos)
                        data = f.read(chunk_end - pos + 1)
                    if not data:
                        return
                    self.wfile.write(data)
                    pos += len(data)
            except (BrokenPipeError, ConnectionResetError):
                pass                                # the player seeked: a new request comes
    return H


def serve(source: str, keep: str | None, peers: list[str]) -> int:
    if lt is None:
        say(event="error", error="streaming a torrent needs libtorrent (libtorrent-rasterbar), which is not installed")
        return 1
    if not source.startswith("magnet:") and not os.path.isfile(source):
        say(event="error", error="that is not a magnet link or a .torrent file")
        return 2
    cache = tempfile.mkdtemp(prefix="shani-torrent-",
                             dir=os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"))
    try:
        stream = Stream(source, cache, peers)
    except RuntimeError as e:
        say(event="error", error=f"the torrent could not be read ({e})")
        shutil.rmtree(cache, ignore_errors=True)
        return 1
    stopping = threading.Event()
    keep_to = [keep]                     # changed while it plays: "keep DIR" / "nokeep"

    def reader():
        for line in sys.stdin:
            cmd = line.strip()
            if cmd == "stop":
                break
            if cmd.startswith("keep "):
                keep_to[0] = cmd[5:]
            elif cmd == "nokeep":
                keep_to[0] = None
        stopping.set()
    threading.Thread(target=reader, daemon=True).start()

    try:
        if not stream.wait_meta(90):
            say(event="error", error="no one is sharing this torrent right now (nothing found in 90 s)")
            return 1
        name = stream.choose()
        if not name:
            say(event="error", error="there is no video or sound in this torrent to play")
            return 1
        say(event="meta", name=stream.h.torrent_file().name(), file=name, size=stream.size)
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler_for(stream, name))
        srv.daemon_threads = True
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{srv.server_address[1]}/{urllib.parse.quote(os.path.basename(name))}"
        ready = done = False
        while not stopping.is_set():
            if not ready:
                stream.urgent()
            st = stream.h.status()
            have = stream.buffered()
            if not ready and have >= ready_at(stream.size) and stream.h.have_piece(stream.last):
                say(event="ready", url=url)
                ready = True
            complete = all(stream.h.have_piece(p) for p in range(stream.first, stream.last + 1))
            say(event="progress", have=have, size=stream.size, peers=st.num_peers, speed=int(st.download_rate),
                buffered=int(100 * have / stream.size) if stream.size else 0)
            if complete and not done:
                done = True
                if not ready:
                    say(event="ready", url=url)
                    ready = True
                say(event="done", path=stream.path)
            stopping.wait(1.0)
        srv.shutdown()
        keep = keep_to[0]
        if keep and done:
            os.makedirs(keep, exist_ok=True)
            dest = os.path.join(keep, os.path.basename(stream.path))
            base, ext = os.path.splitext(dest)
            n = 1
            while os.path.exists(dest):
                n += 1
                dest = f"{base} ({n}){ext}"
            shutil.move(stream.path, dest)
            say(event="kept", path=dest)
        return 0
    finally:
        try:
            stream.ses.remove_torrent(stream.h)
        except Exception:
            pass
        shutil.rmtree(cache, ignore_errors=True)


def main(argv: list[str]) -> int:
    if len(argv) >= 3 and argv[1] == "serve":
        rest = argv[3:]
        keep = rest[rest.index("--keep") + 1] if "--keep" in rest else None
        peers = [rest[i + 1] for i, a in enumerate(rest) if a == "--peer" and i + 1 < len(rest)]
        peers += [p for p in os.environ.get("SHANI_TORRENT_PEERS", "").split(",") if p]
        return serve(argv[2], keep, peers)
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
