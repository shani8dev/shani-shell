#!/usr/bin/env python3
"""tvcast - play a video, a song or a picture on a TV on this network.

Two kinds of TV take "play this" from a phone or a computer: UPnP/DLNA media
renderers (most smart TVs, sound bars, set-top boxes), found by SSDP and driven
through their AVTransport and RenderingControl services, and Chromecasts (and TVs
with one built in), found by mDNS and driven over CASTV2 - TLS with small
protobuf frames - through Google's Default Media Receiver. Either way the TV
fetches the file from here: this serves the one file being played over HTTP,
with byte ranges (a TV seeks by asking for them). Standard library only; Gio for
the MPRIS player when there is a session bus.

    tvcast.py discover [--wait S]     one JSON line: {"renderers": [...]}
    tvcast.py serve                   runs while the shell wants it; JSON lines:
      in   {"op": "discover"}
           {"op": "play", "id": UDN, "path": "/home/me/clip.mp4"}
           {"op": "pause"} {"op": "resume"} {"op": "stop"}
           {"op": "seek", "position": SECONDS} {"op": "volume", "value": 0..100}
      out  {"type": "ready", "port": N}
           {"type": "renderers", "renderers": [{"id", "name", "model", "kind"}]}
           {"type": "state", "renderer", "name", "title", "path", "status",
            "position", "duration", "volume"}         (status: playing, paused,
            stopped, loading, idle)
           {"type": "error", "op", "error"}

While something plays on a TV it is also an MPRIS player on the session bus
(org.mpris.MediaPlayer2.shani_tv), so the media card, the media keys, the lock
screen and the bar control it like any other player.

Env:
  SHANI_TVCAST_PORT   53319: UDP for the TVs' answers and TCP for the file, one
                      number the shell opens in the firewall while this runs
                      (0: any free port, for tests)
  SHANI_TVCAST_SSDP   host:port to ask instead of the SSDP multicast group (the
                      harness's stand-in TV listens on loopback)
  SHANI_TVCAST_MDNS   host:port to ask instead of the mDNS group (the stand-in
                      Chromecast)
  SHANI_TVCAST_MPRIS  0: no MPRIS player (tests without a session bus)
"""
from __future__ import annotations

import html
import json
import mimetypes
import os
import queue
import re
import secrets
import socket
import ssl
import struct
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = int(os.environ.get("SHANI_TVCAST_PORT", "53319"))
SSDP_GROUP = ("239.255.255.250", 1900)
RENDERER = "urn:schemas-upnp-org:device:MediaRenderer:1"
AVT = "urn:schemas-upnp-org:service:AVTransport:1"
RC = "urn:schemas-upnp-org:service:RenderingControl:1"
MPRIS_NAME = "org.mpris.MediaPlayer2.shani_tv"
TRACK = "/dev/shani/tv/track"


class CastError(Exception):
    pass


# ---- output ------------------------------------------------------------------
_out = threading.Lock()


def emit(obj: dict) -> None:
    with _out:
        sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
        sys.stdout.flush()


def local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def child_text(el, name: str) -> str:
    for c in el:
        if local(c.tag) == name:
            return (c.text or "").strip()
    return ""


# ---- finding TVs ---------------------------------------------------------------
def ssdp_target():
    o = os.environ.get("SHANI_TVCAST_SSDP", "").strip()
    if o:
        host, _, port = o.rpartition(":")
        return (host or "127.0.0.1", int(port))
    return SSDP_GROUP


def ssdp_search(wait: float) -> list:
    """LOCATION of every renderer that answers an M-SEARCH within `wait` seconds."""
    target = ssdp_target()
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
    try:
        s.bind(("", PORT))
    except OSError:
        s.bind(("", 0))            # the fixed port taken: answers may meet the firewall
    msg = ("M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\nMAN: \"ssdp:discover\"\r\n"
           f"MX: {max(1, int(wait))}\r\nST: {RENDERER}\r\nUSER-AGENT: Linux UPnP/1.0 Shani/1\r\n\r\n").encode()
    found = []
    try:
        for _ in range(2):         # UDP: say it twice
            s.sendto(msg, target)
        end = time.monotonic() + wait
        while True:
            left = end - time.monotonic()
            if left <= 0:
                break
            s.settimeout(left)
            try:
                data, _addr = s.recvfrom(8192)
            except socket.timeout:
                break
            head = data.decode("utf-8", "replace").split("\r\n")
            if not head or " 200 " not in head[0] + " ":
                continue
            hdr = {}
            for line in head[1:]:
                k, sep, v = line.partition(":")
                if sep:
                    hdr[k.strip().lower()] = v.strip()
            loc = hdr.get("location", "")
            if loc.startswith("http") and loc not in found:
                found.append(loc)
    finally:
        s.close()
    return found


