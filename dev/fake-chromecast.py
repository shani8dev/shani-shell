#!/usr/bin/env python3
"""A stand-in Chromecast for bridge/tvcast.py's tests and the tv-cast shell part.

It answers an mDNS query for _googlecast._tcp.local on a UDP port (point
SHANI_TVCAST_MDNS at it) with PTR, SRV, TXT (id, fn, md) and A records, and
speaks CASTV2 on a TLS port with its own self-signed certificate - as a real one
does. It refuses what a real one refuses or ignores:
  - nothing is answered on a channel the sender has not CONNECTed;
  - LAUNCH of an app other than the Default Media Receiver: LAUNCH_ERROR;
  - LOAD of an address it cannot fetch, or not a video, song or picture
    (by Content-Type): LOAD_FAILED;
  - a media command with the wrong mediaSessionId, or a volume outside 0..1:
    INVALID_REQUEST.
Like a TV it fetches what it is given (the first 64 bytes, by Range). Every
command is a JSON line in --log.

    fake-chromecast.py [--mdns-port N] [--port N] [--name NAME] [--log FILE] [--duration S]
prints {"mdns": N, "port": N} once listening.
"""
from __future__ import annotations

import argparse
import json
import socket
import ssl
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

APP = "CC1AD845"


def varint(n):
    out = b""
    while True:
        b = n & 0x7F
        n >>= 7
        out += bytes([b | (0x80 if n else 0)])
        if not n:
            return out


def frame(src, dst, ns, payload):
    f = lambda num, t: varint(num << 3 | 2) + varint(len(t.encode())) + t.encode()
    body = varint(8) + b"\x00" + f(2, src) + f(3, dst) + f(4, ns) + varint(40) + b"\x00" + f(6, json.dumps(payload))
    return struct.pack(">I", len(body)) + body


def parse(body):
    out, i = {}, 0

    def rv():
        nonlocal i
        n = s = 0
        while True:
            b = body[i]
            i += 1
            n |= (b & 0x7F) << s
            s += 7
            if not b & 0x80:
                return n
    while i < len(body):
        k = rv()
        if k & 7 == 0:
            rv()
        else:
            ln = rv()
            out[k >> 3] = body[i:i + ln].decode()
            i += ln
    return out.get(2, ""), out.get(3, ""), out.get(4, ""), json.loads(out.get(6, "{}"))


