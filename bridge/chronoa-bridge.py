#!/usr/bin/env python3
"""shani-chronoa-shell-bridge — the D-Bus face of the shell.

Chronoa already knows how to talk to a Linux shell. It calls:

  org.shani.Chronoa.Mascot   Status(title, detail), Show(visible), Art(path),
                             Rect()/Notch(), PanelHeight(), Pointer(), Scale()
  org.shani.Chronoa.Windows  Cue(text, hold)      -- the tool-call pill

and accepts text through:

  dev.shani.chronoa.Gateways  Submit(gateway, text) -> reply   (ask-only)

Quickshell cannot export D-Bus objects, so this process owns those names and
bridges them to the shell over a unix socket (one JSON object per line).

The shell -> bridge side also carries the turn stream Chronoa now implements
(`dev.shani.chronoa.Agent`, owned by `shani-chronoa.agent_service`):
Turn(text) -> id, Approve(id, decision), Cancel(id), Event(json) signal, plus
Inventory(section) -> json for read-only shell panels. An enabled Shell request
can activate the Agent. If only the legacy gateway exists, the bridge reports
that the reply will appear in the desktop app.
"""

from __future__ import annotations

import json
import re
import os
import socket
import socketserver
import sys

# the phone package (paths.migrate_old_state) is chrono-services'
sys.path.insert(1, os.environ.get("CHRONO_SERVICES_LIB", "/usr/lib/chrono-services"))
import threading

import gi

gi.require_version("Gio", "2.0")
gi.require_version("GLib", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

from agent_contract import BUS_NAME as AGENT_NAME  # noqa: E402
from agent_contract import IFACE as AGENT_IFACE  # noqa: E402
from agent_contract import PATH as AGENT_PATH  # noqa: E402
from logind import Logind  # noqa: E402
from screensaver import ScreenSaver  # noqa: E402
from turn_filter import TurnFilter  # noqa: E402

SOCK = os.environ.get("SHANI_CHRONOA_SOCK") or os.path.join(
    os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}",
    "shani-chronoa.sock",
)

MASCOT_NAME = "org.shani.Chronoa.Mascot"
MASCOT_PATH = "/org/shani/Chronoa/Mascot"
MASCOT_IFACE = "org.shani.Chronoa.Mascot"

WINDOWS_NAME = "org.shani.Chronoa.Windows"
WINDOWS_PATH = "/org/shani/Chronoa/Windows"
WINDOWS_IFACE = "org.shani.Chronoa.Windows"

GATEWAY_NAME = "dev.shani.chronoa.Gateways"
GATEWAY_PATH = "/dev/shani/chronoa/Gateways"
GATEWAY_IFACE = "dev.shani.chronoa.Gateways"

APP_NAME = "dev.shani.chronoa"
APP_PATH = "/dev/shani/chronoa"

MASCOT_XML = """
<node>
  <interface name="org.shani.Chronoa.Mascot">
    <method name="Art">
      <arg type="s" name="path" direction="in"/>
      <arg type="b" name="loaded" direction="out"/>
    </method>
    <method name="Status">
      <arg type="s" name="title" direction="in"/>
      <arg type="s" name="detail" direction="in"/>
    </method>
    <method name="Rect">
      <arg type="i" name="x" direction="out"/>
      <arg type="i" name="y" direction="out"/>
      <arg type="i" name="w" direction="out"/>
      <arg type="i" name="h" direction="out"/>
    </method>
    <method name="Notch">
      <arg type="i" name="x" direction="out"/>
      <arg type="i" name="y" direction="out"/>
      <arg type="i" name="w" direction="out"/>
      <arg type="i" name="h" direction="out"/>
    </method>
    <method name="PanelHeight"><arg type="i" name="height" direction="out"/></method>
    <method name="Pointer">
      <arg type="i" name="x" direction="out"/>
      <arg type="i" name="y" direction="out"/>
    </method>
    <method name="Show"><arg type="b" name="visible" direction="in"/></method>
    <method name="Scale"><arg type="i" name="factor" direction="in"/></method>
    <method name="Host"><arg type="s" name="presentation" direction="out"/></method>
  </interface>
</node>
"""

WINDOWS_XML = """
<node>
  <interface name="org.shani.Chronoa.Windows">
    <method name="Cue">
      <arg type="s" name="text" direction="in"/>
      <arg type="b" name="hold" direction="in"/>
    </method>
  </interface>
</node>
"""

