#!/usr/bin/env python3
"""A small web server for the downloads shell part: the files in a folder,
with Range requests (what lets aria2 carry on after a pause), a slow path
(/slow/NAME, ~200 KB/s, so a pause lands mid-download), video "pages"
(/watch?..., /live/..., text/html - the yt-dlp stand-in reads them) and a 404
for anything else. Every request is a JSON line in --log.

    fake-web.py DIR [--port N] [--log FILE]      prints {"port": N}
"""
import argparse
import http.server
import json
import os
import time

ap = argparse.ArgumentParser()
ap.add_argument("dir")
ap.add_argument("--port", type=int, default=0)
ap.add_argument("--log", default="")
a = ap.parse_args()


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if a.log:
            with open(a.log, "a") as f:
                f.write(json.dumps({"path": self.path, "range": self.headers.get("Range")}) + "\n")
        if self.path.startswith(("/watch", "/live")):
            body = b"<html><body>a video page</body></html>"
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        slow = self.path.startswith("/slow/")
        name = self.path[len("/slow/"):] if slow else self.path.lstrip("/")
        path = os.path.join(a.dir, os.path.basename(name))
        if not name or not os.path.isfile(path):
            self.send_error(404)
            return
        data = open(path, "rb").read()
        start, end, status = 0, len(data) - 1, 200
        rng = self.headers.get("Range", "")
        if rng.startswith("bytes="):
            s, _, e = rng[6:].partition("-")
            start = int(s or 0)
            end = int(e) if e else len(data) - 1
            status = 206
        part = data[start:end + 1]
        self.send_response(status)
        ctype = "video/mp4" if name.endswith(".mp4") else "application/octet-stream"
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(len(part)))
        if status == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{len(data)}")
        self.end_headers()
        try:
            step = 16384
            for i in range(0, len(part), step):
                self.wfile.write(part[i:i + step])
                if slow:
                    time.sleep(0.08)
        except (BrokenPipeError, ConnectionResetError):
            pass


srv = http.server.ThreadingHTTPServer(("127.0.0.1", a.port), H)
print(json.dumps({"port": srv.server_address[1]}), flush=True)
srv.serve_forever()
