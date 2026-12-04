#!/usr/bin/env python3
"""fetch - what a web link is, and getting it: the shell's one downloader.

    fetch.py resolve URL
        {"ok": true, "url": STREAM, "title", "thumbnail", "live", "via"}
        A link the Media Player or Live TV can open: a media file or stream is
        handed back as it is ("via": "direct"); a page (YouTube, a broadcaster's
        live page...) is read by yt-dlp for the one stream inside it that has
        picture and sound together - what the player can play without merging
        ("via": "yt-dlp").

    fetch.py get URL DIR [--audio] [--name NAME]
        JSON lines while it works:
          {"event": "start", "name", "total"}          total 0 when unknown
          {"event": "progress", "done", "total", "speed", "eta"}
          {"event": "done", "path"}
          {"event": "error", "error"}                   in words, for a person
        A file is fetched by aria2c (on every image, in shani-tools-network):
        run again with the same --name after a stop and it carries on from
        its .aria2 control file (a Range request), or starts over when the
        server will not resume. A page goes through yt-dlp (--audio: the sound
        only). SIGTERM is a pause: what arrived stays.

Only http(s) links: a file:// or data: link is refused, and a link that looks
like an option never reaches yt-dlp (it is passed after "--").
$SHANI_YTDLP and $SHANI_ARIA2C name the programs to run.
"""

from __future__ import annotations

import email.message
import fcntl
import json
import os
import pty
import re
import shlex
import shutil
import signal
import socket
import struct
import subprocess
import sys
import termios
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

UA = "Mozilla/5.0 (X11; Linux x86_64) ShaniOS-Downloads/1"
MEDIA = re.compile(r"\.(m3u8?|mpd|mp4|m4v|mkv|webm|mov|avi|ts|mpe?g|mp3|m4a|aac|ogg|oga|opus|flac|wav)$", re.I)
_stop = False


def say(**kw) -> None:
    print(json.dumps(kw), flush=True)


def ytdlp() -> list[str] | None:
    cmd = os.environ.get("SHANI_YTDLP")
    if cmd:
        return shlex.split(cmd)
    path = shutil.which("yt-dlp")
    return [path] if path else None


def checked(url: str) -> str:
    u = urllib.parse.urlsplit(url.strip())
    if u.scheme not in ("http", "https") or not u.netloc:
        raise ValueError("only web links (http or https) can be fetched")
    return urllib.parse.urlunsplit(u)


def why(e: BaseException) -> str:
    """A failure in words a person can act on."""
    if isinstance(e, urllib.error.HTTPError):
        return {404: "the file is not there (the server said 404)",
                403: "the server would not give it (403: forbidden)",
                401: "the site wants you signed in (401)",
                410: "the file was removed (410)",
                429: "the site is asking to slow down (429): try again later"}.get(
                    e.code, f"the server answered {e.code} {e.reason}")
    if isinstance(e, urllib.error.URLError):
        r = e.reason
        if isinstance(r, socket.gaierror):
            return "could not find that site: check the address and the internet connection"
        if isinstance(r, (TimeoutError, socket.timeout)):
            return "the site did not answer in time"
        if isinstance(r, ConnectionRefusedError):
            return "the site refused the connection"
        return f"could not reach the site ({r})"
    if isinstance(e, (TimeoutError, socket.timeout)):
        return "the site stopped sending: try again to carry on"
    if isinstance(e, OSError) and e.errno == 28:
        return "the disk is full"
    return str(e) or e.__class__.__name__