def describe(location: str) -> dict | None:
    """A renderer's name and its control URLs, from its device description."""
    try:
        with urllib.request.urlopen(location, timeout=3) as r:
            root = ET.fromstring(r.read())
    except (OSError, ET.ParseError, ValueError):
        return None
    base = location
    for el in root:
        if local(el.tag) == "URLBase" and (el.text or "").strip():
            base = el.text.strip()
    for dev in root.iter():
        if local(dev.tag) != "device":
            continue
        if not child_text(dev, "deviceType").startswith("urn:schemas-upnp-org:device:MediaRenderer"):
            continue
        svc = {}
        for s in dev.iter():
            if local(s.tag) == "service":
                svc[child_text(s, "serviceType").rsplit(":", 1)[0]] = urllib.parse.urljoin(base, child_text(s, "controlURL"))
        avt = svc.get(AVT.rsplit(":", 1)[0], "")
        if not avt:
            return None
        return {"id": child_text(dev, "UDN") or location,
                "name": child_text(dev, "friendlyName") or urllib.parse.urlparse(location).hostname,
                "model": " ".join(x for x in (child_text(dev, "manufacturer"), child_text(dev, "modelName")) if x),
                "kind": "dlna", "avt": avt, "rc": svc.get(RC.rsplit(":", 1)[0], ""),
                "host": urllib.parse.urlparse(location).hostname}
    return None


def discover(wait: float = 3.0) -> list:
    """DLNA renderers (SSDP) and Chromecasts (mDNS), searched at the same time."""
    casts: list = []
    t = threading.Thread(target=lambda: casts.extend(mdns_cast(wait)), daemon=True)
    t.start()
    out, seen = [], set()
    for loc in ssdp_search(wait):
        d = describe(loc)
        if d and d["id"] not in seen:
            seen.add(d["id"])
            out.append(d)
    t.join(wait + 1)
    for c in casts:
        if c["id"] not in seen:
            seen.add(c["id"])
            out.append(c)
    return sorted(out, key=lambda d: d["name"].lower())


def public(d: dict) -> dict:
    return {k: d[k] for k in ("id", "name", "model", "kind")}


# ---- talking to a TV -----------------------------------------------------------
FAULTS = {"701": "the TV cannot do that right now", "702": "the TV has nothing to play",
          "714": "the TV cannot play this kind of file", "716": "the TV could not reach the file",
          "718": "the TV refused the request", "402": "the TV refused the request"}


def soap(url: str, service: str, action: str, args: list) -> dict:
    body = ('<?xml version="1.0" encoding="utf-8"?>'
            '<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" '
            's:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/"><s:Body>'
            f'<u:{action} xmlns:u="{service}">'
            + "".join(f"<{k}>{html.escape(str(v), quote=False)}</{k}>" for k, v in args)
            + f"</u:{action}></s:Body></s:Envelope>")
    req = urllib.request.Request(url, body.encode(), {
        "Content-Type": 'text/xml; charset="utf-8"', "SOAPACTION": f'"{service}#{action}"'})
    try:
        with urllib.request.urlopen(req, timeout=6) as r:
            root = ET.fromstring(r.read())
    except urllib.error.HTTPError as e:
        code, desc = "", ""
        try:
            fault = ET.fromstring(e.read())
            for el in fault.iter():
                if local(el.tag) == "errorCode":
                    code = (el.text or "").strip()
                elif local(el.tag) == "errorDescription":
                    desc = (el.text or "").strip()
        except ET.ParseError:
            pass
        raise CastError(FAULTS.get(code) or desc or f"the TV answered {e.code}") from None
    except (OSError, ET.ParseError) as e:
        raise CastError("the TV is not answering") from e
    for el in root.iter():
        if local(el.tag) == action + "Response":
            return {local(c.tag): (c.text or "") for c in el}
    return {}


def hms(seconds: float) -> str:
    s = max(0, int(seconds))
    return f"{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}"


def secs(text: str) -> float:
    m = re.match(r"^(\d+):(\d{1,2}):(\d{1,2})(?:\.\d+)?$", (text or "").strip())
    return int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3]) if m else 0.0


def kind_of(path: str) -> tuple[str, str]:
    mime = mimetypes.guess_type(path)[0] or ""
    if mime == "video/x-matroska":
        mime = "video/x-mkv"       # what DLNA TVs name it
    top = mime.split("/")[0]
    if top not in ("video", "audio", "image"):
        raise CastError("only videos, songs and pictures play on a TV")
    return mime, top


def didl(title: str, url: str, mime: str, top: str) -> str:
    cls = {"video": "object.item.videoItem", "audio": "object.item.audioItem.musicTrack",
           "image": "object.item.imageItem.photo"}[top]
    op = "00" if top == "image" else "01"
    info = f"http-get:*:{mime}:DLNA.ORG_OP={op};DLNA.ORG_CI=0;DLNA.ORG_FLAGS=01700000000000000000000000000000"
    e = lambda s: html.escape(s, quote=True)
    return ('<DIDL-Lite xmlns="urn:schemas-upnp-org:metadata-1-0/DIDL-Lite/" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:upnp="urn:schemas-upnp-org:metadata-1-0/upnp/">'
            f'<item id="1" parentID="0" restricted="1"><dc:title>{e(title)}</dc:title>'
            f'<upnp:class>{cls}</upnp:class><res protocolInfo="{e(info)}">{e(url)}</res></item></DIDL-Lite>')


