#!/usr/bin/env python3
"""A stand-in DLNA TV (UPnP MediaRenderer) for bridge/tvcast.py's tests and the
tv-cast shell part.

It answers SSDP M-SEARCH on a UDP port (unicast: point SHANI_TVCAST_SSDP at it),
serves a device description, and implements the AVTransport and RenderingControl
actions a real renderer has - refusing what a real one refuses (UPnP error codes):
  718  InstanceID other than 0              402  a bad Channel or volume
  716  a URI it cannot fetch                714  a file that is not a video, song
                                                 or picture (by Content-Type)
  701  Play with no URI, Pause when not playing, Seek when stopped
  710  a Seek unit other than REL_TIME
Like a TV it fetches the URI it is given (the first 64 bytes, by Range), so a
test sees the file really reached it. Every action is a JSON line in --log.

    fake-dlna-tv.py [--ssdp-port N] [--http-port N] [--name NAME] [--log FILE]
                    [--duration SECONDS] [--no-rc]
prints {"ssdp": N, "http": N} once listening.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import socket
import sys
import threading
import time
import urllib.request
import xml.etree.ElementTree as ET
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

AVT = "urn:schemas-upnp-org:service:AVTransport:1"
RC = "urn:schemas-upnp-org:service:RenderingControl:1"
CM = "urn:schemas-upnp-org:service:ConnectionManager:1"


def local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


class TV:
    def __init__(self, a):
        self.a = a
        self.uri = ""
        self.mime = ""
        self.head = b""
        self.state = "NO_MEDIA_PRESENT"
        self.pos = 0.0
        self.since = 0.0
        self.volume = 30
        self.lock = threading.Lock()

    def log(self, **kw):
        if self.a.log:
            with open(self.a.log, "a") as f:
                f.write(json.dumps(kw) + "\n")

    def position(self) -> float:
        p = self.pos + (time.monotonic() - self.since if self.state == "PLAYING" else 0)
        return min(p, self.a.duration)


def hms(s: float) -> str:
    s = int(s)
    return f"{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}"


class Fault(Exception):
    def __init__(self, code: int, desc: str):
        self.code, self.desc = code, desc


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ssdp-port", type=int, default=0)
    ap.add_argument("--http-port", type=int, default=0)
    ap.add_argument("--name", default="Living room TV")
    ap.add_argument("--log", default="")
    ap.add_argument("--duration", type=float, default=100.0)
    ap.add_argument("--no-rc", action="store_true")
    a = ap.parse_args()
    tv = TV(a)
    udn = "uuid:5ba1e000-0000-4000-8000-00000000f4e1"

    def desc(host: str, port: int) -> str:
        rc = "" if a.no_rc else (f"<service><serviceType>{RC}</serviceType><serviceId>urn:upnp-org:serviceId:RenderingControl</serviceId>"
                                 "<controlURL>/RenderingControl/control</controlURL><eventSubURL>/rc/event</eventSubURL><SCPDURL>/rc.xml</SCPDURL></service>")
        return ('<?xml version="1.0"?><root xmlns="urn:schemas-upnp-org:device-1-0"><specVersion><major>1</major><minor>0</minor></specVersion>'
                f'<device><deviceType>urn:schemas-upnp-org:device:MediaRenderer:1</deviceType><friendlyName>{html.escape(a.name)}</friendlyName>'
                f'<manufacturer>Testbed</manufacturer><modelName>Stand-in TV</modelName><UDN>{udn}</UDN><serviceList>'
                f'<service><serviceType>{AVT}</serviceType><serviceId>urn:upnp-org:serviceId:AVTransport</serviceId>'
                '<controlURL>/AVTransport/control</controlURL><eventSubURL>/avt/event</eventSubURL><SCPDURL>/avt.xml</SCPDURL></service>'
                f'{rc}<service><serviceType>{CM}</serviceType><serviceId>urn:upnp-org:serviceId:ConnectionManager</serviceId>'
                '<controlURL>/ConnectionManager/control</controlURL><eventSubURL>/cm/event</eventSubURL><SCPDURL>/cm.xml</SCPDURL></service>'
                '</serviceList></device></root>')

    def act(service: str, action: str, args: dict) -> dict:
        if args.get("InstanceID") != "0":
            raise Fault(718, "Invalid InstanceID")
        with tv.lock:
            if service == RC:
                if args.get("Channel") != "Master":
                    raise Fault(402, "Invalid Args")
                if action == "GetVolume":
                    return {"CurrentVolume": str(tv.volume)}
                if action == "SetVolume":
                    v = args.get("DesiredVolume", "")
                    if not v.isdigit() or int(v) > 100:
                        raise Fault(402, "Invalid Args")
                    tv.volume = int(v)
                    return {}
                raise Fault(401, "Invalid Action")
            if action == "SetAVTransportURI":
                uri = args.get("CurrentURI", "")
                try:
                    req = urllib.request.Request(uri, headers={"Range": "bytes=0-63"})
                    with urllib.request.urlopen(req, timeout=4) as r:
                        tv.head, tv.mime, status = r.read(), r.headers.get("Content-Type", ""), r.status
                except Exception:
                    raise Fault(716, "Resource not found") from None
                if tv.mime.split("/")[0] not in ("video", "audio", "image"):
                    raise Fault(714, "Illegal MIME-type")
                meta = args.get("CurrentURIMetaData", "")
                title = ""
                if meta:
                    try:
                        title = next((e.text or "" for e in ET.fromstring(meta).iter() if local(e.tag) == "title"), "")
                    except ET.ParseError:
                        raise Fault(402, "Invalid Args") from None
                tv.uri, tv.state, tv.pos = uri, "STOPPED", 0.0
                tv.log(action=action, uri=uri, mime=tv.mime, status=status, head=tv.head.hex(), title=title)
                return {}
            if action == "Play":
                if not tv.uri:
                    raise Fault(701, "Transition not available")
                if tv.state != "PLAYING":
                    tv.since = time.monotonic()
                tv.state = "PLAYING"
                return {}
            if action == "Pause":
                if tv.state != "PLAYING":
                    raise Fault(701, "Transition not available")
                tv.pos, tv.state = tv.position(), "PAUSED_PLAYBACK"
                return {}
            if action == "Stop":
                if tv.uri:
                    tv.state, tv.pos = "STOPPED", 0.0
                return {}
            if action == "Seek":
                if args.get("Unit") != "REL_TIME":
                    raise Fault(710, "Seek mode not supported")
                m = re.match(r"^(\d+):(\d\d):(\d\d)$", args.get("Target", ""))
                if not m:
                    raise Fault(711, "Illegal seek target")
                if tv.state not in ("PLAYING", "PAUSED_PLAYBACK"):
                    raise Fault(701, "Transition not available")
                tv.pos, tv.since = int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3]), time.monotonic()
                return {}
            if action == "GetTransportInfo":
                return {"CurrentTransportState": tv.state, "CurrentTransportStatus": "OK", "CurrentSpeed": "1"}
            if action == "GetPositionInfo":
                return {"Track": "1" if tv.uri else "0", "TrackDuration": hms(a.duration) if tv.uri else "0:00:00",
                        "TrackURI": tv.uri, "RelTime": hms(tv.position()), "AbsTime": "NOT_IMPLEMENTED",
                        "RelCount": "2147483647", "AbsCount": "2147483647", "TrackMetaData": ""}
        raise Fault(401, "Invalid Action")

    class H(BaseHTTPRequestHandler):
        def log_message(self, *_a):
            pass

        def reply(self, code: int, body: str, ctype='text/xml; charset="utf-8"'):
            b = body.encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):
            if self.path == "/desc.xml":
                self.reply(200, desc(*self.server.server_address))
            else:
                self.reply(404, "")

        def do_POST(self):
            service = {"/AVTransport/control": AVT, "/RenderingControl/control": RC}.get(self.path)
            if not service or (service == RC and a.no_rc):
                self.reply(404, "")
                return
            sa = self.headers.get("SOAPACTION", "").strip('"')
            body = self.rfile.read(int(self.headers.get("Content-Length", "0") or 0))
            if not sa.startswith(service + "#"):
                self.reply(500, fault(401, "Invalid Action"))
                return
            action = sa.split("#", 1)[1]
            try:
                root = ET.fromstring(body)
                el = next(e for e in root.iter() if local(e.tag) == action)
                args = {local(c.tag): (c.text or "") for c in el}
            except (ET.ParseError, StopIteration):
                self.reply(500, fault(402, "Invalid Args"))
                return
            try:
                out = act(service, action, args)
            except Fault as f:
                tv.log(action=action, fault=f.code)
                self.reply(500, fault(f.code, f.desc))
                return
            if not action.startswith("Get") and action != "SetAVTransportURI":
                tv.log(action=action, **{k: v for k, v in args.items() if k != "InstanceID"})
            self.reply(200, '<?xml version="1.0"?><s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"><s:Body>'
                            f'<u:{action}Response xmlns:u="{service}">'
                            + "".join(f"<{k}>{html.escape(v)}</{k}>" for k, v in out.items())
                            + f"</u:{action}Response></s:Body></s:Envelope>")

    def fault(code: int, desc_: str) -> str:
        return ('<?xml version="1.0"?><s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"><s:Body><s:Fault>'
                '<faultcode>s:Client</faultcode><faultstring>UPnPError</faultstring><detail>'
                f'<UPnPError xmlns="urn:schemas-upnp-org:control-1-0"><errorCode>{code}</errorCode>'
                f'<errorDescription>{desc_}</errorDescription></UPnPError></detail></s:Fault></s:Body></s:Envelope>')

    httpd = ThreadingHTTPServer(("127.0.0.1", a.http_port), H)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    hport = httpd.server_address[1]
    udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    udp.bind(("127.0.0.1", a.ssdp_port))
    print(json.dumps({"ssdp": udp.getsockname()[1], "http": hport}), flush=True)
    while True:
        data, addr = udp.recvfrom(4096)
        text = data.decode("utf-8", "replace")
        if not text.startswith("M-SEARCH"):
            continue
        st = next((l.split(":", 1)[1].strip() for l in text.split("\r\n") if l.lower().startswith("st:")), "")
        if st not in ("ssdp:all", "upnp:rootdevice", "urn:schemas-upnp-org:device:MediaRenderer:1"):
            continue
        udp.sendto(("HTTP/1.1 200 OK\r\nCACHE-CONTROL: max-age=1800\r\nEXT:\r\n"
                    f"LOCATION: http://127.0.0.1:{hport}/desc.xml\r\nSERVER: Linux UPnP/1.0 Testbed/1\r\n"
                    f"ST: {st}\r\nUSN: {udn}::{st}\r\n\r\n").encode(), addr)


if __name__ == "__main__":
    sys.exit(main())
