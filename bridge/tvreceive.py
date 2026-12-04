#!/usr/bin/env python3
"""tvreceive - let phones and other computers play on this computer.

The other half of tvcast.py: while it runs this computer is a UPnP/DLNA media
renderer on the network, like a TV. A phone's "cast" or "play to" button (any
DLNA app, a gallery's or a music app's) lists it by name; what it sends opens in
the shell's Media Player, and the phone's pause, seek and volume reach it.
Standard library only.

    tvreceive.py serve [--name NAME]
      out  {"type": "ready", "port": N, "name": NAME}
           {"type": "open", "uri": URL, "title": T, "mime": M, "from": IP}
           {"type": "play"} {"type": "pause"} {"type": "stop"}
           {"type": "seek", "position": SECONDS}
           {"type": "volume", "value": 0..100} {"type": "mute", "on": bool}
      in   {"op": "state", "status": "playing"|"paused"|"stopped",
            "position": S, "duration": S, "volume": 0..100, "mute": bool}
           (the Media Player's own state, which the phone asks for)

Only http and https addresses are taken. It answers SSDP searches on the
standard group (239.255.255.250:1900, shared with any other UPnP program) and
announces itself when it starts and leaves.

Env:
  SHANI_TVRECEIVE_PORT  53320, its HTTP port (0: any, for tests); the shell
                        opens it and 1900/udp in the firewall while this runs
  SHANI_TVRECEIVE_SSDP  host:port to listen on instead of the multicast group
                        (tests; no announcements then)
"""
from __future__ import annotations

import html
import json
import os
import re
import socket
import struct
import sys
import threading
import uuid
import xml.etree.ElementTree as ET
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = int(os.environ.get("SHANI_TVRECEIVE_PORT", "53320"))
GROUP = ("239.255.255.250", 1900)
DEVICE = "urn:schemas-upnp-org:device:MediaRenderer:1"
AVT = "urn:schemas-upnp-org:service:AVTransport:1"
RC = "urn:schemas-upnp-org:service:RenderingControl:1"
CM = "urn:schemas-upnp-org:service:ConnectionManager:1"
SINK = ",".join(f"http-get:*:{m}:*" for m in (
    "video/mp4", "video/x-matroska", "video/x-mkv", "video/webm", "video/quicktime", "video/x-msvideo",
    "video/mpeg", "video/mp2t", "video/3gpp", "audio/mpeg", "audio/mp4", "audio/aac", "audio/flac",
    "audio/x-flac", "audio/ogg", "audio/opus", "audio/wav", "audio/x-wav", "audio/L16", "image/jpeg",
    "image/png", "image/gif", "image/webp", "application/vnd.apple.mpegurl", "application/x-mpegurl"))

_out = threading.Lock()


def emit(obj: dict) -> None:
    with _out:
        sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
        sys.stdout.flush()


def local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def hms(s: float) -> str:
    s = max(0, int(s))
    return f"{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}"


def stable_udn() -> str:
    """The same id on every run, so a phone keeps it in its list."""
    base = os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state")
    path = os.path.join(base, "shani", "tvreceive-udn")
    try:
        with open(path) as f:
            u = f.read().strip()
            if u.startswith("uuid:"):
                return u
    except OSError:
        pass
    u = f"uuid:{uuid.uuid4()}"
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(u)
    except OSError:
        pass
    return u


class Fault(Exception):
    def __init__(self, code: int, desc: str):
        self.code, self.desc = code, desc