def head(url: str) -> tuple[str, int, str]:
    """(content type, length, final url) - a GET read for its headers only:
    many servers answer HEAD wrongly or not at all."""
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Range": "bytes=0-0"})
    with urllib.request.urlopen(req, timeout=15) as r:
        ctype = (r.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        total = 0
        cr = r.headers.get("Content-Range") or ""
        if "/" in cr and cr.rsplit("/", 1)[1].isdigit():
            total = int(cr.rsplit("/", 1)[1])
        elif r.headers.get("Content-Length", "").isdigit() and r.status == 200:
            total = int(r.headers["Content-Length"])
        return ctype, total, r.geturl()


def is_page(url: str) -> bool:
    if MEDIA.search(urllib.parse.urlsplit(url).path):
        return False
    try:
        ctype, _, _ = head(url)
    except urllib.error.HTTPError as e:
        # a page that answers a ranged GET with an error is still worth
        # handing to yt-dlp; a missing file is not
        return e.code not in (404, 410)
    return ctype in ("text/html", "application/xhtml+xml", "")


# ---- resolve -------------------------------------------------------------------
def resolve(url: str) -> dict:
    url = checked(url)
    if not is_page(url):
        return {"ok": True, "url": url, "title": "", "thumbnail": "", "live": False, "via": "direct"}
    cmd = ytdlp()
    if not cmd:
        return {"ok": False, "error": "this link is a web page; reading videos from pages needs yt-dlp, which is not installed"}
    p = subprocess.run(cmd + ["-J", "--no-playlist", "--no-warnings",
                              "-f", "best[vcodec!=none][acodec!=none]/best", "--", url],
                       capture_output=True, text=True, timeout=90)
    if p.returncode != 0:
        msg = (p.stderr.strip().splitlines() or [""])[-1]
        msg = re.sub(r"^ERROR:\s*(\[[^\]]+\]\s*)?", "", msg)
        if "Unsupported URL" in msg:
            msg = "there is no video or sound on that page that can be played"
        return {"ok": False, "error": msg or "the page could not be read"}
    info = json.loads(p.stdout)
    stream = info.get("url") or ""
    if not stream:
        return {"ok": False, "error": "the page has no stream with picture and sound together"}
    return {"ok": True, "url": stream, "title": info.get("title") or "", "thumbnail": info.get("thumbnail") or "",
            "live": bool(info.get("is_live")), "via": "yt-dlp"}


# ---- get -----------------------------------------------------------------------
def name_from(url: str, disposition: str) -> str:
    if disposition:
        m = email.message.Message()
        m["content-disposition"] = disposition
        n = m.get_filename()
        if n:
            return n
    n = urllib.parse.unquote(os.path.basename(urllib.parse.urlsplit(url).path))
    return n or "download"


def safe(name: str) -> str:
    name = os.path.basename(name.replace("\\", "/")).strip().strip(".") or "download"
    return re.sub(r"[\x00-\x1f]", "", name)[:200]


def free_name(folder: str, name: str) -> str:
    """name, or "name (2).ext" when name is taken - never over a file."""
    stem, ext = os.path.splitext(name)
    n, candidate = 1, name
    while os.path.exists(os.path.join(folder, candidate)):
        n += 1
        candidate = f"{stem} ({n}){ext}"
    return candidate


def aria2() -> list[str] | None:
    cmd = os.environ.get("SHANI_ARIA2C")
    if cmd:
        return shlex.split(cmd)
    path = shutil.which("aria2c")
    return [path] if path else None


# aria2c's exit codes (its man page, EXIT STATUS), in words
ARIA2_WHY = {
    2: "the site did not answer in time",
    3: "the file is not there (the server said 404)",
    6: "the connection dropped: try again to carry on",
    9: "the disk is full",
    13: "a file of that name is already there",
    19: "could not find that site: check the address and the internet connection",
    22: "the server gave an answer that is not a file",
    24: "the site wants you signed in",
}
READOUT = re.compile(r"\[#\w+ (\d+)B/(\d+)B(?:\((\d+)%\))?(?: CN:\d+)?(?: DL:(\d+)B)?(?: ETA:([\dhms]+))?\]")


def seconds(eta: str) -> int:
    total = 0
    for n, unit in re.findall(r"(\d+)([hms])", eta or ""):
        total += int(n) * {"h": 3600, "m": 60, "s": 1}[unit]
    return total if eta else -1


def get_file(url: str, folder: str, name: str | None) -> int:
    """aria2c fetches it (shani-tools-network ships it on every image): several
    connections to one server, and a stopped download carries on from its
    NAME.aria2 control file. The name is settled here first - the server's
    (Content-Disposition), else the link's - and a name in use is never
    written over: "name (2).ext". A resume passes the same --name back."""
    cmd = aria2()
    if not cmd:
        say(event="error", error="downloading files needs aria2, which is not installed")
        return 1
    resuming = bool(name) and os.path.exists(os.path.join(folder, safe(name) + ".aria2"))
    total = 0
    if not resuming:
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA, "Range": "bytes=0-0"}), timeout=20) as r:
                if not name:
                    name = name_from(r.geturl(), r.headers.get("Content-Disposition", ""))
                if (r.headers.get("Content-Type") or "").startswith("text/html") and not MEDIA.search(url):
                    say(event="error", error="this link is a web page, not a file")
                    return 1
                cr = r.headers.get("Content-Range") or ""
                if "/" in cr and cr.rsplit("/", 1)[1].isdigit():
                    total = int(cr.rsplit("/", 1)[1])
        except urllib.error.HTTPError as e:
            say(event="error", error=why(e))
            return 1
        name = free_name(folder, safe(name or "download"))
    name = safe(name or "download")
    say(event="start", name=name, total=total)
    args = cmd + ["--dir=" + folder, "--out=" + name, "--continue=true", "--auto-file-renaming=false",
                  "--allow-overwrite=false", "--max-connection-per-server=4", "--split=4", "--min-split-size=1M",
                  "--file-allocation=none", "--human-readable=false", "--summary-interval=0",
                  "--show-console-readout=true", "--console-log-level=error", "--download-result=hide",
                  "--enable-color=false", "--user-agent=" + UA, url]
    # on a pseudo-terminal: into a pipe aria2 buffers its readout until it
    # exits, and the window would show no progress until the very end. A wide
    # one, or aria2 cuts the readout to the terminal's width.
    master, slave = pty.openpty()
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 50, 400, 0, 0))
    p = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=slave, stderr=slave, close_fds=True)
    os.close(slave)
    def pause(*_):
        # aria2's first SIGTERM is a graceful stop that finishes the segment in
        # hand - on a small file, all of it; a second one stops it now (both
        # keep the .aria2 control file it carries on from)
        global _stop
        _stop = True
        p.terminate()
        threading.Timer(0.3, lambda: p.poll() is None and p.terminate()).start()
    signal.signal(signal.SIGTERM, pause)
    buf, last, errors = b"", 0.0, []
    done = 0
    while True:
        try:
            chunk = os.read(master, 4096)
        except OSError:                              # EIO: aria2 closed its terminal
            break
        if not chunk:
            break
        buf += chunk
        *lines, buf = re.split(rb"[\r\n]", buf)
        for raw in lines:
            line = raw.decode(errors="replace").strip()
            m = READOUT.search(line)
            if m:
                done, total = int(m.group(1)), int(m.group(2)) or total
                now = time.monotonic()
                if now - last >= 0.5:
                    say(event="progress", done=done, total=total, speed=int(m.group(4) or 0), eta=seconds(m.group(5) or ""))
                    last = now
            elif line and ("errorCode=" in line or line.startswith("Exception") or "ERROR" in line):
                errors.append(line)
    os.close(master)
    code = p.wait()
    # a pause that came as it finished is no pause: exit 0 is a whole file
    if _stop and code != 0:
        say(event="paused", done=done, total=total)
        return 143
    if code != 0:
        say(event="error", error=ARIA2_WHY.get(code) or (errors[-1] if errors else f"the download stopped (aria2 {code})"))
        return 1
    path = os.path.join(folder, name)
    size = os.path.getsize(path) if os.path.exists(path) else 0
    say(event="progress", done=size, total=total or size, speed=0, eta=0)
    say(event="done", path=path)
    return 0


