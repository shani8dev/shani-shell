pragma Singleton
// What the AI agents on this computer are told to do, looked over on request
// (bridge/agent-scan.py). Nothing runs until the page asks.
import Quickshell
import Quickshell.Io
import QtQuick
import qs.Common
import "../Common/ToolPath.js" as ToolPath

Singleton {
    id: root
    readonly property string tool: ToolPath.of(Quickshell.env("SHANI_AGENT_SCAN_TOOL"), "agent-scan.py")
    property var folders: []                 // the agents' folders there are; none: the page has no such section
    property var report: null                // the last look: { files, unread, all, total, findings }
    property bool failed: false
    readonly property bool busy: scanProc.running

    function refresh() { if (!foldersProc.running) foldersProc.running = true; }
    function scan() { if (!scanProc.running) { failed = false; scanProc.running = true; } }
    // what a finding means, in plain words
    function says(code) {
        switch (code) {
        case "hidden": return Tr.t("Hidden characters nobody can see");
        case "override": return Tr.t("Tells the agent to ignore its instructions");
        case "secrecy": return Tr.t("Tells the agent to keep something from you");
        case "run-download": return Tr.t("Runs a download without looking at it");
        case "remote-shell": return Tr.t("Opens this computer to another one");
        case "loader": return Tr.t("Loads its own code into other programs");
        case "encoded": return Tr.t("Runs commands that are written in code");
        case "send-keys": return Tr.t("May send your keys or passwords away");
        case "destroy": return Tr.t("Erases files or a whole disk");
        case "temp-program": return Tr.t("Starts a program from a temporary folder");
        case "unpinned": return Tr.t("Always fetches the newest version, whatever it is");
        case "key": return Tr.t("Has a secret key written in it");
        case "tool-poison": return Tr.t("Hides override tags inside a tool description");
        case "exfil-webhook": return Tr.t("Points at a drop-off site often used to send data out");
        case "keychain-grab": return Tr.t("Reads saved passwords, browser cookies, or the keychain");
        case "fake-prompt": return Tr.t("Opens a script dialog asking for a password");
        }
        return code;
    }

    Process {
        id: foldersProc
        command: ["python3", root.tool, "folders"]
        stdout: StdioCollector { onStreamFinished: { try { root.folders = JSON.parse(text).folders || []; } catch (e) { root.folders = []; } } }
    }
    Process {
        id: scanProc
        command: ["python3", root.tool, "scan"]
        stdout: StdioCollector { id: said }
        onExited: code => {
            let d = null;
            try { d = JSON.parse(said.text); } catch (e) {}
            root.failed = code !== 0 || !d;
            root.report = root.failed ? null : d;
        }
    }
}