# the actions each service has, as its SCPD lists them (control points read these)
ACTIONS = {
    AVT: {"SetAVTransportURI": (["InstanceID", "CurrentURI", "CurrentURIMetaData"], []),
          "GetMediaInfo": (["InstanceID"], ["NrTracks", "MediaDuration", "CurrentURI", "CurrentURIMetaData",
                                            "NextURI", "NextURIMetaData", "PlayMedium", "RecordMedium", "WriteStatus"]),
          "GetTransportInfo": (["InstanceID"], ["CurrentTransportState", "CurrentTransportStatus", "CurrentSpeed"]),
          "GetPositionInfo": (["InstanceID"], ["Track", "TrackDuration", "TrackMetaData", "TrackURI", "RelTime",
                                               "AbsTime", "RelCount", "AbsCount"]),
          "GetDeviceCapabilities": (["InstanceID"], ["PlayMedia", "RecMedia", "RecQualityModes"]),
          "GetTransportSettings": (["InstanceID"], ["PlayMode", "RecQualityMode"]),
          "GetCurrentTransportActions": (["InstanceID"], ["Actions"]),
          "Stop": (["InstanceID"], []), "Play": (["InstanceID", "Speed"], []), "Pause": (["InstanceID"], []),
          "Seek": (["InstanceID", "Unit", "Target"], [])},
    RC: {"GetVolume": (["InstanceID", "Channel"], ["CurrentVolume"]),
         "SetVolume": (["InstanceID", "Channel", "DesiredVolume"], []),
         "GetMute": (["InstanceID", "Channel"], ["CurrentMute"]),
         "SetMute": (["InstanceID", "Channel", "DesiredMute"], [])},
    CM: {"GetProtocolInfo": ([], ["Source", "Sink"]),
         "GetCurrentConnectionIDs": ([], ["ConnectionIDs"]),
         "GetCurrentConnectionInfo": (["ConnectionID"], ["RcsID", "AVTransportID", "ProtocolInfo",
                                                         "PeerConnectionManager", "PeerConnectionID", "Direction", "Status"])},
}


def scpd(service: str) -> str:
    acts = "".join(
        f"<action><name>{n}</name><argumentList>"
        + "".join(f"<argument><name>{a}</name><direction>in</direction><relatedStateVariable>A_ARG_TYPE_{a}</relatedStateVariable></argument>" for a in ins)
        + "".join(f"<argument><name>{a}</name><direction>out</direction><relatedStateVariable>A_ARG_TYPE_{a}</relatedStateVariable></argument>" for a in outs)
        + "</argumentList></action>"
        for n, (ins, outs) in ACTIONS[service].items())
    names = sorted({a for ins, outs in ACTIONS[service].values() for a in ins + outs})
    vars_ = "".join(f'<stateVariable sendEvents="no"><name>A_ARG_TYPE_{a}</name><dataType>string</dataType></stateVariable>' for a in names)
    if service == AVT:
        vars_ += '<stateVariable sendEvents="yes"><name>LastChange</name><dataType>string</dataType></stateVariable>'
    return ('<?xml version="1.0"?><scpd xmlns="urn:schemas-upnp-org:service-1-0"><specVersion><major>1</major><minor>0</minor></specVersion>'
            f"<actionList>{acts}</actionList><serviceStateTable>{vars_}</serviceStateTable></scpd>")


