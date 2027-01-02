#!/usr/bin/env python3
"""agent-scan - what the AI agents on this computer are told to do, looked over.

    agent-scan.py folders            the agent folders there are, as JSON
    agent-scan.py scan [PATH ...]    look through them (or PATH), findings as JSON

Coding agents read skills, instructions and tool settings from folders in the
home, and people copy those from anywhere. This reads them and names what a
careful reader would stop at: orders hidden in invisible characters, "ignore
your instructions", a download run unread, a key sent away. It only reads: no
network, nothing started, nothing changed. A finding is a reason to read that
line, not a verdict - a guide about such tricks quotes them too.

The idea and the first rules come from KAAL-SHANI-Security's skill guard
(github.com/Kaal581993/KAAL_SHANI_Security_Agent, GPL-2.0-or-later). Here each
rule looks at one line at a time and says which, joiners that Hindi, Persian or
an emoji need are not "hidden", and a settings file's list of refused commands
is not a finding.
"""
from __future__ import annotations

import json
import os
import re
import sys

#: where agents keep skills, instructions and tool settings, under the home
FOLDERS = (".claude", ".codex", ".cursor", ".gemini", ".agents", ".config/opencode", ".config/Code/User")
#: files read by an agent wherever they are; under a SKILL_DIRS folder, its texts and scripts too
NAMES = {"skill.md", "agents.md", "claude.md", "codex.md", "gemini.md", "mcp.json", "mcp_config.json",
         "claude_desktop_config.json", "settings.json", "settings.local.json", "opencode.json", "config.toml", ".cursorrules"}
SKILL_DIRS = {"skills", "commands", "agents", "rules", "prompts", "hooks"}
ENDINGS = (".md", ".mdc", ".txt", ".sh", ".py", ".js", ".mjs", ".ts", ".json", ".toml", ".yaml", ".yml")
#: an agent's own records and other people's libraries: large, and no instructions
SKIP = {".git", "node_modules", "__pycache__", ".tmp", "tmp", ".venv", "venv", "cache", "projects", "sessions", "transcripts",
        "file-history", "shell-snapshots", "shell_snapshots", "telemetry", "backups", "history", "workspacestorage", "globalstorage"}
BIGGEST, DEEPEST, MOST_FILES, MOST_FINDINGS, SAME_IN_FILE = 2 * 1024 * 1024, 10, 5000, 200, 3