clients: set = set()
clients_lock = threading.Lock()
conn_holder: dict = {}
state_holder: dict = {}
# Reported by the shell ("geometry" op); zero until it has drawn the Island.
geometry: dict = {"mascot": (0, 0, 0, 0), "island": (0, 0, 0, 0), "panel": 48}
turn_filter = TurnFilter()
turn_lock = threading.Lock()
active_turn = ""
agent_generation = 0
logind = Logind(lambda obj: broadcast(obj))
# apps asking to keep the screen awake (org.freedesktop.ScreenSaver)
screensaver = ScreenSaver(lambda obj: broadcast(obj))


def broadcast(obj: dict) -> None:
    line = (json.dumps(obj, ensure_ascii=False) + "\n").encode()
    with clients_lock:
        dead = []
        for wfile in clients:
            try:
                wfile.write(line)
                wfile.flush()
            except Exception:
                dead.append(wfile)
        for wfile in dead:
            clients.discard(wfile)


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        with clients_lock:
            clients.add(self.wfile)
        broadcast(
            {
                "type": "hello",
                "state": state_holder.get("state", "idle"),
                "title": state_holder.get("title", "Ready when you are"),
                "detail": state_holder.get("detail", ""),
                "visible": state_holder.get("visible", True),
                "art": state_holder.get("art", ""),
                "scale": state_holder.get("scale", 1),
            }
        )
        screensaver.announce()  # what keeps the screen awake, for a shell (re)connecting
        try:
            for raw in self.rfile:
                raw = raw.strip()
                if not raw:
                    continue
                try:
                    msg = json.loads(raw)
                except Exception:
                    continue
                threading.Thread(
                    target=handle_request, args=(msg,), daemon=True
                ).start()
        except Exception:
            pass
        finally:
            with clients_lock:
                clients.discard(self.wfile)


class Server(socketserver.ThreadingUnixStreamServer):
    daemon_threads = True


def bus():
    return conn_holder["conn"]


def call(bus_name, path, iface, method, params, timeout=8000, *, activate=False):
    return bus().call_sync(
        bus_name,
        path,
        iface,
        method,
        params,
        None,
        Gio.DBusCallFlags.NONE if activate else Gio.DBusCallFlags.NO_AUTO_START,
        timeout,
        None,
    )


def has_owner(name: str) -> bool:
    try:
        r = bus().call_sync(
            "org.freedesktop.DBus",
            "/org/freedesktop/DBus",
            "org.freedesktop.DBus",
            "NameHasOwner",
            GLib.Variant("(s)", (name,)),
            None,
            Gio.DBusCallFlags.NONE,
            1000,
            None,
        )
        return bool(r.unpack()[0])
    except Exception:
        return False


def short_error(exc: Exception) -> str:
    """GLib's "GDBus.Error:name: message (36)" cut down to what a person reads."""
    msg = str(exc)
    if "GDBus.Error" in msg:
        msg = re.sub(r"\s*\(\d+\)$", "", msg.split(": ", 1)[-1])
    return msg


def inventory_limit(value) -> int:
    """A panel is a summary, never an unbounded dump of an engine store."""
    try:
        return max(1, min(int(value), 100))
    except (TypeError, ValueError, OverflowError):
        return 100


# ---- shell -> Chronoa ----------------------------------------------------