# ---- the one file, served ------------------------------------------------------
class FileServer:
    """Serves exactly the file being played, at /<secret>/<name>, with ranges."""

    def __init__(self, port: int):
        self.path = ""
        self.mime = ""
        self.secret = ""
        owner = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *_a):
                pass

            def do_HEAD(self):
                self.send(False)

            def do_GET(self):
                self.send(True)

            def send(self, body: bool):
                want = owner.url_path()
                if not owner.path or urllib.parse.unquote(self.path.split("?")[0]) != urllib.parse.unquote(want):
                    self.send_error(404)
                    return
                try:
                    size = os.path.getsize(owner.path)
                except OSError:
                    self.send_error(404)
                    return
                start, end, status = 0, size - 1, 200
                m = re.match(r"bytes=(\d*)-(\d*)$", self.headers.get("Range", "").strip())
                if m and (m[1] or m[2]):
                    if m[1]:
                        start = int(m[1])
                        end = min(int(m[2]), size - 1) if m[2] else size - 1
                    else:
                        start = max(0, size - int(m[2]))
                    if start > end or start >= size:
                        self.send_response(416)
                        self.send_header("Content-Range", f"bytes */{size}")
                        self.send_header("Content-Length", "0")
                        self.end_headers()
                        return
                    status = 206
                self.send_response(status)
                self.send_header("Content-Type", owner.mime)
                self.send_header("Content-Length", str(end - start + 1))
                self.send_header("Accept-Ranges", "bytes")
                if status == 206:
                    self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
                img = owner.mime.startswith("image/")
                self.send_header("transferMode.dlna.org", "Interactive" if img else "Streaming")
                self.send_header("contentFeatures.dlna.org",
                                 f"DLNA.ORG_OP={'00' if img else '01'};DLNA.ORG_CI=0;DLNA.ORG_FLAGS=01700000000000000000000000000000")
                self.end_headers()
                if not body:
                    return
                try:
                    with open(owner.path, "rb") as f:
                        f.seek(start)
                        left = end - start + 1
                        while left > 0:
                            chunk = f.read(min(65536, left))
                            if not chunk:
                                break
                            self.wfile.write(chunk)
                            left -= len(chunk)
                except (BrokenPipeError, ConnectionResetError):
                    pass           # a TV hangs up as soon as it has what it needs

        self.httpd = ThreadingHTTPServer(("", port), Handler)
        self.httpd.daemon_threads = True
        self.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def url_path(self) -> str:
        return f"/{self.secret}/{urllib.parse.quote(os.path.basename(self.path))}"

    def offer(self, path: str, mime: str, host_for: str) -> str:
        self.path, self.mime, self.secret = path, mime, secrets.token_urlsafe(12)
        return f"http://{source_ip(host_for)}:{self.port}{self.url_path()}"


