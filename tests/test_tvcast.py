"""Play on a TV (bridge/tvcast.py) and receive from a phone (bridge/tvreceive.py),
run for real on loopback: the stand-in TV (dev/fake-dlna-tv.py) refuses what a
real renderer refuses and fetches the file like one; the receiver is driven
with the SOAP a phone's cast button sends."""
from __future__ import annotations

import json
import os
import queue
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CAST = ROOT / "bridge" / "tvcast.py"
RECV = ROOT / "bridge" / "tvreceive.py"
FAKE = ROOT / "dev" / "fake-dlna-tv.py"
AVT = "urn:schemas-upnp-org:service:AVTransport:1"
RC = "urn:schemas-upnp-org:service:RenderingControl:1"


class Lines:
    """A process's JSON stdout lines, read on a thread, waited for by predicate."""

    def __init__(self, proc):
        self.proc, self.q, self.seen = proc, queue.Queue(), []
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        for line in self.proc.stdout:
            try:
                self.q.put(json.loads(line))
            except ValueError:
                pass

    def wait(self, pred, timeout=8.0):
        end = time.monotonic() + timeout
        for m in self.seen:
            if pred(m):
                self.seen.remove(m)
                return m
        while time.monotonic() < end:
            try:
                m = self.q.get(timeout=max(0.05, end - time.monotonic()))
            except queue.Empty:
                break
            if pred(m):
                return m
            self.seen.append(m)
        raise AssertionError(f"timed out; saw {self.seen[-6:]}")

    def send(self, obj):
        self.proc.stdin.write(json.dumps(obj) + "\n")
        self.proc.stdin.flush()


def env(**kw):
    e = dict(os.environ, SHANI_TVCAST_PORT="0", SHANI_TVCAST_MPRIS="0", SHANI_TVRECEIVE_PORT="0",
             XDG_STATE_HOME=kw.pop("state", "/tmp"))
    e.update({k: str(v) for k, v in kw.items()})
    return e


@pytest.fixture
def tv(tmp_path):
    log = tmp_path / "tv.log"
    p = subprocess.Popen([sys.executable, str(FAKE), "--log", str(log)], stdout=subprocess.PIPE, text=True)
    ports = json.loads(p.stdout.readline())
    yield ports, log
    p.kill()
    p.wait()


@pytest.fixture
def media(tmp_path):
    clip = tmp_path / "Holiday clip.mp4"
    clip.write_bytes(os.urandom(200_000))
    text = tmp_path / "notes.txt"
    text.write_text("not a film")
    return clip, text


def actions(log: Path) -> list:
    return [json.loads(l) for l in log.read_text().splitlines()] if log.exists() else []