PROG = re.compile(r"^SHANIP (\S+) (\S+) (\S+) (\S+) (\S+)$")


def num(s: str) -> int:
    try:
        return int(float(s))
    except ValueError:
        return 0


def get_page(url: str, folder: str, audio: bool) -> int:
    cmd = ytdlp()
    if not cmd:
        say(event="error", error="this link is a web page; getting videos from pages needs yt-dlp, which is not installed")
        return 1
    args = cmd + ["--newline", "--no-playlist", "--no-warnings", "--continue", "-P", folder,
                  "-o", "%(title).150B.%(ext)s", "--print", "before_dl:SHANIN %(title)s",
                  "--print", "after_move:SHANID %(filepath)s",
                  "--progress-template",
                  "download:SHANIP %(progress.downloaded_bytes)s %(progress.total_bytes)s "
                  "%(progress.total_bytes_estimate)s %(progress.speed)s %(progress.eta)s"]
    args += ["-f", "bestaudio/best", "-x", "--audio-format", "mp3"] if audio else ["-f", "bv*+ba/b"]
    p = subprocess.Popen(args + ["--", url], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    def pause(*_):
        global _stop
        _stop = True
        p.terminate()
    signal.signal(signal.SIGTERM, pause)
    started, path = False, ""
    for line in p.stdout:
        line = line.rstrip("\n")
        if line.startswith("SHANIN "):
            say(event="start", name=line[7:], total=0)
            started = True
        elif line.startswith("SHANID "):
            path = line[7:]
        else:
            m = PROG.match(line)
            if m:
                done, total, est, speed, eta = m.groups()
                say(event="progress", done=num(done), total=num(total) or num(est), speed=num(speed),
                    eta=num(eta) if eta != "NA" else -1)
    err = p.stderr.read()
    code = p.wait()
    if code in (-15, 143) or (_stop and code != 0):
        say(event="paused")
        return 143
    if code != 0 or not path:
        msg = next((l for l in reversed(err.strip().splitlines()) if l.startswith("ERROR")), "")
        msg = re.sub(r"^ERROR:\s*(\[[^\]]+\]\s*)?", "", msg)
        if "Unsupported URL" in msg:
            msg = "this link is a web page, not a file, and there is no video or sound on it to get"
        say(event="error", error=msg or "the download did not finish")
        return 1
    if not started:
        say(event="start", name=os.path.basename(path), total=0)
    say(event="done", path=path)
    return 0


def get(url: str, folder: str, audio: bool, name: str | None) -> int:
    global _stop
    try:
        url = checked(url)
    except ValueError as e:
        say(event="error", error=str(e))
        return 2
    os.makedirs(folder, exist_ok=True)
    def stop(*_):
        global _stop
        _stop = True
    signal.signal(signal.SIGTERM, stop)
    try:
        if audio or is_page(url):
            return get_page(url, folder, audio)
        return get_file(url, folder, name)
    except (urllib.error.URLError, OSError, ValueError) as e:
        if _stop:
            say(event="paused")
            return 143
        say(event="error", error=why(e))
        return 1


def main(argv: list[str]) -> int:
    if len(argv) >= 3 and argv[1] == "resolve":
        try:
            out = resolve(argv[2])
        except (ValueError, urllib.error.URLError, OSError, subprocess.TimeoutExpired) as e:
            out = {"ok": False, "error": why(e) if not isinstance(e, subprocess.TimeoutExpired) else "the page took too long to read"}
        say(**out)
        return 0 if out.get("ok") else 1
    if len(argv) >= 4 and argv[1] == "get":
        rest = argv[4:]
        audio = "--audio" in rest
        name = rest[rest.index("--name") + 1] if "--name" in rest and rest.index("--name") + 1 < len(rest) else None
        return get(argv[2], argv[3], audio, name)
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
