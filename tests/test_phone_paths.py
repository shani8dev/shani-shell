"""The shell's side of the phone service (chrono-services).

The move of earlier phone data is chrono-services' (phone/paths.py, tested
there); the shell only has to call it at startup, because its Contacts app
reads the contacts folder before the phone service may have started.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bridge"))  # the phone package: conftest.py



def test_startup_calls_the_migration():
    source = (ROOT / "bridge" / "chronoa-bridge.py").read_text(encoding="utf-8")
    assert "migrate_old_state()" in source


def test_health_can_ring_a_paired_watch(monkeypatch):
    """Find my watch is a real action, not a note that says it cannot work."""
    import health

    class Watch:
        def run(self, arguments):
            assert arguments == {"action": "find"}
            return "Asha's watch is ringing."

    monkeypatch.setattr(health, "watch", Watch())
    assert health.cmd_find_watch() == {
        "ok": True,
        "error": "",
        "note": "Asha's watch is ringing.",
    }


def test_tel_and_sms_links_open_the_shells_own_apps():
    """A number on a web page (tel:, sms:) opens the shell's Calls or Messages with
    it filled in - the old phone app's dialer is gone from niri."""
    import importlib.machinery, importlib.util
    root = Path(__file__).resolve().parents[1]
    loader = importlib.machinery.SourceFileLoader("shani_cli", str(root / "bin" / "shani"))
    spec = importlib.util.spec_from_loader("shani_cli", loader)
    cli = importlib.util.module_from_spec(spec)
    loader.exec_module(cli)
    calls, messages = cli.APPS["calls"], cli.APPS["messages"]
    assert "x-scheme-handler/tel" in calls[5] and calls[7] == "callsOpen"
    assert "x-scheme-handler/sms" in messages[5] and messages[7] == "messagesOpen"
    # the link reaches the app as it is, not as a file path
    assert cli._file_arg("tel:+919820012345") == "tel:+919820012345"
    assert cli._file_arg("sms:+91987?body=hi") == "sms:+91987?body=hi"
    assert cli._file_arg("~/x.txt").endswith("/x.txt")
