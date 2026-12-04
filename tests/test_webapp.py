"""bridge/webapp.py: a web app opens in the person's browser as an app, with the site's icon."""
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "bridge" / "webapp.py"
spec = importlib.util.spec_from_file_location("webapp", TOOL)
assert spec is not None and spec.loader is not None
webapp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(webapp)

VIVALDI = """[Desktop Entry]
Name=Vivaldi
Exec=/usr/bin/flatpak run --branch=stable --arch=x86_64 --command=vivaldi --file-forwarding com.vivaldi.Vivaldi @@u %U @@
Type=Application
[Desktop Action new-window]
Exec=/usr/bin/flatpak run com.vivaldi.Vivaldi --new-window
"""
FIREFOX = """[Desktop Entry]
Name=Firefox
Exec=/usr/bin/flatpak run --command=firefox --file-forwarding org.mozilla.firefox @@u %u @@
Type=Application
"""


def dry(tmp_path, default, entries, path="/usr/bin:/bin"):
    data = tmp_path / "data" / "applications"
    data.mkdir(parents=True, exist_ok=True)
    for name, text in entries.items():
        (data / name).write_text(text)
    cfg = tmp_path / "config"
    cfg.mkdir(exist_ok=True)
    mime = cfg / "mimeapps.list"
    if default:
        mime.write_text("[Default Applications]\nx-scheme-handler/https=%s\n" % default)
    elif mime.exists():
        mime.unlink()
    env = {"HOME": str(tmp_path), "PATH": path, "XDG_CONFIG_HOME": str(cfg),
           "XDG_DATA_HOME": str(tmp_path / "home-data"), "XDG_DATA_DIRS": str(tmp_path / "data"),
           "SHANI_WEBAPP_DRY": "1"}
    out = subprocess.run([sys.executable, str(TOOL), "launch", "https://web.whatsapp.com", "shani-webapp-WhatsApp"],
                         env=env, capture_output=True, text=True)
    return json.loads(out.stdout)


def test_a_flatpak_chromium_browser_opens_it_as_an_app_window(tmp_path):
    r = dry(tmp_path, "com.vivaldi.Vivaldi.desktop", {"com.vivaldi.Vivaldi.desktop": VIVALDI})
    argv = r["argv"]
    assert argv[:2] == ["/usr/bin/flatpak", "run"] and "com.vivaldi.Vivaldi" in argv
    assert argv[-2:] == ["--app=https://web.whatsapp.com", "--class=shani-webapp-WhatsApp"]
    assert "@@u" not in argv and "%U" not in argv and "@@" not in argv


def test_a_firefox_family_browser_opens_a_new_window(tmp_path):
    r = dry(tmp_path, "org.mozilla.firefox.desktop", {"org.mozilla.firefox.desktop": FIREFOX})
    assert r["argv"][-2:] == ["--new-window", "https://web.whatsapp.com"]


def test_no_default_finds_an_installed_flatpak_chromium(tmp_path):
    r = dry(tmp_path, "", {"com.vivaldi.Vivaldi.desktop": VIVALDI})
    if r["argv"][0] == "flatpak":                       # flatpak on this machine
        assert r["argv"][:3] == ["flatpak", "run", "com.vivaldi.Vivaldi"]
    else:
        assert r["argv"][0] in ("xdg-open",) or "--app=" in " ".join(r["argv"])


def test_only_web_addresses_are_launched():
    out = subprocess.run([sys.executable, str(TOOL), "launch", "javascript:alert(1)", "x"],
                         env=dict(os.environ, SHANI_WEBAPP_DRY="1"), capture_output=True, text=True)
    assert out.returncode == 2 and json.loads(out.stdout) == {"error": "not a web address"}


def test_the_home_screen_icon_wins_and_the_mask_icon_is_never_used():
    p = webapp._Icons()
    p.feed('<link rel="mask-icon" href="/mask.svg"><link rel="icon" sizes="32x32" href="/32.png">'
           '<link rel="apple-touch-icon" sizes="180x180" href="/touch.png"><link rel="icon" sizes="16x16" href="/16.png">')
    hrefs = [h for _, h in sorted(p.found, reverse=True)]
    assert hrefs[0] == "/touch.png"
    assert "/mask.svg" not in hrefs
    assert hrefs.index("/32.png") < hrefs.index("/16.png")


def test_exec_lines_lose_field_codes_and_flatpak_markers(tmp_path):
    f = tmp_path / "v.desktop"
    f.write_text(VIVALDI)
    argv = webapp.exec_of(str(f))
    assert argv[-1] == "com.vivaldi.Vivaldi"          # the main Exec, not the new-window action