class Renderer:
    def __init__(self, name: str):
        self.name = name
        self.udn = stable_udn()
        self.uri = ""
        self.meta = ""
        self.status = "stopped"        # what the Media Player last said
        self.position = 0.0
        self.duration = 0.0
        self.volume = 50
        self.mute = False
        self.lock = threading.Lock()

    def description(self) -> str:
        svc = lambda t, n: (f"<service><serviceType>{t}</serviceType><serviceId>urn:upnp-org:serviceId:{n}</serviceId>"
                            f"<SCPDURL>/{n}.xml</SCPDURL><controlURL>/{n}/control</controlURL><eventSubURL>/{n}/event</eventSubURL></service>")
        return ('<?xml version="1.0"?><root xmlns="urn:schemas-upnp-org:device-1-0" xmlns:dlna="urn:schemas-dlna-org:device-1-0">'
                '<specVersion><major>1</major><minor>0</minor></specVersion><device>'
                f"<deviceType>{DEVICE}</deviceType><friendlyName>{html.escape(self.name)}</friendlyName>"
                "<dlna:X_DLNADOC>DMR-1.50</dlna:X_DLNADOC><manufacturer>Shani OS</manufacturer>"
                "<modelName>Shani OS Media Player</modelName><modelDescription>Plays what a phone casts to it</modelDescription>"
                f"<UDN>{self.udn}</UDN><serviceList>{svc(AVT, 'AVTransport')}{svc(RC, 'RenderingControl')}"
                f"{svc(CM, 'ConnectionManager')}</serviceList></device></root>")

    def state_upnp(self) -> str:
        if not self.uri:
            return "NO_MEDIA_PRESENT"
        return {"playing": "PLAYING", "paused": "PAUSED_PLAYBACK", "loading": "TRANSITIONING"}.get(self.status, "STOPPED")

    def act(self, service: str, action: str, args: dict, peer: str) -> dict:
        if action not in ACTIONS.get(service, {}):
            raise Fault(401, "Invalid Action")
        if service != CM and args.get("InstanceID") != "0":
            raise Fault(718, "Invalid InstanceID")
        with self.lock:
            if service == CM:
                if action == "GetProtocolInfo":
                    return {"Source": "", "Sink": SINK}
                if action == "GetCurrentConnectionIDs":
                    return {"ConnectionIDs": "0"}
                if args.get("ConnectionID") != "0":
                    raise Fault(706, "Invalid connection reference")
                return {"RcsID": "0", "AVTransportID": "0", "ProtocolInfo": "", "PeerConnectionManager": "",
                        "PeerConnectionID": "-1", "Direction": "Input", "Status": "OK"}
            if service == RC:
                if args.get("Channel") != "Master":
                    raise Fault(402, "Invalid Args")
                if action == "GetVolume":
                    return {"CurrentVolume": str(self.volume)}
                if action == "GetMute":
                    return {"CurrentMute": "1" if self.mute else "0"}
                if action == "SetVolume":
                    v = args.get("DesiredVolume", "")
                    if not v.isdigit() or int(v) > 100:
                        raise Fault(402, "Invalid Args")
                    self.volume = int(v)
                    emit({"type": "volume", "value": self.volume})
                    return {}
                m = args.get("DesiredMute", "").lower()
                if m not in ("0", "1", "true", "false"):
                    raise Fault(402, "Invalid Args")
                self.mute = m in ("1", "true")
                emit({"type": "mute", "on": self.mute})
                return {}
            # AVTransport
            if action == "SetAVTransportURI":
                uri = args.get("CurrentURI", "").strip()
                if not re.match(r"^https?://[^\s/]+", uri):
                    raise Fault(716, "Resource not found")
                title, mime = "", ""
                meta = args.get("CurrentURIMetaData", "")
                if meta.strip():
                    try:
                        root = ET.fromstring(meta)
                        for el in root.iter():
                            if local(el.tag) == "title" and not title:
                                title = (el.text or "").strip()
                            elif local(el.tag) == "res" and not mime:
                                parts = el.get("protocolInfo", "").split(":")
                                mime = parts[2] if len(parts) > 2 else ""
                    except ET.ParseError:
                        pass               # many phones send loose metadata; the address is what counts
                self.uri, self.meta = uri, meta
                self.status, self.position, self.duration = "stopped", 0.0, 0.0
                emit({"type": "open", "uri": uri, "title": title, "mime": mime, "from": peer})
                return {}
            if action == "Play":
                if not self.uri:
                    raise Fault(701, "Transition not available")
                emit({"type": "play"})
                self.status = "loading" if self.status == "stopped" else "playing"
                return {}
            if action == "Pause":
                if self.status not in ("playing", "loading"):
                    raise Fault(701, "Transition not available")
                self.status = "paused"
                emit({"type": "pause"})
                return {}
            if action == "Stop":
                if self.uri:
                    self.status = "stopped"
                    emit({"type": "stop"})
                return {}
            if action == "Seek":
                unit, target = args.get("Unit", ""), args.get("Target", "")
                if unit not in ("REL_TIME", "ABS_TIME"):
                    raise Fault(710, "Seek mode not supported")
                m = re.match(r"^(\d+):(\d{1,2}):(\d{1,2})(?:\.\d+)?$", target)
                if not m:
                    raise Fault(711, "Illegal seek target")
                if not self.uri:
                    raise Fault(701, "Transition not available")
                self.position = int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3])
                emit({"type": "seek", "position": self.position})
                return {}
            if action == "GetTransportInfo":
                return {"CurrentTransportState": self.state_upnp(), "CurrentTransportStatus": "OK", "CurrentSpeed": "1"}
            if action == "GetPositionInfo":
                return {"Track": "1" if self.uri else "0", "TrackDuration": hms(self.duration),
                        "TrackMetaData": self.meta, "TrackURI": self.uri, "RelTime": hms(self.position),
                        "AbsTime": hms(self.position), "RelCount": "2147483647", "AbsCount": "2147483647"}
            if action == "GetMediaInfo":
                return {"NrTracks": "1" if self.uri else "0", "MediaDuration": hms(self.duration),
                        "CurrentURI": self.uri, "CurrentURIMetaData": self.meta, "NextURI": "", "NextURIMetaData": "",
                        "PlayMedium": "NETWORK", "RecordMedium": "NOT_IMPLEMENTED", "WriteStatus": "NOT_IMPLEMENTED"}
            if action == "GetDeviceCapabilities":
                return {"PlayMedia": "NETWORK", "RecMedia": "NOT_IMPLEMENTED", "RecQualityModes": "NOT_IMPLEMENTED"}
            if action == "GetTransportSettings":
                return {"PlayMode": "NORMAL", "RecQualityMode": "NOT_IMPLEMENTED"}
            # GetCurrentTransportActions
            acts = {"PLAYING": "Pause,Stop,Seek", "PAUSED_PLAYBACK": "Play,Stop,Seek",
                    "STOPPED": "Play,Seek", "TRANSITIONING": "Stop"}.get(self.state_upnp(), "")
            return {"Actions": acts}

    def update(self, c: dict) -> None:
        with self.lock:
            st = c.get("status")
            if st in ("playing", "paused", "stopped", "loading"):
                self.status = st
            for k in ("position", "duration"):
                try:
                    setattr(self, k, max(0.0, float(c.get(k, getattr(self, k)))))
                except (TypeError, ValueError):
                    pass
            try:
                self.volume = max(0, min(100, int(c.get("volume", self.volume))))
            except (TypeError, ValueError):
                pass
            if "mute" in c:
                self.mute = bool(c["mute"])