def caster(ssdp_port, tmp_path):
    p = subprocess.Popen([sys.executable, str(CAST), "serve"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         text=True, env=env(SHANI_TVCAST_SSDP=f"127.0.0.1:{ssdp_port}", state=tmp_path))
    c = Lines(p)
    c.wait(lambda m: m.get("type") == "ready")
    return p, c


def test_discover_names_the_tv(tv, tmp_path):
    ports, _ = tv
    out = subprocess.run([sys.executable, str(CAST), "discover", "--wait", "1"], capture_output=True, text=True,
                         env=env(SHANI_TVCAST_SSDP=f"127.0.0.1:{ports['ssdp']}"), timeout=20)
    r = json.loads(out.stdout)["renderers"]
    assert [x["name"] for x in r] == ["Living room TV"]
    assert r[0]["kind"] == "dlna" and r[0]["id"].startswith("uuid:")


def test_play_reaches_the_tv_and_every_control_lands(tv, media, tmp_path):
    ports, log = tv
    clip, _ = media
    p, c = caster(ports["ssdp"], tmp_path)
    try:
        c.send({"op": "discover"})
        tvid = c.wait(lambda m: m.get("type") == "renderers")["renderers"][0]["id"]
        c.send({"op": "play", "id": tvid, "path": str(clip)})
        st = c.wait(lambda m: m.get("type") == "state" and m["status"] == "playing")
        assert st["title"] == "Holiday clip" and st["name"] == "Living room TV" and st["duration"] == 100
        got = next(a for a in actions(log) if a["action"] == "SetAVTransportURI")
        # the TV really fetched the file: its first bytes, by range, typed as a video
        assert bytes.fromhex(got["head"]) == clip.read_bytes()[:64]
        assert got["status"] == 206 and got["mime"] == "video/mp4" and got["title"] == "Holiday clip"
        c.send({"op": "pause"})
        c.wait(lambda m: m.get("type") == "state" and m["status"] == "paused")
        c.send({"op": "seek", "position": 42})
        c.wait(lambda m: m.get("type") == "state" and m["position"] == 42)
        c.send({"op": "volume", "value": 55})
        c.wait(lambda m: m.get("type") == "state" and m["volume"] == 55)
        c.send({"op": "stop"})
        c.wait(lambda m: m.get("type") == "state" and m["status"] == "idle")
        names = [a["action"] for a in actions(log)]
        for a in ("Play", "Pause", "Seek", "SetVolume", "Stop"):
            assert a in names
        assert next(a for a in actions(log) if a["action"] == "Seek")["Target"] == "0:00:42"
    finally:
        p.kill()


def test_a_text_file_is_refused_before_the_tv_hears_of_it(tv, media, tmp_path):
    ports, log = tv
    _, text = media
    p, c = caster(ports["ssdp"], tmp_path)
    try:
        c.send({"op": "discover"})
        tvid = c.wait(lambda m: m.get("type") == "renderers")["renderers"][0]["id"]
        c.send({"op": "play", "id": tvid, "path": str(text)})
        e = c.wait(lambda m: m.get("type") == "error")
        assert "videos, songs and pictures" in e["error"]
        assert actions(log) == []
    finally:
        p.kill()


def test_a_tv_fault_comes_back_in_plain_words(tv, tmp_path):
    ports, log = tv
    p, c = caster(ports["ssdp"], tmp_path)
    try:
        c.send({"op": "discover"})
        c.wait(lambda m: m.get("type") == "renderers")
        c.send({"op": "pause"})            # nothing playing: no TV chosen yet
        assert "nothing is playing" in c.wait(lambda m: m.get("type") == "error")["error"]
    finally:
        p.kill()


def test_the_file_server_serves_only_the_file_and_honours_ranges(media):
    sys.path.insert(0, str(ROOT / "bridge"))
    import tvcast
    clip, _ = media
    fs = tvcast.FileServer(0)
    url = fs.offer(str(clip), "video/mp4", "127.0.0.1")
    req = urllib.request.Request(url, headers={"Range": "bytes=100-199"})
    with urllib.request.urlopen(req, timeout=4) as r:
        assert r.status == 206 and r.read() == clip.read_bytes()[100:200]
        assert r.headers["Content-Range"] == f"bytes 100-199/{clip.stat().st_size}"
    base = url.rsplit("/", 2)[0]
    for bad in (base + "/wrong/Holiday%20clip.mp4", base + "/" + url.split("/")[3] + "/../notes.txt"):
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(bad, timeout=4)
        assert e.value.code == 404
    fs.httpd.shutdown()


# ---- the receiving side ---------------------------------------------------------
def soap(port, path, service, action, args):
    body = ('<?xml version="1.0"?><s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"><s:Body>'
            f'<u:{action} xmlns:u="{service}">' + "".join(f"<{k}>{v}</{k}>" for k, v in args)
            + f"</u:{action}></s:Body></s:Envelope>")
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", body.encode(),
                                 {"Content-Type": "text/xml", "SOAPACTION": f'"{service}#{action}"'})
    try:
        with urllib.request.urlopen(req, timeout=4) as r:
            return 200, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


@pytest.fixture
def receiver(tmp_path):
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("127.0.0.1", 0))
    sp = s.getsockname()[1]
    s.close()
    p = subprocess.Popen([sys.executable, str(RECV), "serve", "--name", "Study computer"], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, text=True,
                         env=env(SHANI_TVRECEIVE_SSDP=f"127.0.0.1:{sp}", state=tmp_path))
    r = Lines(p)
    ready = r.wait(lambda m: m.get("type") == "ready")
    yield r, ready["port"], sp
    p.kill()
    p.wait()


