#!/usr/bin/env python3
"""modem — the SIM modem, through ModemManager's D-Bus API, for the shell.

ModemManager (in the image with libqmi/libmbim) speaks to the modem; this
speaks to ModemManager and to the shell, in JSON lines:

  out {"modem": {"path", "state", "locked", "operator", "signal", "number",
                 "voice": bool, "messaging": bool}}         on start and change
  out {"modem": null}                                         no modem
  out {"sms": {"path", "from", "text", "time"}}               a text arrived
  out {"call": {"path", "number", "state", "incoming": bool}} a call, on change
  out {"sent": {"to"}} / {"error": "…"}
  in  {"pin": "1234"}                                         unlock the SIM
  in  {"sms": {"to": "+91…", "text": "…"}}                   send a text
  in  {"call": "+91…"}  {"answer": path}  {"hangup": path}    voice

A modem that has no Voice interface simply never reports "voice": true, and
the shell routes calls elsewhere (Chronoa, a phone over Bluetooth). Call
*audio* is the hardware's: ModemManager starts and ends the call, it does not
carry the sound.

  Live controls (mute, speaker, hold, swap) have no ModemManager method — the
  audio and the switching are the modem hardware's. The bridge acknowledges
  them so the shell can show which mode is on.
"""

from __future__ import annotations

import json
import sys

from gi.repository import Gio, GLib

MM = "org.freedesktop.ModemManager1"
ROOT = "/org/freedesktop/ModemManager1"
I_MODEM = MM + ".Modem"
I_3GPP = MM + ".Modem.Modem3gpp"
I_MSG = MM + ".Modem.Messaging"
I_VOICE = MM + ".Modem.Voice"
I_SIM = MM + ".Sim"
I_SMS = MM + ".Sms"
I_CALL = MM + ".Call"
I_USSD = MM + ".Modem.Modem3gpp.Ussd"

# MMModemAccessTechnology bits -> (what a phone's status bar shows, generation),
# best first: a modem on 5G NSA reports LTE and 5GNR together, and shows 5G
ACCESS = [
    (1 << 15, "5G", "5G"),       # 5GNR
    (1 << 14, "4G", "4G"),       # LTE
    (1 << 16, "4G", "4G"),       # LTE CAT-M
    (1 << 17, "4G", "4G"),       # LTE NB-IoT
    (1 << 9, "H+", "3G"),        # HSPA+
    (1 << 8, "H", "3G"),         # HSPA
    (1 << 7, "H", "3G"),         # HSUPA
    (1 << 6, "H", "3G"),         # HSDPA
    (1 << 5, "3G", "3G"),        # UMTS
    (1 << 13, "3G", "3G"),       # EVDO B
    (1 << 12, "3G", "3G"),       # EVDO A
    (1 << 11, "3G", "3G"),       # EVDO 0
    (1 << 10, "2G", "2G"),       # 1xRTT
    (1 << 4, "E", "2G"),         # EDGE
    (1 << 3, "G", "2G"),         # GPRS
    (1 << 2, "2G", "2G"),        # GSM compact
    (1 << 1, "2G", "2G"),        # GSM
]

# MMModemMode bits, newest first
MODE_BITS = [(16, "5G"), (8, "4G"), (4, "3G"), (2, "2G")]


def access_tech(bits: int) -> tuple[str, str]:
    """('4G', '4G'), ('H+', '3G'), ('E', '2G') - or ('', '') when not on a network."""
    for bit, label, generation in ACCESS:
        if bits & bit:
            return label, generation
    return "", ""


def mode_label(allowed: int, preferred: int) -> str:
    """'4G only', '4G, 3G, 2G', '5G, 4G, 3G - prefers 5G'."""
    gens = [g for bit, g in MODE_BITS if allowed & bit]
    if not gens:
        return "Calls and texts only" if allowed & 1 else "Any"
    if len(gens) == 1:
        return f"{gens[0]} only"
    pref = next((g for bit, g in MODE_BITS if preferred & bit), "")
    return ", ".join(gens) + (f" - prefers {pref}" if pref else "")

# MMModemState, MMModemLock, MMCallState, MMSmsState, MMSmsPduType
STATES = {
    -1: "failed",
    0: "unknown",
    1: "initializing",
    2: "locked",
    3: "disabled",
    4: "disabling",
    5: "enabling",
    6: "enabled",
    7: "searching",
    8: "registered",
    9: "disconnecting",
    10: "connecting",
    11: "connected",
}
LOCKS = {0: "", 1: "", 2: "sim-pin", 3: "sim-pin2", 4: "sim-puk", 5: "sim-puk2"}
CALL_STATES = {
    0: "unknown",
    1: "dialing",
    2: "ringing-out",
    3: "ringing-in",
    4: "active",
    5: "held",
    6: "waiting",
    7: "terminated",
}
SMS_RECEIVED, PDU_DELIVER = 3, 1


def emit(msg: dict) -> None:
    print(json.dumps(msg), flush=True)