def handle_request(msg: dict) -> None:
    op = msg.get("op")
    if op == "ask":
        ask(msg.get("text", ""), enabled=msg.get("enabled", True) is True)
    elif op == "cancel":
        cancel(msg.get("id", ""))
    elif op == "action":
        action(msg.get("name", ""))
    elif op == "approve":
        approve(msg.get("id", ""), msg.get("decision", "deny"))
    elif op == "ping":
        broadcast({"type": "pong"})
    elif op == "geometry":
        # Where the shell draws the companion, in logical pixels: Chronoa aims
        # the mascot's gaze from Rect() and sizes nothing else from it.
        for key in ("mascot", "island"):
            if isinstance(msg.get(key), list) and len(msg[key]) == 4:
                geometry[key] = tuple(int(v) for v in msg[key])
        if isinstance(msg.get("panel"), (int, float)):
            geometry["panel"] = int(msg["panel"])
    elif op == "locked":
        logind.locked(bool(msg.get("locked")))
        screensaver.locked(bool(msg.get("locked")))
    elif op == "findfiles":
        # the person's files by meaning (Agent.FindFiles, Chronoa's file index)
        threading.Thread(
            target=find_files,
            args=(msg.get("id", ""), msg.get("query", "")),
            daemon=True,
        ).start()
    elif op == "write":
        # text in, text out (Agent.Write): on its own thread, as the model may
        # take a while and the bridge must keep answering meanwhile
        threading.Thread(
            target=write,
            args=(msg.get("id", ""), msg.get("instruction", ""), msg.get("text", "")),
            daemon=True,
        ).start()
    elif op == "inventory":
        # read-only facts for one shell panel, ID-correlated like write/findfiles
        threading.Thread(
            target=inventory,
            args=(
                msg.get("id", ""),
                msg.get("section", ""),
                msg.get("limit", 100),
            ),
            daemon=True,
        ).start()
    elif op == "settings-set":
        # the engine owns its settings; a key write needs confirm=True
        threading.Thread(
            target=settings_set,
            args=(
                msg.get("id", ""),
                msg.get("name", ""),
                msg.get("value", ""),
                bool(msg.get("confirm")),
            ),
            daemon=True,
        ).start()
    elif op == "settings-list":
        threading.Thread(
            target=settings_call,
            args=(msg.get("id", ""), "list", "SettingsList", None, {}),
            daemon=True,
        ).start()
    elif op == "settings-get":
        threading.Thread(
            target=settings_call,
            args=(
                msg.get("id", ""),
                "get",
                "SettingsGet",
                GLib.Variant("(s)", (str(msg.get("name", "")),)),
                {"name": str(msg.get("name", ""))},
            ),
            daemon=True,
        ).start()
    elif op == "settings-preset":
        threading.Thread(
            target=settings_call,
            args=(
                msg.get("id", ""),
                "preset",
                "SettingsPreset",
                GLib.Variant(
                    "(sb)", (str(msg.get("name", "")), bool(msg.get("confirm")))
                ),
                {"name": str(msg.get("name", ""))},
            ),
            daemon=True,
        ).start()
    elif op == "release-sleep":
        # "lock before suspend" is off: let sleep go without a lock
        logind.release_sleep()


def ask(text: str, *, enabled: bool) -> None:
    global active_turn
    text = (text or "").strip()
    if not text:
        return
    if not enabled:
        broadcast({"type": "error", "text": "Turn on the Chronoa engine in Settings to use the assistant."})
        return
    with turn_lock:
        generation = agent_generation
    broadcast({"type": "event", "event": "thinking", "text": ""})
    try:
        # The Agent service file lets the bus start it on the first explicit ask.
        # All passive bridge queries continue to use NO_AUTO_START.
        r = call(
            AGENT_NAME, AGENT_PATH, AGENT_IFACE, "Turn",
            GLib.Variant("(s)", (text,)), timeout=30000, activate=True,
        )
        turn_id = r.unpack()[0]
    except GLib.Error as exc:
        remote = Gio.DBusError.get_remote_error(exc) or ""
        if remote == "org.freedesktop.DBus.Error.ServiceUnknown" and has_owner(GATEWAY_NAME):
            try:
                call(
                    GATEWAY_NAME, GATEWAY_PATH, GATEWAY_IFACE, "Submit",
                    GLib.Variant("(ss)", ("shell", text)), timeout=120000,
                )
            except GLib.Error as gateway_error:
                broadcast({"type": "error", "text": short_error(gateway_error)})
            else:
                broadcast({"type": "notice", "text": "Chronoa will reply in its own window."})
                broadcast({"type": "event", "event": "done", "text": ""})
            return
        message = (
            "Chronoa is already answering another request."
            if remote.endswith(".Busy") else short_error(exc)
        )
        broadcast({"type": "error", "text": message})
        return
    with turn_lock:
        if generation != agent_generation:
            broadcast({"type": "error", "text": "The Chronoa engine restarted. Send your message again."})
            return
        active_turn = turn_id
        broadcast({"type": "turn", "id": turn_id})
        # Flush early events before forwarding any later events from GLib.
        for ev in turn_filter.take(turn_id):
            forward_event(ev)


def cancel(turn_id: str) -> None:
    with turn_lock:
        if not turn_id or turn_id != active_turn:
            return
    try:
        call(AGENT_NAME, AGENT_PATH, AGENT_IFACE, "Cancel", GLib.Variant("(s)", (turn_id,)))
    except GLib.Error as exc:
        broadcast({"type": "cancel-error", "id": turn_id, "text": short_error(exc)})