def fault_xml(code: int, desc: str) -> str:
    return ('<?xml version="1.0"?><s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" '
            's:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/"><s:Body><s:Fault>'
            "<faultcode>s:Client</faultcode><faultstring>UPnPError</faultstring><detail>"
            f'<UPnPError xmlns="urn:schemas-upnp-org:control-1-0"><errorCode>{code}</errorCode>'
            f"<errorDescription>{desc}</errorDescription></UPnPError></detail></s:Fault></s:Body></s:Envelope>")


def http_server(r: Renderer, port: int) -> ThreadingHTTPServer:
    paths = {"/AVTransport/control": AVT, "/RenderingControl/control": RC, "/ConnectionManager/control": CM}
    scpds = {"/AVTransport.xml": AVT, "/RenderingControl.xml": RC, "/ConnectionManager.xml": CM}

    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        server_version = "Linux UPnP/1.0 Shani/1"

        def log_message(self, *_a):
            pass

        def reply(self, code: int, body: str = "", extra: dict | None = None):
            b = body.encode()
            self.send_response(code)
            self.send_header("Content-Type", 'text/xml; charset="utf-8"')
            self.send_header("Content-Length", str(len(b)))
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):
            p = self.path.split("?")[0]
            if p == "/desc.xml":
                self.reply(200, r.description())
            elif p in scpds:
                self.reply(200, scpd(scpds[p]))
            else:
                self.reply(404)

        def do_SUBSCRIBE(self):
            # events are optional for a renderer's control point: it polls when
            # they are not sent. A subscription is accepted, so none of them fails.
            self.reply(200, "", {"SID": f"uuid:{uuid.uuid4()}", "TIMEOUT": "Second-1800"})

        def do_UNSUBSCRIBE(self):
            self.reply(200)

        def do_POST(self):
            service = paths.get(self.path.split("?")[0])
            n = int(self.headers.get("Content-Length", "0") or 0)
            body = self.rfile.read(min(n, 1 << 20))
            if not service:
                self.reply(404)
                return
            sa = self.headers.get("SOAPACTION", "").strip().strip('"')
            if not sa.startswith(service + "#"):
                self.reply(500, fault_xml(401, "Invalid Action"))
                return
            action = sa.split("#", 1)[1]
            try:
                el = next(e for e in ET.fromstring(body).iter() if local(e.tag) == action)
                args = {local(c.tag): (c.text or "") for c in el}
            except (ET.ParseError, StopIteration):
                self.reply(500, fault_xml(402, "Invalid Args"))
                return
            try:
                out = r.act(service, action, args, self.client_address[0])
            except Fault as f:
                self.reply(500, fault_xml(f.code, f.desc))
                return
            self.reply(200, '<?xml version="1.0"?><s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" '
                            's:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/"><s:Body>'
                            f'<u:{action}Response xmlns:u="{service}">'
                            + "".join(f"<{k}>{html.escape(v, quote=False)}</{k}>" for k, v in out.items())
                            + f"</u:{action}Response></s:Body></s:Envelope>")

    httpd = ThreadingHTTPServer(("", port), H)
    httpd.daemon_threads = True
    return httpd