def test_the_receiver_refuses_what_a_renderer_refuses(receiver):
    r, port, _ = receiver
    avt = "/AVTransport/control"
    code, body = soap(port, avt, AVT, "Play", [("InstanceID", 0), ("Speed", 1)])
    assert code == 500 and "<errorCode>701</errorCode>" in body          # nothing to play yet
    code, body = soap(port, avt, AVT, "SetAVTransportURI", [("InstanceID", 0), ("CurrentURI", "file:///etc/passwd"), ("CurrentURIMetaData", "")])
    assert code == 500 and "<errorCode>716</errorCode>" in body          # only http(s)
    code, body = soap(port, avt, AVT, "Stop", [("InstanceID", 3)])
    assert code == 500 and "<errorCode>718</errorCode>" in body
    code, body = soap(port, "/RenderingControl/control", RC, "SetVolume", [("InstanceID", 0), ("Channel", "Master"), ("DesiredVolume", 140)])
    assert code == 500 and "<errorCode>402</errorCode>" in body
    with pytest.raises(AssertionError):
        r.wait(lambda m: m.get("type") in ("open", "play", "volume"), timeout=0.8)


def test_the_receiver_publishes_its_services(receiver):
    _, port, _ = receiver
    with urllib.request.urlopen(f"http://127.0.0.1:{port}/desc.xml", timeout=4) as d:
        desc = d.read().decode()
    assert "<friendlyName>Study computer</friendlyName>" in desc and "MediaRenderer:1" in desc
    with urllib.request.urlopen(f"http://127.0.0.1:{port}/AVTransport.xml", timeout=4) as s:
        assert "<name>SetAVTransportURI</name>" in s.read().decode()
    code, body = soap(port, "/ConnectionManager/control", "urn:schemas-upnp-org:service:ConnectionManager:1", "GetProtocolInfo", [])
    assert code == 200 and "http-get:*:video/mp4:*" in body


def test_tvcast_plays_on_the_receiver(receiver, media, tmp_path):
    """The two halves together: this computer's Play on TV casting to another's receiver."""
    r, _, sp = receiver
    clip, _ = media
    p, c = caster(sp, tmp_path)
    try:
        c.send({"op": "discover"})
        found = c.wait(lambda m: m.get("type") == "renderers")["renderers"]
        assert [x["name"] for x in found] == ["Study computer"]
        c.send({"op": "play", "id": found[0]["id"], "path": str(clip)})
        opened = r.wait(lambda m: m.get("type") == "open")
        assert opened["title"] == "Holiday clip" and opened["mime"] == "video/mp4"
        with urllib.request.urlopen(opened["uri"], timeout=4) as f:      # what the Media Player will fetch
            assert f.read() == clip.read_bytes()
        r.wait(lambda m: m.get("type") == "play")
        # the Media Player says where it is; the phone (here: tvcast) sees it
        r.send({"op": "state", "status": "playing", "position": 12, "duration": 300, "volume": 70})
        st = c.wait(lambda m: m.get("type") == "state" and m["status"] == "playing" and m["position"] >= 12)
        assert st["duration"] == 300 and st["volume"] == 70
        c.send({"op": "pause"})
        r.wait(lambda m: m.get("type") == "pause")
        c.send({"op": "seek", "position": 90})
        assert r.wait(lambda m: m.get("type") == "seek")["position"] == 90
        c.send({"op": "volume", "value": 20})
        assert r.wait(lambda m: m.get("type") == "volume")["value"] == 20
        c.send({"op": "stop"})
        r.wait(lambda m: m.get("type") == "stop")
    finally:
        p.kill()


# ---- Chromecast ------------------------------------------------------------------
FAKECAST = ROOT / "dev" / "fake-chromecast.py"


@pytest.fixture
def chromecast(tmp_path):
    log = tmp_path / "cast.log"
    p = subprocess.Popen([sys.executable, str(FAKECAST), "--log", str(log)], stdout=subprocess.PIPE, text=True)
    ports = json.loads(p.stdout.readline())
    yield ports, log
    p.kill()
    p.wait()


