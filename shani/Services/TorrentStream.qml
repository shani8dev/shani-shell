pragma Singleton
// A torrent played while it downloads (bridge/torrent_stream.py): a magnet link
// or a .torrent file goes to the Media Player through PlayQueue.openLink, and
// plays once its start and end are in. Peers, speed and how much is buffered
// show in the player. Playing something else, or stopping, lets it go - its
// download is thrown away unless "keep" was chosen, which moves the finished
// file into Videos. Downloading a torrent to keep is qBittorrent's job.
import Quickshell
import Quickshell.Io
import QtQuick
import qs.Common
import "../Common/ToolPath.js" as ToolPath

Singleton {
    id: root
    readonly property string tool: ToolPath.of(Quickshell.env("SHANI_TORRENT_TOOL"), "torrent_stream.py")
    readonly property string videos: Quickshell.env("XDG_VIDEOS_DIR") || ((Quickshell.env("HOME") || "") + "/Videos")

    // idle | finding (looking for peers and the file list) | buffering | playing | error
    property string phase: "idle"
    property string name: ""
    property string url: ""                 // what the player was handed
    property int peers: 0
    property real speed: 0
    property int buffered: 0                // percent of the file in order from its start
    property bool complete: false
    property bool keep: false               // move the finished file into Videos
    property string error: ""
    property string kept: ""                // where a kept file went
    readonly property bool active: phase !== "idle" && phase !== "error"

    function isTorrent(s) {
        const t = String(s || "").trim();
        return /^magnet:\?/i.test(t) || /\.torrent$/i.test(t);
    }
    function start(source) {
        const s = String(source || "").trim().replace(/^file:\/\//, "");
        if (bridge.running) { root.restartWith = s; root.stop(); return; }
        Object.assign(root, { phase: "finding", name: "", url: "", peers: 0, speed: 0, buffered: 0,
                              complete: false, error: "", kept: "" });
        PlayQueue.shown = true;
        const args = ["python3", root.tool, "serve", s];
        if (root.keep) args.push("--keep", root.videos);
        bridge.command = args;
        bridge.running = true;
    }
    function stop() { if (bridge.running) bridge.write("stop\n"); }
    function setKeep(on) {
        root.keep = on;
        if (bridge.running) bridge.write(on ? "keep " + root.videos + "\n" : "nokeep\n");
    }
    property string restartWith: ""

    // something else plays: this one goes
    Connections {
        target: PlayQueue
        function onCurrentChanged() {
            if (root.url !== "" && PlayQueue.current !== root.url && bridge.running) root.stop();
        }
    }
    Process {
        id: bridge
        stdinEnabled: true
        stdout: SplitParser {
            onRead: line => {
                let m;
                try { m = JSON.parse(line); } catch (e) { return; }
                if (m.event === "meta") {
                    root.name = m.file.split("/").pop();
                    root.phase = "buffering";
                } else if (m.event === "ready") {
                    root.url = m.url;
                    root.phase = "playing";
                    PlayQueue.playStream(m.url, root.name || Tr.t("Torrent"), "");
                } else if (m.event === "progress") {
                    root.peers = m.peers; root.speed = m.speed; root.buffered = m.buffered;
                } else if (m.event === "done") {
                    root.complete = true;
                } else if (m.event === "kept") {
                    root.kept = m.path;
                } else if (m.event === "error") {
                    root.error = m.error.charAt(0).toUpperCase() + m.error.slice(1);
                    root.phase = "error";
                }
            }
        }
        onExited: code => {
            if (root.phase !== "error") root.phase = "idle";
            root.url = "";
            if (root.restartWith !== "") { const s = root.restartWith; root.restartWith = ""; root.start(s); }
        }
    }
}