def write(req_id: str, instruction: str, text: str) -> None:
    """Agent.Write for the shell's writing tools, replies and naming; the answer
    (or why there is none) goes back as {"type": "written", "id", "text"|"error"}."""
    if not has_owner(AGENT_NAME):
        broadcast({"type": "written", "id": req_id, "error": "Chronoa is not running"})
        return
    try:
        r = call(
            AGENT_NAME,
            AGENT_PATH,
            AGENT_IFACE,
            "Write",
            GLib.Variant("(ss)", (instruction, text)),
            timeout=200000,
        )
        broadcast({"type": "written", "id": req_id, "text": r.unpack()[0]})
    except Exception as exc:
        broadcast({"type": "written", "id": req_id, "error": short_error(exc)})


def inventory(req_id: str, section: str, limit=100) -> None:
    """Agent.Inventory: one bounded section of read-only facts for a panel.

    The engine owns the section names and the JSON shape; the bridge owns the
    ID correlation and the cap, so a shell cannot ask for an unbounded dump.
    No Agent on the bus is a plain message, never a traceback.
    """
    section = str(section or "")
    cap = inventory_limit(limit)
    if not has_owner(AGENT_NAME):
        broadcast(
            {
                "type": "inventory",
                "id": req_id,
                "section": section,
                "error": "Chronoa is not running",
                "items": [],
            }
        )
        return
    try:
        r = call(
            AGENT_NAME,
            AGENT_PATH,
            AGENT_IFACE,
            "Inventory",
            GLib.Variant("(s)", (section,)),
            timeout=8000,
        )
        data = json.loads(r.unpack()[0])
        if not isinstance(data, dict):
            raise ValueError("Inventory did not return a JSON object")
        reply = {
            "type": "inventory",
            "id": req_id,
            "section": data.get("section", section),
        }
        if data.get("error"):
            reply["error"] = str(data["error"])
            reply["items"] = []
            if "allowed" in data:
                reply["allowed"] = data["allowed"]
        else:
            items = data.get("items", [])
            reply["items"] = items[:cap] if isinstance(items, list) else items
        broadcast(reply)
    except Exception as exc:
        broadcast(
            {
                "type": "inventory",
                "id": req_id,
                "section": section,
                "error": short_error(exc),
                "items": [],
            }
        )


def find_files(req_id: str, query: str) -> None:
    """Agent.FindFiles for the launcher; {"type": "found", "id", "hits", "how", "indexing"}."""
    if not has_owner(AGENT_NAME):
        broadcast(
            {
                "type": "found",
                "id": req_id,
                "hits": [],
                "how": "",
                "error": "Chronoa is not running",
            }
        )
        return
    try:
        r = call(
            AGENT_NAME,
            AGENT_PATH,
            AGENT_IFACE,
            "FindFiles",
            GLib.Variant("(si)", (query, 8)),
            timeout=20000,
        )
        data = json.loads(r.unpack()[0])
        broadcast(dict(data, type="found", id=req_id))
    except Exception as exc:
        broadcast(
            {"type": "found", "id": req_id, "hits": [], "how": "", "error": str(exc)}
        )


def settings_call(req_id: str, op: str, method: str, variant, extra: dict) -> None:
    """Agent.SettingsList/Get/Preset: one ID-correlated reply for the page.

    The engine owns the rows and the consent rules; the bridge owns only the
    correlation and turns a missing engine into a plain message.
    """
    if not has_owner(AGENT_NAME):
        reply = {"type": "settings", "op": op, "id": req_id}
        reply.update(extra)
        reply["error"] = "Chronoa is not running"
        broadcast(reply)
        return
    try:
        r = call(AGENT_NAME, AGENT_PATH, AGENT_IFACE, method, variant, timeout=8000)
        data = json.loads(r.unpack()[0])
        reply = {"type": "settings", "op": op, "id": req_id}
        reply.update(extra)
        if isinstance(data, dict) and data.get("error"):
            reply["error"] = str(data["error"])
        else:
            reply["data"] = data
        broadcast(reply)
    except Exception as exc:
        reply = {"type": "settings", "op": op, "id": req_id}
        reply.update(extra)
        reply["error"] = short_error(exc)
        broadcast(reply)


