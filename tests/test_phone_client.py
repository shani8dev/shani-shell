"""The shell is a client of chrono-services' phone service (dev.shani.Phone).

Every phone bus name, object path and interface the shell's QML, bridges and
dev harness use must be one the service really has, and the shell ships the
frontend config that makes the service ring on the shell's card.
"""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SERVICE = ROOT.parent / "chrono-services" / "phone" / "service.py"
CONF = ROOT / "data" / "chrono-phone" / "50-shell.conf"


def _uses():
    names = set()
    for base in ("shani", "bridge", "dev", "bin"):
        for f in (ROOT / base).rglob("*"):
            if f.is_file() and f.suffix in (".qml", ".py", ".sh", ""):
                try:
                    text = f.read_text(encoding="utf-8")
                except (OSError, UnicodeDecodeError):
                    continue
                names |= {(m, f.relative_to(ROOT)) for m in
                          re.findall(r"dev\.shani\.(?:Shell\.)?Phone[A-Za-z.]*|dev\.shani\.Link(?!\.App)[A-Za-z.]*", text)}
    # an activation file's name is a file, not an interface
    return {(n, f) for n, f in names if not n.endswith(".service")}


def test_the_shell_never_names_the_old_phone_services():
    old = sorted(str(f) + ": " + n for n, f in _uses()
                 if n.startswith(("dev.shani.Shell.Phone", "dev.shani.Link")))
    assert not old, old


def test_every_phone_name_the_shell_uses_is_one_the_service_has():
    if not SERVICE.exists():
        pytest.skip("no chrono-services checkout beside this repo")
    text = SERVICE.read_text(encoding="utf-8")
    assert re.search(r'^BUS_NAME = "dev\.shani\.Phone"', text, re.M)
    missing = sorted(f"{f}: {n}" for n, f in _uses() if n.rstrip(".") not in text)
    assert not missing, missing


def test_the_shell_ships_its_frontend():
    conf = dict(l.split("=", 1) for l in
                (x.split("#", 1)[0].strip() for x in CONF.read_text().splitlines()) if "=" in l)
    conf = {k.strip(): v.strip() for k, v in conf.items()}
    assert conf["frontend"] == "shell" and conf["desktop-entry"] == "dev.shani.Calls"