def source_ip(host: str) -> str:
    """The address of this computer that the TV reaches it by."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect((host, 9))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


# ---- the two kinds of TV: one interface ------------------------------------------
class Dlna:
    """A UPnP/DLNA renderer: SOAP to its AVTransport and RenderingControl."""

    def __init__(self, tv: dict):
        self.tv = tv

    def avt(self, action: str, args: list | None = None) -> dict:
        return soap(self.tv["avt"], AVT, action, [("InstanceID", 0)] + (args or []))

    def load(self, url: str, mime: str, top: str, title: str) -> None:
        try:
            self.avt("Stop")          # a TV still showing something else refuses a new file
        except CastError:
            pass
        self.avt("SetAVTransportURI", [("CurrentURI", url), ("CurrentURIMetaData", didl(title, url, mime, top))])
        self.avt("Play", [("Speed", 1)])

    def pause(self):
        self.avt("Pause")

    def resume(self):
        self.avt("Play", [("Speed", 1)])

    def stop(self):
        self.avt("Stop")

    def seek(self, seconds: float):
        self.avt("Seek", [("Unit", "REL_TIME"), ("Target", hms(seconds))])

    def volume(self, v: int):
        if not self.tv.get("rc"):
            raise CastError("this TV's volume is set on the TV")
        soap(self.tv["rc"], RC, "SetVolume", [("InstanceID", 0), ("Channel", "Master"), ("DesiredVolume", v)])

    def status(self, volume: int) -> tuple:
        t = self.avt("GetTransportInfo").get("CurrentTransportState", "")
        p = self.avt("GetPositionInfo")
        if self.tv.get("rc"):
            try:
                volume = int(soap(self.tv["rc"], RC, "GetVolume",
                                  [("InstanceID", 0), ("Channel", "Master")]).get("CurrentVolume", volume))
            except (CastError, ValueError):
                pass
        st = {"PLAYING": "playing", "PAUSED_PLAYBACK": "paused", "TRANSITIONING": "loading",
              "STOPPED": "stopped", "NO_MEDIA_PRESENT": "stopped"}.get(t, "")
        return st, secs(p.get("RelTime", "")), secs(p.get("TrackDuration", "")), volume

    def close(self):
        pass


# ---- Chromecast: mDNS to find it, CASTV2 (TLS + small protobuf frames) to drive it
CAST_MEDIA_APP = "CC1AD845"               # the Default Media Receiver: plays a URL
NS_CONN = "urn:x-cast:com.google.cast.tp.connection"
NS_BEAT = "urn:x-cast:com.google.cast.tp.heartbeat"
NS_RECV = "urn:x-cast:com.google.cast.receiver"
NS_MEDIA = "urn:x-cast:com.google.cast.media"


def _varint(n: int) -> bytes:
    out = b""
    while True:
        b = n & 0x7F
        n >>= 7
        out += bytes([b | (0x80 if n else 0)])
        if not n:
            return out


def cast_frame(src: str, dst: str, ns: str, payload: dict) -> bytes:
    """A CastMessage: protocol 0, source, destination, namespace, STRING payload."""
    def field(num: int, text: str) -> bytes:
        b = text.encode()
        return _varint(num << 3 | 2) + _varint(len(b)) + b
    body = (_varint(1 << 3) + b"\x00" + field(2, src) + field(3, dst) + field(4, ns)
            + _varint(5 << 3) + b"\x00" + field(6, json.dumps(payload)))
    return struct.pack(">I", len(body)) + body


def cast_parse(body: bytes) -> dict:
    out, i = {}, 0
    names = {2: "src", 3: "dst", 4: "ns", 6: "payload"}

    def varint():
        nonlocal i
        n = shift = 0
        while True:
            b = body[i]
            i += 1
            n |= (b & 0x7F) << shift
            shift += 7
            if not b & 0x80:
                return n
    while i < len(body):
        key = varint()
        num, wire = key >> 3, key & 7
        if wire == 0:
            varint()
        elif wire == 2:
            ln = varint()
            if num in names:
                out[names[num]] = body[i:i + ln].decode("utf-8", "replace")
            i += ln
        else:
            raise CastError("the Chromecast sent something unreadable")
    return out


def mdns_target():
    o = os.environ.get("SHANI_TVCAST_MDNS", "").strip()
    if o:
        host, _, port = o.rpartition(":")
        return (host or "127.0.0.1", int(port))
    return ("224.0.0.251", 5353)


def _dns_name(data: bytes, i: int) -> tuple[str, int]:
    labels, jumped, end = [], False, i
    for _ in range(64):
        ln = data[i]
        if ln == 0:
            i += 1
            break
        if ln & 0xC0 == 0xC0:
            if not jumped:
                end = i + 2
            i, jumped = ((ln & 0x3F) << 8) | data[i + 1], True
            continue
        labels.append(data[i + 1:i + 1 + ln].decode("utf-8", "replace"))
        i += 1 + ln
    return ".".join(labels), (end if jumped else i)


def mdns_cast(wait: float) -> list:
    """Every Chromecast that answers a _googlecast._tcp query: name, host, port, id."""
    q = b"\x00\x00\x00\x00\x00\x01\x00\x00\x00\x00\x00\x00"
    q += b"".join(bytes([len(p)]) + p.encode() for p in "_googlecast._tcp.local".split(".")) + b"\x00"
    q += struct.pack(">HH", 12, 0x8001)     # PTR, class IN with the unicast-response bit
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 255)
    try:
        s.bind(("", PORT))
    except OSError:
        s.bind(("", 0))
    recs: dict = {"srv": {}, "txt": {}, "a": {}, "ptr": set()}
    try:
        for _ in range(2):
            s.sendto(q, mdns_target())
        end = time.monotonic() + wait
        while (left := end - time.monotonic()) > 0:
            s.settimeout(left)
            try:
                data, addr = s.recvfrom(9000)
            except socket.timeout:
                break
            try:
                _id, flags, qd, an, ns_, ar = struct.unpack(">HHHHHH", data[:12])
                i = 12
                for _ in range(qd):
                    _n, i = _dns_name(data, i)
                    i += 4
                for _ in range(an + ns_ + ar):
                    name, i = _dns_name(data, i)
                    typ, _cls, _ttl, ln = struct.unpack(">HHIH", data[i:i + 10])
                    i += 10
                    rd = data[i:i + ln]
                    if typ == 12:
                        recs["ptr"].add(_dns_name(data, i)[0])
                    elif typ == 33:
                        recs["srv"][name] = (struct.unpack(">H", rd[4:6])[0], _dns_name(data, i + 6)[0])
                    elif typ == 16:
                        kv, j = {}, 0
                        while j < len(rd):
                            t = rd[j + 1:j + 1 + rd[j]].decode("utf-8", "replace")
                            j += 1 + rd[j]
                            k, _, v = t.partition("=")
                            kv[k] = v
                        recs["txt"][name] = kv
                    elif typ == 1 and ln == 4:
                        recs["a"][name] = socket.inet_ntoa(rd)
                    i += ln
                recs.setdefault("from", {}).update({n: addr[0] for n in recs["srv"]})
            except (struct.error, IndexError):
                continue
    finally:
        s.close()
    out = []
    for inst in recs["ptr"] | set(recs["srv"]):
        if inst not in recs["srv"]:
            continue
        port, target = recs["srv"][inst]
        txt = recs["txt"].get(inst, {})
        host = recs["a"].get(target) or recs.get("from", {}).get(inst, "")
        if not host:
            continue
        out.append({"id": "cast:" + (txt.get("id") or inst), "name": txt.get("fn") or inst.split("._googlecast")[0],
                    "model": txt.get("md", "Chromecast"), "kind": "chromecast", "host": host, "port": port})
    return out


class Chromecast:
    """One TLS connection to a Chromecast; its Default Media Receiver plays the URL."""

    def __init__(self, tv: dict):
        self.tv = tv
        self.sock = None
        self.transport = ""
        self.session = 0
        self.req = 0
        self.replies: dict = {}
        self.media: dict = {}
        self.level = -1
        self.cond = threading.Condition()

    def connect(self):
        if self.sock:
            return
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE       # a Chromecast's certificate is its own, not a CA's
        try:
            raw = socket.create_connection((self.tv["host"], self.tv["port"]), timeout=6)
            self.sock = ctx.wrap_socket(raw)
        except OSError as e:
            raise CastError("the Chromecast is not answering") from e
        self.sock.settimeout(None)
        threading.Thread(target=self.reader, daemon=True).start()
        threading.Thread(target=self.beat, daemon=True).start()
        self.send("receiver-0", NS_CONN, {"type": "CONNECT"})

    def send(self, dst: str, ns: str, payload: dict) -> int:
        if ns not in (NS_CONN, NS_BEAT):
            self.req += 1
            payload = dict(payload, requestId=self.req)
        try:
            self.sock.sendall(cast_frame("sender-0", dst, ns, payload))
        except (OSError, AttributeError) as e:
            self.sock = None
            raise CastError("the Chromecast is not answering") from e
        return self.req

    def ask(self, dst: str, ns: str, payload: dict, timeout: float = 8.0) -> dict:
        rid = self.send(dst, ns, payload)
        end = time.monotonic() + timeout
        with self.cond:
            while rid not in self.replies:
                left = end - time.monotonic()
                if left <= 0 or self.sock is None:
                    raise CastError("the Chromecast is not answering")
                self.cond.wait(left)
            r = self.replies.pop(rid)
        if r.get("type") in ("LOAD_FAILED", "LOAD_CANCELLED", "INVALID_REQUEST", "INVALID_PLAYER_STATE", "LAUNCH_ERROR"):
            raise CastError({"LOAD_FAILED": "the Chromecast could not play this file",
                             "LAUNCH_ERROR": "the Chromecast could not start its player"}.get(r["type"], "the Chromecast refused the request"))
        return r

    def reader(self):
        buf = b""
        sock = self.sock
        try:
            while True:
                while len(buf) < 4 or len(buf) < 4 + struct.unpack(">I", buf[:4])[0]:
                    chunk = sock.recv(65536)
                    if not chunk:
                        raise OSError("closed")
                    buf += chunk
                n = struct.unpack(">I", buf[:4])[0]
                m, buf = cast_parse(buf[4:4 + n]), buf[4 + n:]
                try:
                    p = json.loads(m.get("payload", "{}"))
                except ValueError:
                    continue
                if m.get("ns") == NS_BEAT and p.get("type") == "PING":
                    sock.sendall(cast_frame("sender-0", m.get("src", "receiver-0"), NS_BEAT, {"type": "PONG"}))
                    continue
                with self.cond:
                    if p.get("type") == "MEDIA_STATUS" and p.get("status"):
                        self.media = p["status"][0]
                        self.session = self.media.get("mediaSessionId", self.session)
                    if p.get("type") == "RECEIVER_STATUS":
                        lvl = p.get("status", {}).get("volume", {}).get("level")
                        if lvl is not None:
                            self.level = round(lvl * 100)
                    if p.get("requestId"):
                        self.replies[p["requestId"]] = p
                    self.cond.notify_all()
        except (OSError, ValueError, CastError):
            with self.cond:
                self.sock = None
                self.cond.notify_all()

    def beat(self):
        while self.sock is not None:
            time.sleep(5)
            try:
                if self.sock is not None:
                    self.sock.sendall(cast_frame("sender-0", "receiver-0", NS_BEAT, {"type": "PING"}))
            except OSError:
                return

    def load(self, url: str, mime: str, top: str, title: str) -> None:
        self.connect()
        st = self.ask("receiver-0", NS_RECV, {"type": "LAUNCH", "appId": CAST_MEDIA_APP})
        app = next((a for a in st.get("status", {}).get("applications", []) if a.get("appId") == CAST_MEDIA_APP), None)
        if not app:
            raise CastError("the Chromecast could not start its player")
        self.transport = app["transportId"]
        self.send(self.transport, NS_CONN, {"type": "CONNECT"})
        self.ask(self.transport, NS_MEDIA, {"type": "LOAD", "autoplay": True, "currentTime": 0, "media": {
            "contentId": url, "contentType": mime, "streamType": "BUFFERED",
            "metadata": {"metadataType": 0, "title": title}}}, timeout=20)

    def media_cmd(self, kind: str, **extra):
        if not self.transport or not self.session:
            raise CastError("nothing is playing on the Chromecast")
        self.ask(self.transport, NS_MEDIA, dict({"type": kind, "mediaSessionId": self.session}, **extra))

    def pause(self):
        self.media_cmd("PAUSE")

    def resume(self):
        self.media_cmd("PLAY")

    def stop(self):
        try:
            self.media_cmd("STOP")
        finally:
            self.close()

    def seek(self, seconds: float):
        self.media_cmd("SEEK", currentTime=float(seconds))

    def volume(self, v: int):
        self.connect()
        self.ask("receiver-0", NS_RECV, {"type": "SET_VOLUME", "volume": {"level": v / 100.0}})

    def status(self, volume: int) -> tuple:
        if self.transport and self.session:
            self.ask(self.transport, NS_MEDIA, {"type": "GET_STATUS", "mediaSessionId": self.session})
        m = self.media
        st = {"PLAYING": "playing", "PAUSED": "paused", "BUFFERING": "loading", "IDLE": "stopped"}.get(m.get("playerState", ""), "")
        dur = (m.get("media") or {}).get("duration") or 0
        return st, float(m.get("currentTime", 0) or 0), float(dur), self.level if self.level >= 0 else volume

    def close(self):
        s, self.sock = self.sock, None
        self.transport, self.session = "", 0
        if s:
            try:
                s.close()
            except OSError:
                pass


def backend(tv: dict):
    return Chromecast(tv) if tv.get("kind") == "chromecast" else Dlna(tv)


# ---- the session: one TV, one file ----------------------------------------------
class Session:
    def __init__(self, server: FileServer, notify):
        self.server = server
        self.notify = notify          # called after every state change
        self.renderers: dict = {}
        self.tv: dict | None = None
        self.dev = None               # the backend talking to self.tv
        self.title = ""
        self.path = ""
        self.status = "idle"
        self.position = 0.0
        self.duration = 0.0
        self.volume = -1
        self.lock = threading.RLock()

    def state(self) -> dict:
        return {"type": "state", "renderer": self.tv["id"] if self.tv else "",
                "name": self.tv["name"] if self.tv else "", "kind": self.tv["kind"] if self.tv else "",
                "title": self.title, "path": self.path, "status": self.status,
                "position": round(self.position, 1), "duration": round(self.duration, 1), "volume": self.volume}

    def need(self):
        if not self.tv or not self.dev:
            raise CastError("nothing is playing on a TV")
        return self.dev

    def discover(self) -> list:
        found = discover()
        with self.lock:
            self.renderers = {d["id"]: d for d in found}
            if self.tv and self.tv["id"] not in self.renderers:
                self.renderers[self.tv["id"]] = self.tv
        return [public(d) for d in self.renderers.values()]

    def play(self, rid: str, path: str) -> None:
        if not path.startswith("/") or not os.path.isfile(path):
            raise CastError("that file is not there")
        mime, top = kind_of(path)
        tv = self.renderers.get(rid)
        if not tv:
            raise CastError("that TV is no longer on this network")
        with self.lock:
            if self.dev and self.tv and self.tv["id"] != rid:
                try:
                    self.dev.stop()
                except CastError:
                    pass
                self.dev.close()
            if not self.dev or not self.tv or self.tv["id"] != rid:
                self.dev = backend(tv)
            self.tv, self.path = tv, path
            self.title = os.path.splitext(os.path.basename(path))[0]
            self.status, self.position, self.duration = "loading", 0.0, 0.0
        self.notify()
        url = self.server.offer(path, mime, tv["host"])
        try:
            self.dev.load(url, mime, top, self.title)
        except CastError:
            with self.lock:
                self.status, self.tv = "idle", None
                if self.dev:
                    self.dev.close()
                self.dev = None
            self.notify()
            raise
        with self.lock:
            self.status = "playing"
        self.poll()

    def control(self, op: str, value=None) -> None:
        dev = self.need()
        if op == "pause":
            dev.pause()
        elif op == "resume":
            dev.resume()
        elif op == "stop":
            try:
                dev.stop()
            finally:
                with self.lock:
                    dev.close()
                    self.tv, self.dev, self.status, self.title, self.path = None, None, "idle", "", ""
                    self.position = self.duration = 0.0
                self.notify()
            return
        elif op == "seek":
            dev.seek(float(value))
        elif op == "volume":
            dev.volume(max(0, min(100, int(value))))
        self.poll()

    def poll(self) -> None:
        """Ask the TV where it is; called every second while a TV plays."""
        with self.lock:
            if not self.tv or not self.dev:
                return
            try:
                st, pos, dur, vol = self.dev.status(self.volume)
            except CastError:
                return
            st = st or self.status
            changed = (st, int(pos), vol) != (self.status, int(self.position), self.volume)
            self.status, self.position, self.volume = st, pos, vol
            self.duration = dur or self.duration
        if changed:
            self.notify()


# ---- MPRIS: the TV as a player the rest of the desktop already knows ----------
MPRIS_XML = """<node>
<interface name="org.mpris.MediaPlayer2">
 <method name="Raise"/><method name="Quit"/>
 <property name="CanQuit" type="b" access="read"/><property name="CanRaise" type="b" access="read"/>
 <property name="HasTrackList" type="b" access="read"/><property name="Identity" type="s" access="read"/>
 <property name="SupportedUriSchemes" type="as" access="read"/><property name="SupportedMimeTypes" type="as" access="read"/>