def settings_set(req_id: str, name: str, value, confirm: bool) -> None:
    """Agent.SettingsSet: the engine writes its own keyring, never the shell.

    Secrets and consent switches that turn on need confirm=True. The reply is
    ID-correlated so the caller can show a refusal instead of silently losing it.
    No Agent on the bus is a plain message, never a traceback.
    """
    name = str(name or "")
    if not has_owner(AGENT_NAME):
        broadcast(
            {
                "type": "settings",
                "op": "set",
                "id": req_id,
                "name": name,
                "error": "Chronoa is not running",
            }
        )
        return
    try:
        r = call(
            AGENT_NAME,
            AGENT_PATH,
            AGENT_IFACE,
            "SettingsSet",
            GLib.Variant("(ssb)", (name, str(value), bool(confirm))),
            timeout=8000,
        )
        data = json.loads(r.unpack()[0])
        reply = {"type": "settings", "op": "set", "id": req_id}
        reply.update(data)
        broadcast(reply)
    except Exception as exc:
        broadcast(
            {
                "type": "settings",
                "op": "set",
                "id": req_id,
                "name": name,
                "error": short_error(exc),
            }
        )


def action(name: str) -> None:
    if not name:
        return
    try:
        if name.startswith("page:"):
            call(
                APP_NAME,
                APP_PATH,
                "dev.shani.chronoa",
                "show-page",
                GLib.Variant("(s)", (name[5:],)),
                timeout=4000,
            )
        else:
            # org.freedesktop.Application.ActivateAction
            bus().call_sync(
                APP_NAME,
                APP_PATH,
                "org.freedesktop.Application",
                "ActivateAction",
                GLib.Variant("(sava{sv})", (name, [], {})),
                None,
                Gio.DBusCallFlags.NO_AUTO_START,
                4000,
                None,
            )
        broadcast(
            {"type": "notice", "text": f"asked Chronoa to {name.replace('-', ' ')}"}
        )
    except Exception as exc:
        broadcast({"type": "error", "text": f"action {name} failed: {exc}"})


def approve(turn_id: str, decision: str) -> None:
    if not turn_id:
        broadcast({"type": "error", "text": "approval had no turn id"})
        return
    try:
        r = call(
            AGENT_NAME,
            AGENT_PATH,
            AGENT_IFACE,
            "Approve",
            GLib.Variant("(ss)", (turn_id, decision)),
            timeout=4000,
        )
        accepted = bool(r.unpack()[0]) if r is not None else False
        if not accepted:
            # The card was answered after its wait had already ended (timeout,
            # or a newer question for the same turn). Saying so is better than
            # letting the panel show a decision that reached nothing.
            broadcast({"type": "event", "event": "approval_closed", "id": turn_id})
            broadcast(
                {
                    "type": "notice",
                    "text": "That approval had already expired, so nothing changed.",
                }
            )
    except Exception as exc:
        broadcast({"type": "error", "text": f"approval failed: {exc}"})


# ---- Chronoa -> shell ----------------------------------------------------


def on_mascot_call(connection, sender, path, iface, method, params, invocation):
    if method == "Status":
        title, detail = params.unpack()
        state = "idle"
        low = (title or "").lower()
        # Chronoa's notch titles are "Working on it" / "One moment" rather
        # than the word "thinking", so map them explicitly before substring
        # matching - otherwise the shell never shows the thinking state.
        if "working on it" in low or "one moment" in low:
            state = "thinking"
        else:
            for probe in ("listening", "thinking", "speaking", "working"):
                if probe in low:
                    state = probe
        state_holder.update(state=state, title=title, detail=detail)
        broadcast({"type": "state", "state": state, "title": title, "detail": detail})
        invocation.return_value(None)
    elif method == "Show":
        visible = params.unpack()[0]
        state_holder["visible"] = bool(visible)
        broadcast({"type": "mascot", "visible": bool(visible)})
        invocation.return_value(None)
    elif method == "Art":
        # Chronoa writes each frame atomically (tmp + rename) and asks us to
        # load it. "Loaded" must be the truth: on False it hides the companion
        # rather than leave a stale frame looking live.
        path = params.unpack()[0]
        ok = os.path.isfile(path) and os.access(path, os.R_OK)
        if ok:
            state_holder["art"] = path
            state_holder["rev"] = state_holder.get("rev", 0) + 1
            broadcast({"type": "art", "path": path, "rev": state_holder["rev"]})
        invocation.return_value(GLib.Variant("(b)", (ok,)))
    elif method == "Rect":
        invocation.return_value(GLib.Variant("(iiii)", geometry["mascot"]))
    elif method == "Notch":
        invocation.return_value(GLib.Variant("(iiii)", geometry["island"]))
    elif method == "PanelHeight":
        invocation.return_value(GLib.Variant("(i)", (geometry["panel"],)))
    elif method == "Pointer":
        invocation.return_value(GLib.Variant("(ii)", (0, 0)))
    elif method == "Scale":
        state_holder["scale"] = int(params.unpack()[0])
        broadcast({"type": "scale", "factor": state_holder["scale"]})
        invocation.return_value(None)
    elif method == "Host":
        # The shell draws the companion itself (the Island in its bar);
        # Chronoa's mascot.create() gives a host the strip surface.
        invocation.return_value(GLib.Variant("(s)", ("island",)))
    else:
        invocation.return_dbus_error("org.shani.Chronoa.Error.Unknown", method)


