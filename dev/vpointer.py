#!/usr/bin/env python3
"""A pointer for the nested session, through wlr-virtual-pointer.

The dev session has no real pointer, and ydotool needs the host's uinput
(dev/session.sh), so hover, clicks and the wheel were never tested with real
input: the dock's bottom-edge reveal went unchecked and broke. niri offers
zwlr_virtual_pointer_manager_v1; this speaks the Wayland wire protocol
directly (the image has no wlrctl and no pywayland).

    vpointer.py STEP [STEP ...]
      move X Y             put the pointer at X,Y (layout pixels)
      click [BUTTON]       press and release (left | right | middle), at the pointer
      double [BUTTON]      two clicks inside the double-click interval
      down [BUTTON]        press only            up [BUTTON]    release only
      wheel N              N wheel notches (positive: down / towards you)
      drag X1 Y1 X2 Y2     press at X1,Y1, move there in steps, release at X2,Y2
      wait MS              pause between steps

    vpointer.py move 960 1079 wait 200 move 962 1079
    vpointer.py move 120 24 double

The layout's size comes from niri. The pointer stays where it was put.
A touchpad or a touch screen cannot be made this way (niri offers no virtual
touch or gesture device): those are the settings' and the unit tests' to check.
"""
import json
import os
import socket
import struct
import subprocess
import sys
import time

BUTTONS = {"left": 0x110, "right": 0x111, "middle": 0x112}


def layout_size():
    out = json.loads(subprocess.run(["niri", "msg", "-j", "outputs"], capture_output=True, text=True, check=True).stdout)
    w = h = 0
    for o in out.values():
        lg = o.get("logical") or {}
        w = max(w, lg.get("x", 0) + lg.get("width", 0))
        h = max(h, lg.get("y", 0) + lg.get("height", 0))
    return w or 1920, h or 1080


def fixed(v):
    return int(round(v * 256))


class Wire:
    def __init__(self):
        path = os.path.join(os.environ["XDG_RUNTIME_DIR"], os.environ.get("WAYLAND_DISPLAY", "wayland-0"))
        self.s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.s.connect(path)
        self.next_id = 2
        self.buf = b""

    def new_id(self):
        i = self.next_id
        self.next_id += 1
        return i

    def send(self, obj, opcode, payload=b""):
        self.s.sendall(struct.pack("<II", obj, ((8 + len(payload)) << 16) | opcode) + payload)

    @staticmethod
    def string(t):
        b = t.encode() + b"\0"
        return struct.pack("<I", len(b)) + b + b"\0" * (-len(b) % 4)

    def events(self, until_callback):
        """read events until the wl_callback `until_callback` is done"""
        while True:
            while len(self.buf) >= 8:
                obj, so = struct.unpack("<II", self.buf[:8])
                size = so >> 16
                if len(self.buf) < size:
                    break
                body, self.buf = self.buf[8:size], self.buf[size:]
                if obj == until_callback:
                    return
                if obj == 1 and so & 0xFFFF == 0:     # wl_display.error
                    raise SystemExit("wayland error: %r" % body)
                yield obj, so & 0xFFFF, body
            chunk = self.s.recv(65536)
            if not chunk:
                raise SystemExit("compositor closed the connection")
            self.buf += chunk

    def roundtrip(self):
        cb = self.new_id()
        self.send(1, 0, struct.pack("<I", cb))       # wl_display.sync
        return cb


class Pointer:
    def __init__(self):
        self.w, self.h = layout_size()
        self.c = Wire()
        reg = self.c.new_id()
        self.c.send(1, 1, struct.pack("<I", reg))     # wl_display.get_registry
        manager, self.version = None, 1
        for obj, op, body in self.c.events(self.c.roundtrip()):
            if obj == reg and op == 0:                # wl_registry.global
                name, n = struct.unpack("<II", body[:8])
                iface = body[8:8 + n - 1].decode()
                if iface == "zwlr_virtual_pointer_manager_v1":
                    ver = struct.unpack("<I", body[8 + n + (-n % 4):][:4])[0]
                    self.version = min(ver, 2)
                    manager = self.c.new_id()
                    self.c.send(reg, 0, struct.pack("<I", name) + Wire.string(iface) + struct.pack("<II", self.version, manager))
        if manager is None:
            raise SystemExit("the compositor offers no zwlr_virtual_pointer_manager_v1")
        self.p = self.c.new_id()
        self.c.send(manager, 0, struct.pack("<II", 0, self.p))   # create_virtual_pointer(seat: null)

    @staticmethod
    def ms():
        return int(time.monotonic() * 1000) & 0xFFFFFFFF

    def flush(self):
        self.c.send(self.p, 4)                        # frame
        for _ in self.c.events(self.c.roundtrip()):
            pass

    def move(self, x, y):
        x = max(0, min(int(x), self.w - 1))
        y = max(0, min(int(y), self.h - 1))
        self.c.send(self.p, 1, struct.pack("<IIIII", self.ms(), x, y, self.w, self.h))   # motion_absolute
        self.flush()

    def button(self, name, pressed):
        self.c.send(self.p, 2, struct.pack("<III", self.ms(), BUTTONS[name], 1 if pressed else 0))
        self.flush()

    def click(self, name):
        self.button(name, True)
        time.sleep(0.04)
        self.button(name, False)

    def wheel(self, notches):
        # axis_source + a plain axis event: through niri, axis_discrete lost most
        # notches (3 sent, 1 arrived - measured), while this delivers every one
        if self.version >= 2:
            self.c.send(self.p, 5, struct.pack("<I", 0))  # axis_source: wheel
        # 10 per notch: niri and Qt turn it into angleDelta 120, one notch, as a real
        # wheel's (15 came out as 180 - a notch and a half)
        self.c.send(self.p, 3, struct.pack("<IIi", self.ms(), 0, fixed(10 * notches)))  # axis
        self.flush()

    def close(self):
        self.c.send(self.p, 8)                        # destroy
        for _ in self.c.events(self.c.roundtrip()):
            pass


def main(argv):
    if not argv:
        raise SystemExit(__doc__)
    p = Pointer()
    i = 0

    def take(n):
        nonlocal i
        vals = argv[i:i + n]
        if len(vals) < n:
            raise SystemExit(__doc__)
        i += n
        return vals

    def button_arg():
        nonlocal i
        if i < len(argv) and argv[i] in BUTTONS:
            i += 1
            return argv[i - 1]
        return "left"

    while i < len(argv):
        step = argv[i]
        i += 1
        if step == "move":
            x, y = take(2)
            p.move(float(x), float(y))
        elif step == "click":
            p.click(button_arg())
        elif step == "double":
            b = button_arg()
            p.click(b)
            time.sleep(0.08)
            p.click(b)
        elif step == "down":
            p.button(button_arg(), True)
        elif step == "up":
            p.button(button_arg(), False)
        elif step == "wheel":
            p.wheel(int(take(1)[0]))
        elif step == "drag":
            x1, y1, x2, y2 = (float(v) for v in take(4))
            p.move(x1, y1)
            p.button("left", True)
            for k in range(1, 13):
                p.move(x1 + (x2 - x1) * k / 12, y1 + (y2 - y1) * k / 12)
                time.sleep(0.02)
            p.button("left", False)
        elif step == "wait":
            time.sleep(int(take(1)[0]) / 1000)
        else:
            raise SystemExit("unknown step %r\n%s" % (step, __doc__))
    p.close()


if __name__ == "__main__":
    main(sys.argv[1:])