</interface>
<interface name="org.mpris.MediaPlayer2.Player">
 <method name="Next"/><method name="Previous"/><method name="Pause"/><method name="PlayPause"/>
 <method name="Stop"/><method name="Play"/>
 <method name="Seek"><arg direction="in" type="x" name="Offset"/></method>
 <method name="SetPosition"><arg direction="in" type="o" name="TrackId"/><arg direction="in" type="x" name="Position"/></method>
 <method name="OpenUri"><arg direction="in" type="s" name="Uri"/></method>
 <signal name="Seeked"><arg type="x" name="Position"/></signal>
 <property name="PlaybackStatus" type="s" access="read"/><property name="Rate" type="d" access="readwrite"/>
 <property name="Metadata" type="a{sv}" access="read"/><property name="Volume" type="d" access="readwrite"/>
 <property name="Position" type="x" access="read"/><property name="MinimumRate" type="d" access="read"/>
 <property name="MaximumRate" type="d" access="read"/><property name="CanGoNext" type="b" access="read"/>
 <property name="CanGoPrevious" type="b" access="read"/><property name="CanPlay" type="b" access="read"/>
 <property name="CanPause" type="b" access="read"/><property name="CanSeek" type="b" access="read"/>
 <property name="CanControl" type="b" access="read"/>