def both(tv_ports, cast_ports, tmp_path):
    p = subprocess.Popen([sys.executable, str(CAST), "serve"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
                         env=env(SHANI_TVCAST_SSDP=f"127.0.0.1:{tv_ports['ssdp']}",
                                 SHANI_TVCAST_MDNS=f"127.0.0.1:{cast_ports['mdns']}", state=tmp_path))
    c = Lines(p)
    c.wait(lambda m: m.get("type") == "ready")
    return p, c


def test_discover_finds_a_dlna_tv_and_a_chromecast_together(tv, chromecast, tmp_path):
    p, c = both(tv[0], chromecast[0], tmp_path)
    try:
        c.send({"op": "discover"})
        r = c.wait(lambda m: m.get("type") == "renderers")["renderers"]
        assert sorted((x["name"], x["kind"]) for x in r) == [("Bedroom TV", "chromecast"), ("Living room TV", "dlna")]
    finally:
        p.kill()


def test_both_kinds_are_found_every_time(tv, chromecast, tmp_path):
    """One socket for both searches: two on one port split the answers, and
    a search missed a TV at random."""
    p, c = both(tv[0], chromecast[0], tmp_path)
    try:
        for _ in range(5):
            c.send({"op": "discover"})
            r = c.wait(lambda m: m.get("type") == "renderers")["renderers"]
            assert sorted(x["kind"] for x in r) == ["chromecast", "dlna"], r
    finally:
        p.kill()


def test_a_chromecast_plays_the_file_and_takes_every_control(tv, chromecast, media, tmp_path):
    (cports, log), (clip, text) = chromecast, media
    p, c = both(tv[0], cports, tmp_path)
    try:
        c.send({"op": "discover"})
        cc = next(x for x in c.wait(lambda m: m.get("type") == "renderers")["renderers"] if x["kind"] == "chromecast")
        c.send({"op": "play", "id": cc["id"], "path": str(clip)})
        st = c.wait(lambda m: m.get("type") == "state" and m["status"] == "playing", timeout=15)
        assert st["kind"] == "chromecast" and st["name"] == "Bedroom TV" and st["duration"] == 120
        load = next(json.loads(l) for l in log.read_text().splitlines() if '"LOAD"' in l)
        assert bytes.fromhex(load["head"]) == clip.read_bytes()[:64]
        assert load["contentType"] == "video/mp4" and load["title"] == "Holiday clip" and load["status"] == 206
        c.send({"op": "pause"})
        c.wait(lambda m: m.get("type") == "state" and m["status"] == "paused")
        c.send({"op": "seek", "position": 30})
        c.wait(lambda m: m.get("type") == "state" and m["position"] == 30)
        c.send({"op": "volume", "value": 65})
        c.wait(lambda m: m.get("type") == "state" and m["volume"] == 65)
        c.send({"op": "resume"})
        c.wait(lambda m: m.get("type") == "state" and m["status"] == "playing")
        c.send({"op": "stop"})
        c.wait(lambda m: m.get("type") == "state" and m["status"] == "idle")
        cmds = [json.loads(l)["cmd"] for l in log.read_text().splitlines()]
        assert cmds[:2] == ["LAUNCH", "LOAD"]
        for k in ("PAUSE", "SEEK", "SET_VOLUME", "PLAY", "STOP"):
            assert k in cmds
        assert not any("failed" in json.loads(l) or "ignored" in json.loads(l) for l in log.read_text().splitlines())
    finally:
        p.kill()


def test_cast_frames_round_trip():
    sys.path.insert(0, str(ROOT / "bridge"))
    import tvcast
    f = tvcast.cast_frame("sender-0", "receiver-0", tvcast.NS_RECV, {"type": "LAUNCH", "appId": "CC1AD845"})
    m = tvcast.cast_parse(f[4:])
    assert (m["src"], m["dst"], m["ns"]) == ("sender-0", "receiver-0", tvcast.NS_RECV)
    assert json.loads(m["payload"]) == {"type": "LAUNCH", "appId": "CC1AD845"}
