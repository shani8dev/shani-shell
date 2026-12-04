#!/usr/bin/env python3
"""A stand-in yt-dlp for bridge/fetch.py's tests and the downloads shell part.

It answers the two ways fetch.py calls the real one, from the real CLI's own
contract: `-J ... -- URL` prints the page's info JSON (with the chosen
format's "url"), and a download (`-P DIR -o TEMPLATE --print ... -- URL`)
writes a file into DIR, printing the before_dl/after_move lines and
--progress-template lines as yt-dlp does with --newline. What it refuses is
what the real one refuses: a page with nothing on it ("Unsupported URL", exit 1).

The page's media: $FAKE_YTDLP_MEDIA (a URL - a local server's file), titled
$FAKE_YTDLP_TITLE (default "Test clip"); the "live" flag from a URL with /live.
Every call is a JSON line in $FAKE_YTDLP_LOG.
"""
import json
import os
import sys
import time
import urllib.request

argv = sys.argv[1:]
url = argv[argv.index("--") + 1] if "--" in argv else (argv[-1] if argv else "")
log = os.environ.get("FAKE_YTDLP_LOG")
if log:
    with open(log, "a") as f:
        f.write(json.dumps({"argv": argv}) + "\n")
if "unsupported" in url or "/watch" not in url and "/live" not in url:
    print(f"ERROR: Unsupported URL: {url}", file=sys.stderr)
    sys.exit(1)
media = os.environ.get("FAKE_YTDLP_MEDIA", "")
title = os.environ.get("FAKE_YTDLP_TITLE", "Test clip")
if "-J" in argv:
    print(json.dumps({"title": title, "url": media, "thumbnail": "https://example.invalid/t.jpg",
                      "is_live": "/live" in url, "ext": "mp4"}))
    sys.exit(0)
folder = argv[argv.index("-P") + 1]
audio = "-x" in argv
ext = "mp3" if audio else "mp4"
data = urllib.request.urlopen(media, timeout=10).read() if media else b"x" * 50000
prints = [argv[i + 1] for i, a in enumerate(argv) if a == "--print"]
for p in prints:
    if p.startswith("before_dl:"):
        print(p[len("before_dl:"):].replace("%(title)s", title), flush=True)
total = len(data)
for i in range(1, 5):
    print(f"SHANIP {total * i // 4} {total} NA {total // 2} {4 - i}", flush=True)
    time.sleep(0.15)
path = os.path.join(folder, f"{title}.{ext}")
with open(path, "wb") as f:
    f.write(data)
for p in prints:
    if p.startswith("after_move:"):
        print(p[len("after_move:"):].replace("%(filepath)s", path), flush=True)