</interface>
</node>"""


class Mpris:
    def __init__(self, session: Session, ops: queue.Queue):
        from gi.repository import Gio, GLib
        self.Gio, self.GLib = Gio, GLib
        self.session, self.ops = session, ops
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        self.info = Gio.DBusNodeInfo.new_for_xml(MPRIS_XML)
        self.regs, self.owner, self.last = [], 0, {}

    def _status(self) -> str:
        return {"playing": "Playing", "paused": "Paused", "loading": "Playing"}.get(self.session.status, "Stopped")

    def _props(self, iface: str) -> dict:
        V, s = self.GLib.Variant, self.session
        if iface == "org.mpris.MediaPlayer2":
            return {"CanQuit": V("b", False), "CanRaise": V("b", False), "HasTrackList": V("b", False),
                    "Identity": V("s", f"TV · {s.tv['name']}" if s.tv else "TV"),
                    "SupportedUriSchemes": V("as", []), "SupportedMimeTypes": V("as", [])}
        meta = {"mpris:trackid": V("o", TRACK), "xesam:title": V("s", s.title)}
        if s.duration:
            meta["mpris:length"] = V("x", int(s.duration * 1e6))
        if s.tv:
            meta["xesam:artist"] = V("as", [s.tv["name"]])
        return {"PlaybackStatus": V("s", self._status()), "Rate": V("d", 1.0), "Metadata": V("a{sv}", meta),
                "Volume": V("d", max(0, s.volume) / 100.0), "Position": V("x", int(s.position * 1e6)),
                "MinimumRate": V("d", 1.0), "MaximumRate": V("d", 1.0), "CanGoNext": V("b", False),
                "CanGoPrevious": V("b", False), "CanPlay": V("b", True), "CanPause": V("b", True),
                "CanSeek": V("b", s.duration > 0), "CanControl": V("b", True)}

    def _call(self, _c, _sender, _path, iface, method, params, inv):
        p = params.unpack()
        if iface == "org.freedesktop.DBus.Properties":
            if method == "Get":
                inv.return_value(self.GLib.Variant("(v)", (self._props(p[0])[p[1]],)))
            elif method == "GetAll":
                inv.return_value(self.GLib.Variant("(a{sv})", (self._props(p[0]),)))
            else:
                if p[1] == "Volume":
                    self.ops.put({"op": "volume", "value": round(p[2] * 100)})
                inv.return_value(None)
            return
        s = self.session
        op = {"Play": {"op": "resume"}, "Pause": {"op": "pause"}, "Stop": {"op": "stop"},
              "PlayPause": {"op": "pause" if s.status == "playing" else "resume"},
              "Seek": {"op": "seek", "position": s.position + (p[0] / 1e6 if p else 0)},
              "SetPosition": {"op": "seek", "position": (p[1] / 1e6) if len(p) > 1 else 0}}.get(method)
        if op:
            self.ops.put(op)
        inv.return_value(None)

    def _get(self, _c, _s, _p, iface, name):
        return self._props(iface)[name]

    def _set(self, _c, _s, _p, _iface, name, value):
        if name == "Volume":
            self.ops.put({"op": "volume", "value": round(value.unpack() * 100)})
        return True

    def update(self) -> bool:
        """Own the name while a TV plays; announce what changed (on the GLib loop)."""
        s = self.session
        if s.tv and not self.owner:
            for iface in self.info.interfaces:
                self.regs.append(self.bus.register_object("/org/mpris/MediaPlayer2", iface, self._call, self._get, self._set))
            self.owner = self.Gio.bus_own_name_on_connection(self.bus, MPRIS_NAME, self.Gio.BusNameOwnerFlags.NONE, None, None)
            self.last = {}
        elif not s.tv and self.owner:
            self.Gio.bus_unown_name(self.owner)
            for r in self.regs:
                self.bus.unregister_object(r)
            self.regs, self.owner = [], 0
        if self.owner:
            now = self._props("org.mpris.MediaPlayer2.Player")
            now.pop("Position")
            changed = {k: v for k, v in now.items() if self.last.get(k) != v.print_(False)}
            if changed:
                self.last.update({k: v.print_(False) for k, v in changed.items()})
                self.bus.emit_signal(None, "/org/mpris/MediaPlayer2", "org.freedesktop.DBus.Properties",
                                     "PropertiesChanged", self.GLib.Variant(
                                         "(sa{sv}as)", ("org.mpris.MediaPlayer2.Player", changed, [])))
        return False


# ---- the daemon ----------------------------------------------------------------
def serve() -> int:
    try:
        server = FileServer(PORT)
    except OSError:
        server = FileServer(0)
    ops: queue.Queue = queue.Queue()
    mpris = None
    loop = None

    def notify():
        emit(session.state())
        if mpris is not None:
            mpris.GLib.idle_add(mpris.update)

    session = Session(server, notify)
    if os.environ.get("SHANI_TVCAST_MPRIS", "1") != "0":
        try:
            mpris = Mpris(session, ops)
            from gi.repository import GLib
            loop = GLib.MainLoop()
        except Exception as exc:   # no gi, no session bus: still plays, just no media card
            print(f"tvcast: no MPRIS player ({exc})", file=sys.stderr)
            mpris = None

    def worker():
        while True:
            c = ops.get()
            if c is None:
                break
            op = c.get("op", "")
            try:
                if op == "discover":
                    emit({"type": "renderers", "renderers": session.discover()})
                elif op == "play":
                    session.play(str(c.get("id", "")), str(c.get("path", "")))
                elif op in ("pause", "resume", "stop", "seek", "volume"):
                    session.control(op, c.get("position", c.get("value")))
                elif op == "poll":
                    session.poll()
            except (CastError, ValueError, TypeError) as exc:
                emit({"type": "error", "op": op, "error": str(exc)})
        if loop is not None:
            loop.quit()

    def ticker():
        while True:
            time.sleep(1)
            if session.tv and session.status in ("playing", "loading", "paused") and ops.empty():
                ops.put({"op": "poll"})

    def reader():
        for line in sys.stdin:
            try:
                c = json.loads(line)
            except ValueError:
                continue
            if isinstance(c, dict):
                ops.put(c)
        ops.put(None)

    emit({"type": "ready", "port": server.port})
    threading.Thread(target=ticker, daemon=True).start()
    threading.Thread(target=reader, daemon=True).start()
    if loop is not None:
        threading.Thread(target=worker, daemon=True).start()
        loop.run()
    else:
        worker()
    if session.dev:                # the shell went away mid-film: leave the TV quiet
        try:
            session.dev.stop()
        except CastError:
            pass
    return 0


def main(argv: list) -> int:
    if len(argv) >= 2 and argv[1] == "discover":
        wait = 3.0
        if "--wait" in argv:
            wait = float(argv[argv.index("--wait") + 1])
        print(json.dumps({"renderers": [public(d) for d in discover(wait)]}, ensure_ascii=False))
        return 0
    if len(argv) >= 2 and argv[1] == "serve":
        return serve()
    print(__doc__.split("\n\n")[2], file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
