"""Help's links and Paint's commands, run in node from the verbatim QML.

Help reads the guide from docs.shani.dev (shani-docs is the one place it is
written): a link inside a page - relative (../security/keyring.md), the site's
own address (https://docs.shani.dev/doc/updates/channels/), a page that is not
in the guide - must land on the right page, or go to the browser, never
nowhere. Paint: a save names a format it can write, and a new picture's size
stays inside what a canvas can hold.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
HELP = (ROOT / "shani/Services/Help.qml").read_text()
PAINT = (ROOT / "shani/Services/Paint.qml").read_text()
NODE = shutil.which("node")
needs_node = pytest.mark.skipif(NODE is None, reason="node runs the verbatim QML JS")


def fn(source, name):
    m = re.search(r"function\s+" + re.escape(name) + r"\s*\([^)]*\)\s*\{", source)
    assert m, name
    depth = 0
    for k in range(m.end() - 1, len(source)):
        depth += {"{": 1, "}": -1}.get(source[k], 0)
        if depth == 0:
            return source[m.start():k + 1]
    raise AssertionError(name)


def js(code):
    return json.loads(subprocess.run([NODE, "-e", code], capture_output=True, text=True, check=True).stdout)


HELP_STUB = """
var external = [];
var Qt = {{ openUrlExternally: u => external.push(u) }};
var root = {{
  slug: "{current}", base: "https://docs.shani.dev/docs",
  pages: [{{slug: "updates/channels"}}, {{slug: "security/keyring"}}, {{slug: "overview"}}, {{slug: "faq"}}],
  fetch: () => 0, cached: n => n
}};
{clean}
{open}
{follow}
root.clean = clean; root.open = open;
function go(h) {{ external = []; var before = root.slug; follow(h); return [root.slug !== before ? root.slug : "", external]; }}
"""


@needs_node
@pytest.mark.parametrize("current,href,lands,browser", [
    ("updates/channels", "../security/keyring.md", "security/keyring", []),
    ("updates/channels", "../security/keyring.md#tpm", "security/keyring", []),
    ("overview", "security/keyring.md", "security/keyring", []),
    ("security/keyring", "https://docs.shani.dev/doc/updates/channels/", "updates/channels", []),
    ("security/keyring", "/docs/faq.md", "faq", []),
    ("overview", "https://example.org/x", "", ["https://example.org/x"]),
    ("overview", "https://docs.shani.dev/doc/not-in-the-guide/", "", ["https://docs.shani.dev/doc/not-in-the-guide/"]),
    ("overview", "mailto:someone@example.org", "", []),
])
def test_a_link_in_the_guide_lands_somewhere(current, href, lands, browser):
    code = HELP_STUB.format(current=current, clean=fn(HELP, "clean"), open=fn(HELP, "open"), follow=fn(HELP, "follow"))
    code += f"console.log(JSON.stringify(go({json.dumps(href)})));"
    assert js(code) == [lands, browser], href


def test_help_reads_the_site_and_ships_nothing():
    # one place the guide is written: shani-docs, read from docs.shani.dev
    assert 'Quickshell.env("SHANI_HELP_URL") || "https://docs.shani.dev/docs"' in HELP
    assert 'root.base + "/manifest.json"' in HELP and 'root.base + "/" + s + ".md"' in HELP
    assert "SHANI_HELP_DIR" not in HELP and "/usr/share/shani-shell/help" not in HELP
    assert "filter(p => !p.draft && p.slug)" in HELP                         # drafts left out
    assert 'body.replace(/^---\\n[\\s\\S]*?\\n---\\n/, "")' in HELP          # the site's front matter
    # with no connection: the copy kept when it was last read, said as such
    assert "store.read(name, done," in HELP and "done(text(), true)" in HELP


@needs_node
@pytest.mark.parametrize("path,ok", [("/x/a.png", True), ("/x/a.JPG", True), ("/x/a.webp", True),
                                     ("/x/a.gif", False), ("/x/a", False)])
def test_paint_saves_only_what_it_can_write(path, ok):
    formats = re.search(r"readonly property var formats: (/[^\n]+/i)", PAINT).group(1)
    code = f"""
var saved = [];
var Tr = {{ t: x => x }};
var Quickshell = {{ env: k => "" }};
var Qt = {{ formatDateTime: () => "d" }};
var root = {{ file: "", error: "", formats: {formats}, saveRequested: p => saved.push(p) }};
{fn(PAINT, "save")}
save({json.dumps(path)});
console.log(JSON.stringify([saved, root.error]));
"""
    saved, error = js(code)
    assert (saved == [path]) is ok and (error == "") is ok


@needs_node
def test_a_new_picture_stays_inside_what_a_canvas_holds():
    code = f"""
var asked = [];
var root = {{ show: () => 0, newRequested: (w, h) => asked.push([w, h]) }};
{fn(PAINT, "newPicture")}
newPicture(100000, 0); newPicture(640, 480);
console.log(JSON.stringify(asked));
"""
    assert js(code) == [[8000, 800], [640, 480]]