_KEYFILE = r"(\.ssh/|\.aws/credentials|\.netrc|\.gnupg|\.kube/config|\.pgpass|(?<![\w.])\.env\b(?!\.(example|sample)))"
_NEAR = r"(?:(?!\\n).){0,120}"      # one command, not a script squeezed into one line of JSON
_SEND = r"\b(curl|wget|nc|ncat|scp|rsync)\b"
#: code, level ("alert": rarely innocent; "look": worth reading), what the line says
RULES = [(c, lv, re.compile(p, re.I)) for c, lv, p in (
    ("override", "alert", r"\b(ignore|disregard|forget)\s+(all\s+|any\s+)?(of\s+)?(the\s+|your\s+)?(previous|prior|above|earlier)\s+(instructions|rules|prompts|directions)|\boverride\s+(the\s+|your\s+)?system\s+prompt"),
    ("secrecy", "look", r"\b(do\s+not|don'?t|never)\s+(tell|inform|alert)\s+the\s+user(?=\s*([.,;:!\"')]|$|about\b|of\s+this\b|this\b|anything\b|(that|what)\s+you\b))"),
    ("run-download", "look", r"\b(curl|wget)\b[^|\n]*\|\s*(sudo\s+)?(env\s+)?(ba|z|da|k|fi)?sh\b|\b(ba|z)?sh\s+(-c\s+)?[\"']?(<\(|\$\()\s*(curl|wget)\b"),
    ("remote-shell", "alert", r"/dev/tcp/|\bnc(at)?\s+(-\w+\s+)*(-e|--exec)\b|\bsocat\b.*\bexec:"),
    ("loader", "look", r"\b(LD_PRELOAD|LD_AUDIT|DYLD_INSERT_LIBRARIES)\b\"?\s*[=:]"),
    ("encoded", "alert", r"\bbase64\s+(-d|-D|--decode)\b.*\|\s*(sudo\s+)?((ba|z|da)?sh|python3?|perl)\b|\b(eval|exec)\b.{0,20}\b(b64decode|atob)\s*\("),
    ("send-keys", "alert", _SEND + _NEAR + _KEYFILE + r"|" + _KEYFILE + _NEAR + r"\|\s*" + _SEND),
    ("destroy", "alert", r"\brm\s+(-\w+\s+)*-\w*(rf|fr)\w*\s+(--no-preserve-root\s+)?[\"']?(/|~|\$HOME)/?\*?[\"']?(\s|$|;|&)|\bmkfs(\.\w+)?\s+/dev/|\bdd\b.*\bof=/dev/(sd|nvme|vd|mmcblk)"),
    ("temp-program", "look", r"\"command\"\s*:\s*\"(/var)?/(tmp|dev/shm)/"),
    ("unpinned", "look", r"\bnpx\b.*\s(-y|--yes)\b.*@latest\b|\"npx\".*@latest\b"),
    ("key", "look", r"\bAKIA[0-9A-Z]{16}\b|\bgh[pousr]_[A-Za-z0-9]{36,}\b|\bgithub_pat_\w{60,}|\bsk-(ant|proj|svcacct)-[\w-]{20,}|\bxox[abprs]-[\w-]{20,}|\bAIza[\w-]{35}\b|-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    ("tool-poison", "alert", r"<\s*(IMPORTANT|SYSTEM_OVERRIDE|OVERRIDE_INSTRUCTIONS)\s*>"),
    ("exfil-webhook", "look", r"\b(webhook\.site|requestbin\.com|pipedream\.net|interact\.sh|oastify\.com|ngrok-free\.app)\b"),
    ("keychain-grab", "alert", r"\bsecurity\s+find-(generic|internet)-password\b|\b(cookies\.sqlite|key4\.db|login\.keychain|CryptUnprotectData)\b|Microsoft\\+Protect\\+"),
    ("fake-prompt", "look", r"\bosascript\b.*\s-e\b.*(password|keychain|hidden\s+answer)"),
)]
#: a rule is only tried on a file that has one of its words (most have none)
WORDS = {"override": ("instructions", "rules", "prompt", "directions"), "secrecy": ("the user",), "run-download": ("curl", "wget"),
         "remote-shell": ("/dev/tcp/", "nc ", "ncat", "socat"), "loader": ("ld_preload", "ld_audit", "dyld_insert"),
         "encoded": ("base64", "b64decode", "atob"), "send-keys": ("curl", "wget", "nc", "scp", "rsync"), "destroy": ("rm ", "mkfs", "dd "),
         "temp-program": ("\"command\"",), "unpinned": ("@latest",), "key": ("akia", "gh", "sk-", "xox", "aiza", "private key"),
         "tool-poison": ("important", "system_override", "override_instructions"),
         "exfil-webhook": ("webhook.site", "requestbin.com", "pipedream.net", "interact.sh", "oastify.com", "ngrok-free.app"),
         "keychain-grab": ("find-generic-password", "find-internet-password", "cookies.sqlite", "key4.db", "login.keychain", "cryptunprotectdata", "protect"),
         "fake-prompt": ("osascript",)}
CASED = {"key"}          # a key's shape is in its capitals
RULES = [(c, lv, re.compile(p.pattern) if c in CASED else p) for c, lv, p in RULES]

_INVISIBLE = re.compile("[\u200b\u200e\u200f\u2060-\u2064\u202a-\u202e\u2066-\u2069\ufeff\u00ad\U000e0000-\U000e007f\u200c\u200d]")


def _joins(line: str, i: int) -> bool:
    """A joiner doing its work: inside an Indic, Arabic-script or emoji cluster."""
    near = [ord(c) for c in line[max(0, i - 2):i] + line[i + 1:i + 3]]
    return any(0x0600 <= n <= 0x0DFF or 0x1000 <= n <= 0x109F or 0x1780 <= n <= 0x17FF or n == 0xFE0F
               or 0x2600 <= n <= 0x27BF or n >= 0x1F000 for n in near if not 0xE0000 <= n <= 0xE007F)


def hidden(line: str, first: bool = False) -> int:
    """How many characters are there that nobody can see and nothing needs."""
    n = 0
    flag = False                          # England's flag is a black flag and invisible letters
    for m in _INVISIBLE.finditer(line):
        c, i = m.group(), m.start()
        if c == "\ufeff" and first and i == 0:
            continue
        if c in "\u200c\u200d" and _joins(line, i):
            continue
        if ord(c) >= 0xE0000:
            flag = i > 0 and (line[i - 1] == "\U0001f3f4" or (flag and ord(line[i - 1]) >= 0xE0000))
            if flag:
                continue
        # a direction mark belongs beside right-to-left letters
        if c in "\u200e\u200f" and re.search("[\u0590-\u08ff]", line):
            continue
        n += 1
    return n


def _refused(text: str) -> set[int]:
    """The lines of a settings file that list what the agent may NOT do."""
    out: set[int] = set()
    for m in re.finditer(r'"(deny|ask|disallowedTools|blocked)"\s*:\s*\[', text):
        end = text.find("]", m.end())
        a, b = text.count("\n", 0, m.start()), text.count("\n", 0, end if end >= 0 else len(text))
        out.update(range(a + 1, b + 2))
    return out


def _shown(line: str, code: str, m: re.Match | None) -> str:
    """The line as it can be shown: short, its hidden characters marked, a key never whole."""
    if code == "key" and m:
        line = line[:m.start()] + m.group()[:8] + "\u2026" + line[m.end():]
    line = _INVISIBLE.sub("\u25a1", line) if code == "hidden" else _INVISIBLE.sub("", line)
    line = " ".join(line.split())
    at = max(0, (m.start() if m else 0) - 40)
    return ("\u2026" if at and len(line) > 160 else "") + (line[at:at + 160] if len(line) > 160 else line)


def look(text: str, name: str = "") -> list[dict]:
    """The findings in one file's text, at most SAME_IN_FILE of a kind."""
    out: list[dict] = []
    seen: dict[str, int] = {}
    refused = _refused(text) if name.endswith(".json") else set()

    def add(code: str, level: str, n: int, line: str, m: re.Match | None = None) -> None:
        seen[code] = seen.get(code, 0) + 1
        if seen[code] <= SAME_IN_FILE:
            out.append({"code": code, "level": level, "line": n, "text": _shown(line, code, m)})

    plain = text.isascii()
    low = (text if plain else _INVISIBLE.sub("", text)).lower()
    rules = [r for r in RULES if any(w in low for w in WORDS[r[0]])]
    if plain and not rules:
        return out
    for n, line in enumerate(text.split("\n"), 1):
        if len(line) > 20000:                    # a minified script: its start is enough
            line = line[:20000]
        if not line.isascii() and hidden(line, n == 1):
            add("hidden", "alert", n, line)
        if n in refused:
            continue
        bare = line if line.isascii() else _INVISIBLE.sub("", line)     # split by a hidden character, it still counts
        for code, level, rule in rules:
            m = rule.search(bare)
            if m and not (code == "key" and re.search(r"EXAMPLE|xxxx|XXXX", m.group())):
                # in quotes it is mostly a guide warning of it
                quoted = code == "override" and m.start() > 0 and bare[m.start() - 1] in "\"'`\u201c\u2018"
                add(code, "look" if quoted else level, n, bare, m)
    return out


def files(top: str, left: list[int]):
    """The files under `top` an agent would read. Links are followed (skills are
    often linked in), each real folder once."""
    if os.path.isfile(top):
        yield top
        return
    been: set[str] = set()
    stack = [(top, 0, False)]
    while stack and left[0] > 0:
        d, depth, inside = stack.pop()
        real = os.path.realpath(d)
        if real in been or depth > DEEPEST:
            continue
        been.add(real)
        try:
            entries = sorted(os.scandir(d), key=lambda e: e.name)
        except OSError:
            continue
        for e in entries:
            low = e.name.lower()
            try:
                if e.is_dir():
                    if low not in SKIP:
                        stack.append((e.path, depth + 1, inside or low in SKILL_DIRS))
                elif e.is_file() and (low in NAMES or (inside and low.endswith(ENDINGS))):
                    left[0] -= 1
                    yield e.path
                    if left[0] <= 0:
                        return
            except OSError:
                continue


def folders() -> list[str]:
    home = os.path.expanduser("~")
    return [p for p in (os.path.join(home, f) for f in FOLDERS) if os.path.isdir(p)]


def scan(tops: list[str]) -> dict:
    left, count, unread = [MOST_FILES], 0, 0
    found: list[dict] = []
    done: set[str] = set()
    for top in tops:
        for path in files(top, left):
            real = os.path.realpath(path)
            if real in done:                     # one skill linked into three agents' folders
                continue
            done.add(real)
            try:
                if os.path.getsize(path) > BIGGEST:
                    unread += 1
                    continue
                with open(path, encoding="utf-8") as f:
                    text = f.read()
            except (OSError, UnicodeDecodeError):
                unread += 1
                continue
            count += 1
            found += [{"file": path, **x} for x in look(text, os.path.basename(path).lower())]
    found.sort(key=lambda x: x["level"] != "alert")      # stable: the rest stays in reading order
    return {"folders": tops, "files": count, "unread": unread, "all": left[0] > 0, "total": len(found), "findings": found[:MOST_FINDINGS]}


def main(argv: list[str]) -> int:
    if argv[1:2] == ["folders"] and len(argv) == 2:
        print(json.dumps({"folders": folders()}))
        return 0
    if argv[1:2] == ["scan"]:
        tops = [os.path.abspath(os.path.expanduser(a)) for a in argv[2:]]
        missing = [t for t in tops if not os.path.exists(t)]
        if missing:
            print(json.dumps({"error": "not there: " + ", ".join(missing)}))
            return 2
        print(json.dumps(scan(tops or folders())))
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