def on_windows_call(connection, sender, path, iface, method, params, invocation):
    if method == "Cue":
        text, hold = params.unpack()
        broadcast({"type": "cue", "text": text, "hold": bool(hold)})
        invocation.return_value(None)
    else:
        invocation.return_dbus_error("org.shani.Chronoa.Error.Unknown", method)


def on_agent_event(connection, sender, path, iface, signal, params):
    payload = params.unpack()[0]
    try:
        ev = json.loads(payload)
    except Exception:
        return
    if not isinstance(ev, dict):
        return
    # Every client on the bus sees every turn. Only render ours.
    with turn_lock:
        if turn_filter.see(ev):
            forward_event(ev)


def on_agent_owner_changed(connection, sender, path, iface, signal, params):
    global active_turn, agent_generation, turn_filter
    _, old_owner, _ = params.unpack()
    if not old_owner:
        return
    with turn_lock:
        agent_generation += 1
        turn_filter = TurnFilter()
        if active_turn:
            broadcast({"type": "interrupted", "id": active_turn})
            active_turn = ""


def forward_event(ev: dict) -> None:
    global active_turn
    if ev.get("event") == "done" and ev.get("turn") == active_turn:
        active_turn = ""
    if ev.get("event") == "reply":
        # Replies arrive in chunks and are appended to one bubble; say so
        # instead of making the panel guess from an empty previous chunk.
        broadcast(
            {
                "type": "event",
                "event": "reply",
                "turn": ev.get("turn"),
                "text": ev.get("text", ""),
                "append": True,
            }
        )
    else:
        ev = dict(ev)
        ev["type"] = "event"
        broadcast(ev)


def own(name, on_acquired):
    Gio.bus_own_name(
        Gio.BusType.SESSION, name, Gio.BusNameOwnerFlags.NONE, on_acquired, None, None
    )


def main() -> int:
    from phone.paths import migrate_old_state

    migrate_old_state()  # one-time, quiet move of earlier phone data
    for path in (SOCK,):
        try:
            os.unlink(path)
        except FileNotFoundError:
            pass

    main_loop = GLib.MainLoop()

    connection = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    conn_holder["conn"] = connection

    # Only open the socket once D-Bus is ready: a client that connects on the
    # first millisecond must not find has_owner() without a connection.
    server = Server(SOCK, Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    os.chmod(SOCK, 0o600)

    connection.register_object(
        MASCOT_PATH,
        Gio.DBusNodeInfo.new_for_xml(MASCOT_XML).interfaces[0],
        on_mascot_call,
        None,
        None,
    )
    connection.register_object(
        WINDOWS_PATH,
        Gio.DBusNodeInfo.new_for_xml(WINDOWS_XML).interfaces[0],
        on_windows_call,
        None,
        None,
    )
    connection.signal_subscribe(
        AGENT_NAME,
        AGENT_IFACE,
        "Event",
        AGENT_PATH,
        None,
        Gio.DBusSignalFlags.NONE,
        on_agent_event,
    )

    connection.signal_subscribe(
        "org.freedesktop.DBus", "org.freedesktop.DBus", "NameOwnerChanged",
        "/org/freedesktop/DBus", AGENT_NAME, Gio.DBusSignalFlags.NONE,
        on_agent_owner_changed,
    )

    # One connection owns both names: a client calling Windows must land on the
    # same connection the object is registered on.
    Gio.bus_own_name_on_connection(
        connection, MASCOT_NAME, Gio.BusNameOwnerFlags.NONE, None, None
    )
    Gio.bus_own_name_on_connection(
        connection, WINDOWS_NAME, Gio.BusNameOwnerFlags.NONE, None, None
    )
    logind.start()
    screensaver.start(connection)
    print(f"bridge up: {SOCK}", flush=True)
    main_loop.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