def name_bytes(n):
    return b"".join(bytes([len(p)]) + p.encode() for p in n.split(".")) + b"\x00"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mdns-port", type=int, default=0)
    ap.add_argument("--port", type=int, default=0)
    ap.add_argument("--name", default="Bedroom TV")
    ap.add_argument("--log", default="")
    ap.add_argument("--duration", type=float, default=120.0)
    a = ap.parse_args()
    lock = threading.RLock()

    def log(**kw):
        if a.log:
            with lock, open(a.log, "a") as f:
                f.write(json.dumps(kw) + "\n")

    d = tempfile.mkdtemp(prefix="fake-cast-")
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2", "-subj", "/CN=fake-cast",
                    "-keyout", f"{d}/k.pem", "-out", f"{d}/c.pem"], check=True, capture_output=True)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(f"{d}/c.pem", f"{d}/k.pem")
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", a.port))
    srv.listen(4)
    port = srv.getsockname()[1]

    state = {"player": "IDLE", "pos": 0.0, "since": 0.0, "session": 0, "level": 0.4, "url": ""}

    def pos():
        p = state["pos"] + (time.monotonic() - state["since"] if state["player"] == "PLAYING" else 0)
        return min(p, a.duration)

    def media_status(rid):
        return {"type": "MEDIA_STATUS", "requestId": rid, "status": [] if not state["session"] else [{
            "mediaSessionId": state["session"], "playerState": state["player"], "currentTime": pos(),
            "media": {"contentId": state["url"], "duration": a.duration}}]}

    def recv_status(rid, apps):
        return {"type": "RECEIVER_STATUS", "requestId": rid, "status": {
            "volume": {"level": state["level"], "muted": False},
            "applications": [{"appId": APP, "transportId": "web-5", "sessionId": "s-1", "displayName": "Default Media Receiver"}] if apps else []}}

    def client(conn):
        connected, launched, buf = set(), False, b""
        try:
            while True:
                while len(buf) < 4 or len(buf) < 4 + struct.unpack(">I", buf[:4])[0]:
                    c = conn.recv(65536)
                    if not c:
                        return
                    buf += c
                n = struct.unpack(">I", buf[:4])[0]
                src, dst, ns, p = parse(buf[4:4 + n])
                buf = buf[4 + n:]
                t, rid = p.get("type"), p.get("requestId", 0)
                reply = lambda body: conn.sendall(frame(dst, src, ns, body))
                if ns.endswith("tp.connection"):
                    if t == "CONNECT":
                        connected.add(dst)
                    elif t == "CLOSE":
                        connected.discard(dst)
                    continue
                if ns.endswith("tp.heartbeat"):
                    if t == "PING":
                        reply({"type": "PONG"})
                    continue
                if dst not in connected:
                    log(cmd=t, ignored="not connected")
                    continue
                with lock:
                    if ns.endswith(".receiver"):
                        if t == "GET_STATUS":
                            reply(recv_status(rid, launched))
                        elif t == "LAUNCH":
                            if p.get("appId") != APP:
                                reply({"type": "LAUNCH_ERROR", "requestId": rid, "reason": "NOT_FOUND"})
                                continue
                            launched = True
                            log(cmd="LAUNCH", appId=p["appId"])
                            reply(recv_status(rid, True))
                        elif t == "SET_VOLUME":
                            lvl = p.get("volume", {}).get("level")
                            if not isinstance(lvl, (int, float)) or not 0 <= lvl <= 1:
                                reply({"type": "INVALID_REQUEST", "requestId": rid, "reason": "INVALID_PARAMS"})
                                continue
                            state["level"] = lvl
                            log(cmd="SET_VOLUME", level=lvl)
                            reply(recv_status(rid, launched))
                        continue
                    if not ns.endswith(".media") or dst != "web-5" or not launched:
                        continue
                    if t == "LOAD":
                        m = p.get("media", {})
                        try:
                            req = urllib.request.Request(m.get("contentId", ""), headers={"Range": "bytes=0-63"})
                            with urllib.request.urlopen(req, timeout=4) as r:
                                head, ctype, status = r.read(), r.headers.get("Content-Type", ""), r.status
                        except Exception:
                            reply({"type": "LOAD_FAILED", "requestId": rid})
                            log(cmd="LOAD", failed="fetch")
                            continue
                        if ctype.split("/")[0] not in ("video", "audio", "image"):
                            reply({"type": "LOAD_FAILED", "requestId": rid})
                            log(cmd="LOAD", failed="type", ctype=ctype)
                            continue
                        state.update(player="PLAYING", pos=0.0, since=time.monotonic(), session=state["session"] + 1, url=m["contentId"])
                        log(cmd="LOAD", url=m["contentId"], contentType=m.get("contentType"), ctype=ctype, status=status,
                            head=head.hex(), title=m.get("metadata", {}).get("title", ""))
                        reply(media_status(rid))
                        continue
                    if t == "GET_STATUS":
                        reply(media_status(rid))
                        continue
                    if p.get("mediaSessionId") != state["session"] or not state["session"]:
                        reply({"type": "INVALID_REQUEST", "requestId": rid, "reason": "INVALID_MEDIA_SESSION_ID"})
                        log(cmd=t, failed="session")
                        continue
                    if t == "PAUSE":
                        state.update(pos=pos(), player="PAUSED")
                    elif t == "PLAY":
                        state.update(since=time.monotonic(), player="PLAYING")
                    elif t == "SEEK":
                        state.update(pos=float(p.get("currentTime", 0)), since=time.monotonic())
                    elif t == "STOP":
                        state.update(player="IDLE", session=0)
                    log(cmd=t, **{k: v for k, v in p.items() if k not in ("type", "requestId", "mediaSessionId")})
                    reply(media_status(rid))
        except (OSError, ssl.SSLError, ValueError):
            pass
        finally:
            conn.close()

    def accept():
        while True:
            raw, _ = srv.accept()
            try:
                conn = ctx.wrap_socket(raw, server_side=True)
            except (OSError, ssl.SSLError):
                continue
            threading.Thread(target=client, args=(conn,), daemon=True).start()

    threading.Thread(target=accept, daemon=True).start()
    udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    udp.bind(("127.0.0.1", a.mdns_port))
    print(json.dumps({"mdns": udp.getsockname()[1], "port": port}), flush=True)
    svc = "_googlecast._tcp.local"
    inst = f"Chromecast-f4e1.{svc}"
    host = "f4e1.local"
    while True:
        data, addr = udp.recvfrom(4096)
        if name_bytes(svc) not in data:
            continue
        rr = lambda name, typ, rdata: name_bytes(name) + struct.pack(">HHIH", typ, 0x8001, 120, len(rdata)) + rdata
        txt = b"".join(bytes([len(x)]) + x for x in (b"id=f4e1cafe", f"fn={a.name}".encode(), b"md=Chromecast"))
        answers = [rr(svc, 12, name_bytes(inst)), rr(inst, 33, struct.pack(">HHH", 0, 0, port) + name_bytes(host)),
                   rr(inst, 16, txt), rr(host, 1, socket.inet_aton("127.0.0.1"))]
        udp.sendto(struct.pack(">HHHHHH", 0, 0x8400, 0, len(answers), 0, 0) + b"".join(answers), addr)


if __name__ == "__main__":
    sys.exit(main())