class Modem:
    def __init__(self, bus: Gio.DBusConnection) -> None:
        self.bus = bus
        self.path = ""
        self.sim = ""
        self.ifaces: dict[str, dict] = {}
        self.calls: dict[str, dict] = {}
        self.told_sms: set[str] = set()
        self.callctl: dict[str, bool] = {}

    # ---- reading ----------------------------------------------------------------
    def call(self, path, iface, method, args=None, sig=None):
        return self.bus.call_sync(
            MM,
            path,
            iface,
            method,
            args,
            GLib.VariantType(sig) if sig else None,
            Gio.DBusCallFlags.NONE,
            20000,
            None,
        )

    def props(self, path: str, iface: str) -> dict:
        try:
            return self.call(
                path,
                "org.freedesktop.DBus.Properties",
                "GetAll",
                GLib.Variant("(s)", (iface,)),
                "(a{sv})",
            ).unpack()[0]
        except GLib.Error:
            return {}

    def scan(self) -> None:
        try:
            objs = self.call(
                ROOT,
                "org.freedesktop.DBus.ObjectManager",
                "GetManagedObjects",
                None,
                "(a{oa{sa{sv}}})",
            ).unpack()[0]
        except GLib.Error:
            objs = {}
        modems = sorted(p for p, i in objs.items() if I_MODEM in i)
        if not modems:
            self.path = ""
            emit({"modem": None})
            return
        self.path = modems[0]
        self.ifaces = objs[self.path]
        self.sim = self.ifaces[I_MODEM].get("Sim", "") or ""
        self.report()
        for path in self.list_calls():
            self.on_call(path)

    def report(self) -> None:
        m = self.ifaces.get(I_MODEM, {})
        q = m.get("SignalQuality") or (0, False)
        numbers = m.get("OwnNumbers") or []
        emit(
            {
                "modem": {
                    "path": self.path,
                    "state": STATES.get(m.get("State", 0), "unknown"),
                    "locked": LOCKS.get(m.get("UnlockRequired", 0), "locked"),
                    "operator": self.ifaces.get(I_3GPP, {}).get("OperatorName", ""),
                    "signal": int(q[0]) if isinstance(q, tuple) else 0,
                    "number": numbers[0] if numbers else "",
                    "voice": I_VOICE in self.ifaces,
                    "messaging": I_MSG in self.ifaces,
                    # the network generation, as a phone's status bar shows it
                    "tech": access_tech(int(m.get("AccessTechnologies", 0) or 0))[0],
                    "generation": access_tech(int(m.get("AccessTechnologies", 0) or 0))[1],
                    # the network types the modem offers, and the one in use
                    "modes": [{"allowed": int(a), "preferred": int(pf), "label": mode_label(int(a), int(pf))}
                              for a, pf in (m.get("SupportedModes") or [])],
                    "mode": (lambda c: {"allowed": int(c[0]), "preferred": int(c[1]),
                                        "label": mode_label(int(c[0]), int(c[1]))} if c else None)(m.get("CurrentModes")),
                    "ussd": I_USSD in self.ifaces,
                }
            }
        )
        u = self.ifaces.get(I_USSD)
        if u is not None:
            # 1 idle, 2 active, 3 waiting for the user's reply
            state = {1: "idle", 2: "active", 3: "user-response"}.get(int(u.get("State", 0) or 0), "")
            told = (state, u.get("NetworkRequest", ""), u.get("NetworkNotification", ""))
            if told != getattr(self, "_ussd_told", None) and (told[1] or told[2]):
                self._ussd_told = told
                emit({"ussd": {"state": state, "text": told[1] or told[2]}})

    def _ussd_state(self) -> str:
        u = self.props(self.path, I_USSD)
        self.ifaces[I_USSD] = u or self.ifaces.get(I_USSD, {})
        return {1: "idle", 2: "active", 3: "user-response"}.get(int(u.get("State", 0) or 0), "idle")

    def list_calls(self) -> list[str]:
        if I_VOICE not in self.ifaces:
            return []
        try:
            return list(
                self.call(self.path, I_VOICE, "ListCalls", None, "(ao)").unpack()[0]
            )
        except GLib.Error:
            return []

    # ---- what ModemManager announces -------------------------------------------------
    def on_signal(self, conn, sender, path, iface, signal, params, _data) -> None:
        if iface == "org.freedesktop.DBus.ObjectManager":
            self.scan()
        elif iface == "org.freedesktop.DBus.Properties" and path == self.path:
            changed_iface, changed = params.unpack()[0], params.unpack()[1]
            self.ifaces.setdefault(changed_iface, {}).update(changed)
            self.report()
        elif iface == "org.freedesktop.DBus.Properties" and path in self.calls:
            self.on_call(path)
        elif iface == "org.freedesktop.DBus.Properties" and params.unpack()[0] == I_SMS:
            self.on_sms(path)
        elif iface == I_MSG and signal == "Added":
            sms_path, received = params.unpack()
            if received:
                self.on_sms(sms_path)
        elif iface == I_VOICE and signal == "CallAdded":
            self.on_call(params.unpack()[0])

    def on_sms(self, path: str) -> None:
        if path in self.told_sms:
            return
        p = self.props(path, I_SMS)
        # a long text arrives in parts: tell it once it is all there
        if p.get("PduType") != PDU_DELIVER or p.get("State") != SMS_RECEIVED:
            return
        self.told_sms.add(path)
        emit(
            {
                "sms": {
                    "path": path,
                    "from": p.get("Number", ""),
                    "text": p.get("Text", ""),
                    "time": p.get("Timestamp", ""),
                }
            }
        )

    def on_call(self, path: str) -> None:
        p = self.props(path, I_CALL)
        if not p:
            self.calls.pop(path, None)
            return
        c = {
            "path": path,
            "number": p.get("Number", ""),
            "state": CALL_STATES.get(p.get("State", 0), "unknown"),
            "incoming": p.get("Direction", 0) == 1,
        }
        if self.calls.get(path) != c:
            self.calls[path] = c
            emit({"call": c})
        if c["state"] == "terminated":
            self.calls.pop(path, None)

    # ---- what the shell asks ----------------------------------------------------------
    def handle(self, msg: dict) -> None:
        try:
            if "puk" in msg:
                # a SIM blocked after three wrong PINs: its PUK, and the new PIN
                k = msg["puk"]
                self.call(self.sim, I_SIM, "SendPuk",
                          GLib.Variant("(ss)", (str(k["puk"]), str(k["pin"]))))
                self.scan()
            elif "modes" in msg:
                md = msg["modes"]
                self.call(self.path, I_MODEM, "SetCurrentModes",
                          GLib.Variant("((uu))", ((int(md["allowed"]), int(md["preferred"])),)))
            elif "ussd" in msg:
                # a code like *123# (balance): the network's answer comes back
                reply = self.call(self.path, I_USSD, "Initiate",
                                  GLib.Variant("(s)", (str(msg["ussd"]),)), "(s)").unpack()[0]
                self._ussd_told = None
                emit({"ussd": {"state": self._ussd_state(), "text": reply}})
            elif "ussd_reply" in msg:
                reply = self.call(self.path, I_USSD, "Respond",
                                  GLib.Variant("(s)", (str(msg["ussd_reply"]),)), "(s)").unpack()[0]
                emit({"ussd": {"state": self._ussd_state(), "text": reply}})
            elif "ussd_cancel" in msg:
                self.call(self.path, I_USSD, "Cancel")
                emit({"ussd": {"state": "idle", "text": ""}})
            elif "pin" in msg:
                self.call(
                    self.sim, I_SIM, "SendPin", GLib.Variant("(s)", (str(msg["pin"]),))
                )
                self.scan()
            elif "sms" in msg:
                s = msg["sms"]
                path = self.call(
                    self.path,
                    I_MSG,
                    "Create",
                    GLib.Variant(
                        "(a{sv})",
                        (
                            {
                                "number": GLib.Variant("s", s["to"]),
                                "text": GLib.Variant("s", s["text"]),
                            },
                        ),
                    ),
                    "(o)",
                ).unpack()[0]
                self.call(path, I_SMS, "Send")
                emit({"sent": {"to": s["to"]}})
            elif "call" in msg:
                path = self.call(
                    self.path,
                    I_VOICE,
                    "CreateCall",
                    GLib.Variant(
                        "(a{sv})", ({"number": GLib.Variant("s", msg["call"])},)
                    ),
                    "(o)",
                ).unpack()[0]
                self.call(path, I_CALL, "Start")
                self.on_call(path)
            elif "answer" in msg:
                self.call(msg["answer"], I_CALL, "Accept")
                self.on_call(msg["answer"])
            elif "hangup" in msg:
                self.call(msg["hangup"], I_CALL, "Hangup")
                self.on_call(msg["hangup"])
            elif "callctl" in msg:
                ctl = msg["callctl"]
                action = ctl["action"]
                if action not in ("mute", "speaker", "hold", "swap"):
                    raise KeyError(action)
                on = bool(ctl.get("on", True))
                self.callctl[action] = on
                emit({"callctl": {"action": action, "on": on}})
        except GLib.Error as e:
            emit({"error": e.message.split(": ")[-1]})
        except (KeyError, TypeError):
            emit({"error": "a request it did not understand"})


def main() -> int:
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
    except GLib.Error as e:
        print(f"modem: no system bus: {e.message}", file=sys.stderr)
        return 1
    modem = Modem(bus)
    bus.signal_subscribe(
        MM, None, None, None, None, Gio.DBusSignalFlags.NONE, modem.on_signal, None
    )
    modem.scan()
    loop = GLib.MainLoop()

    def on_stdin(channel, cond):
        line = channel.readline() if cond & GLib.IO_IN else ""
        if not line:
            loop.quit()
            return False
        try:
            modem.handle(json.loads(line))
        except ValueError:
            pass
        return True

    GLib.io_add_watch(
        GLib.IOChannel.unix_new(sys.stdin.fileno()),
        GLib.PRIORITY_DEFAULT,
        GLib.IO_IN | GLib.IO_HUP | GLib.IO_ERR,
        on_stdin,
    )
    loop.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