def my_ip(peer: str) -> str:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect((peer, 9))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def ssdp(r: Renderer, hport: int, stop: threading.Event) -> None:
    override = os.environ.get("SHANI_TVRECEIVE_SSDP", "").strip()
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    if hasattr(socket, "SO_REUSEPORT"):
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
    if override:
        host, _, port = override.rpartition(":")
        sock.bind((host or "127.0.0.1", int(port)))
    else:
        sock.bind(("", GROUP[1]))
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP,
                        struct.pack("4s4s", socket.inet_aton(GROUP[0]), socket.inet_aton("0.0.0.0")))
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
    types = ["upnp:rootdevice", r.udn, DEVICE, AVT, RC, CM]
    usn = lambda t: r.udn if t == r.udn else f"{r.udn}::{t}"

    def notify(kind: str) -> None:
        if override:
            return
        ip = my_ip(GROUP[0])
        for t in types:
            msg = (f"NOTIFY * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\nNT: {t}\r\nNTS: ssdp:{kind}\r\nUSN: {usn(t)}\r\n"
                   + (f"CACHE-CONTROL: max-age=1800\r\nLOCATION: http://{ip}:{hport}/desc.xml\r\n"
                      "SERVER: Linux UPnP/1.0 Shani/1\r\n" if kind == "alive" else "") + "\r\n")
            try:
                sock.sendto(msg.encode(), GROUP)
            except OSError:
                pass

    def announce():
        while not stop.wait(0):
            notify("alive")
            if stop.wait(600):
                break

    threading.Thread(target=announce, daemon=True).start()
    sock.settimeout(1.0)
    while not stop.is_set():
        try:
            data, addr = sock.recvfrom(4096)
        except socket.timeout:
            continue
        except OSError:
            break
        text = data.decode("utf-8", "replace")
        if not text.startswith("M-SEARCH"):
            continue
        hdr = {}
        for line in text.split("\r\n")[1:]:
            k, sep, v = line.partition(":")
            if sep:
                hdr[k.strip().lower()] = v.strip()
        st = hdr.get("st", "")
        answer = types if st == "ssdp:all" else [st] if st in types else []
        ip = "127.0.0.1" if override else my_ip(addr[0])
        for t in answer:
            sock.sendto((f"HTTP/1.1 200 OK\r\nCACHE-CONTROL: max-age=1800\r\nEXT:\r\n"
                         f"LOCATION: http://{ip}:{hport}/desc.xml\r\nSERVER: Linux UPnP/1.0 Shani/1\r\n"
                         f"ST: {t}\r\nUSN: {usn(t)}\r\n\r\n").encode(), addr)
    notify("byebye")
    sock.close()


def serve(name: str) -> int:
    r = Renderer(name)
    try:
        httpd = http_server(r, PORT)
    except OSError:
        httpd = http_server(r, 0)
    hport = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    stop = threading.Event()
    try:
        t = threading.Thread(target=ssdp, args=(r, hport, stop), daemon=True)
        t.start()
    except OSError as exc:
        emit({"type": "error", "error": f"cannot listen for phones: {exc}"})
        return 1
    emit({"type": "ready", "port": hport, "name": name})
    for line in sys.stdin:
        try:
            c = json.loads(line)
        except ValueError:
            continue
        if isinstance(c, dict) and c.get("op") == "state":
            r.update(c)
    stop.set()
    t.join(timeout=3)
    httpd.shutdown()
    return 0


def main(argv: list) -> int:
    if len(argv) >= 2 and argv[1] == "serve":
        name = argv[argv.index("--name") + 1] if "--name" in argv else socket.gethostname()
        return serve(name)
    print(__doc__.split("\n\n")[2], file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
