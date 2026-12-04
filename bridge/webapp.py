#!/usr/bin/env python3
"""Web apps (Services/WebApps): a site opened in its own window, with its own icon.

  webapp.py launch <url> <class>   open the site as an app window
  webapp.py icon <url> <out-base>  save the site's icon; prints {"icon": path} or {"icon": ""}

launch: the person's default browser, found through its desktop entry
(xdg-mime), so a Flatpak browser works - Shani OS ships Vivaldi as one, and a
`command -v vivaldi` check never found it, so every web app opened as a plain
tab. A Chromium-family browser opens the site with --app (a window of its
own, no tabs or address bar); a Firefox-family one in a new window; anything
else, as the browser opens a link. With no default, an installed Chromium-family
browser, then xdg-open.

icon: from the site itself (the person is adding that site): the
apple-touch-icon, else the largest icon the page declares, else /favicon.ico.
Nothing is sent anywhere else.
"""
import html.parser
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import urllib.parse
import urllib.request

CHROMIUM = re.compile(r"vivaldi|chrom|brave|edge|opera|thorium|helium|yandex", re.I)
FIREFOX = re.compile(r"firefox|librewolf|zen|floorp|waterfox|mullvad", re.I)
# Chromium-family Flatpaks, tried when no default browser is set
FLATPAK_CHROMIUM = ["com.vivaldi.Vivaldi", "com.google.Chrome", "org.chromium.Chromium", "com.brave.Browser",
                    "com.microsoft.Edge", "com.opera.Opera"]
NATIVE_CHROMIUM = ["vivaldi", "vivaldi-stable", "chromium", "google-chrome-stable", "google-chrome", "brave",
                   "brave-browser", "microsoft-edge-stable", "opera"]


def data_dirs():
    home = os.path.expanduser("~")
    first = os.environ.get("XDG_DATA_HOME") or os.path.join(home, ".local/share")
    rest = (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")
    flat = [os.path.join(home, ".local/share/flatpak/exports/share"), "/var/lib/flatpak/exports/share"]
    seen, out = set(), []
    for d in [first] + flat + rest:
        if d and d not in seen:
            seen.add(d)
            out.append(d)
    return out


def find_desktop(desktop_id):
    for d in data_dirs():
        p = os.path.join(d, "applications", desktop_id)
        if os.path.isfile(p):
            return p
    return ""


def exec_of(path):
    """The [Desktop Entry] Exec line as argv, without field codes or Flatpak's @@ markers."""
    section = ""
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.strip()
                if line.startswith("["):
                    section = line
                elif section == "[Desktop Entry]" and line.startswith("Exec="):
                    argv = shlex.split(line[5:])
                    return [a for a in argv if not re.fullmatch(r"%[a-zA-Z%]|@@[a-z]?", a)]
    except (OSError, ValueError):
        pass
    return []


def browser_argv(url, cls):
    """argv opening url as an app, from the default browser or the first one found."""
    desktop_id = ""
    try:
        desktop_id = subprocess.run(["xdg-mime", "query", "default", "x-scheme-handler/https"],
                                    capture_output=True, text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        pass
    base = exec_of(find_desktop(desktop_id)) if desktop_id else []
    kind_of = desktop_id + " " + " ".join(base)
    if not base:
        for app in FLATPAK_CHROMIUM:
            if find_desktop(app + ".desktop") and shutil.which("flatpak"):
                base, kind_of = ["flatpak", "run", app], app
                break
    if not base:
        for cmd in NATIVE_CHROMIUM:
            if shutil.which(cmd):
                base, kind_of = [cmd], cmd
                break
    if not base:
        return ["xdg-open", url]
    if CHROMIUM.search(kind_of):
        return base + ["--app=" + url, "--class=" + cls]
    if FIREFOX.search(kind_of):
        return base + ["--new-window", url]
    return base + [url]


def launch(url, cls):
    if not re.match(r"^https?://", url or "", re.I):
        print(json.dumps({"error": "not a web address"}))
        return 2
    argv = browser_argv(url, cls)
    if os.environ.get("SHANI_WEBAPP_DRY"):          # the tests: say what would run
        print(json.dumps({"argv": argv}))
        return 0
    os.execvp(argv[0], argv)


class _Icons(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.found = []                             # (score, href)

    def handle_starttag(self, tag, attrs):
        if tag != "link":
            return
        a = dict(attrs)
        rel = (a.get("rel") or "").lower()
        href = a.get("href")
        if not href or "icon" not in rel:
            return
        # mask-icon is a one-colour outline for pinned tabs, not an app icon
        if "mask-icon" in rel:
            return
        size = 0
        m = re.search(r"(\d+)x(\d+)", a.get("sizes") or "")
        if m:
            size = int(m.group(1))
        if "apple-touch-icon" in rel:
            size = max(size, 180) + 1000            # made for a home screen: the best fit
        elif (a.get("type") or "").endswith("svg") or href.lower().endswith(".svg"):
            size = max(size, 512)
        self.found.append((size, href))


def fetch(url, limit=2_000_000, timeout=10):
    # an address as people type it (a space, a non-ASCII path) escaped for the request
    url = urllib.parse.quote(url, safe=":/?#[]@!$&'()*+,;=%~")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) web-app-icon"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(limit), r.headers.get_content_type(), r.geturl()


EXT = {"image/png": ".png", "image/svg+xml": ".svg", "image/x-icon": ".ico", "image/vnd.microsoft.icon": ".ico",
       "image/jpeg": ".jpg", "image/webp": ".webp"}


def icon(url, out_base):
    try:
        page, ctype, final = fetch(url)
    except Exception:  # noqa: BLE001 - no network or a dead site: no icon, not a failure
        print(json.dumps({"icon": ""}))
        return 0
    cands = []
    if ctype == "text/html":
        p = _Icons()
        try:
            p.feed(page.decode("utf-8", "replace"))
        except Exception:  # noqa: BLE001
            pass
        cands = [urllib.parse.urljoin(final, h) for _, h in sorted(p.found, reverse=True)]
    cands.append(urllib.parse.urljoin(final, "/favicon.ico"))
    for c in cands:
        try:
            data, t, _ = fetch(c, limit=1_000_000)
        except Exception:  # noqa: BLE001
            continue
        ext = EXT.get(t) or (".svg" if c.lower().endswith(".svg") else "")
        if not ext or len(data) < 64:
            continue
        path = out_base + ext
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data)
        print(json.dumps({"icon": path}))
        return 0
    print(json.dumps({"icon": ""}))
    return 0


def main(argv):
    if len(argv) >= 3 and argv[0] == "launch":
        return launch(argv[1], argv[2])
    if len(argv) >= 3 and argv[0] == "icon":
        return icon(argv[1], argv[2])
    print("usage: webapp.py launch <url> <class> | icon <url> <out-base>", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
