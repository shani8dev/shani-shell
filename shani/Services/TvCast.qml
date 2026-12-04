pragma Singleton
// Play on a TV: a video, a song or a picture sent to a TV, a sound bar or a
// set-top box on this network that takes "play this" (DLNA/UPnP) - the file
// itself, not this screen (that is Cast: Miracast and Chromecast mirroring).
// bridge/tvcast.py does the talking; it runs only while the picker is open or a
// TV plays, with its one port (53319, UDP for the TVs' answers, TCP for the file)
// open in the firewall for that while. While a TV plays the bridge is an MPRIS
// player, so the media card, the media keys and the lock screen control it.
import Quickshell
import Quickshell.Io
import QtQuick
import qs.Common
import qs.Services
import "../Common/ToolPath.js" as ToolPath

Singleton {
    id: root
    readonly property string tool: ToolPath.of(Quickshell.env("SHANI_TVCAST_TOOL"), "tvcast.py")
    readonly property string firewallCmd: Quickshell.env("SHANI_FIREWALL_CMD") || "firewall-cmd"
    readonly property int port: parseInt(Quickshell.env("SHANI_TVCAST_PORT") || "53319")

    property string file: ""                // the file the picker chooses a TV for; "" while closed
    readonly property string fileName: file.split("/").pop()
    property var renderers: []              // [{ id, name, model, kind }]
    property bool scanning: false
    property bool searched: false           // one search has finished since the picker opened
    property string error: ""
    // what plays on a TV now: status idle | loading | playing | paused | stopped
    property var now: ({ status: "idle", renderer: "", name: "", title: "", position: 0, duration: 0, volume: -1 })
    readonly property bool active: now.renderer !== ""

    readonly property var playable: /\.(mp4|m4v|mkv|webm|mov|avi|mpe?g|ts|3gp|mp3|flac|ogg|oga|opus|m4a|aac|wav|jpe?g|png|gif|webp)$/i
    function canPlay(path) { return root.playable.test(String(path || "")); }

    // the picker: open it for a file, and look for TVs
    function pick(path) {
        if (!root.canPlay(path)) { root.error = Tr.t("Only videos, songs and pictures play on a TV"); return; }
        root.error = "";
        root.file = String(path);
        root.scan();
    }
    function close() { root.file = ""; }
    function scan() { root.scanning = true; root.searched = false; root.send({ op: "discover" }); }
    function playOn(id) {
        const p = root.file;
        root.file = "";
        if (p) root.send({ op: "play", id: id, path: p });
    }
    function pause() { root.send({ op: "pause" }); }
    function resume() { root.send({ op: "resume" }); }
    function toggle() { if (root.now.status === "playing") root.pause(); else root.resume(); }
    function stop() { root.send({ op: "stop" }); }
    function seek(seconds) { root.send({ op: "seek", position: Math.max(0, Number(seconds) || 0) }); }
    function setVolume(v) { root.send({ op: "volume", value: Math.max(0, Math.min(100, Math.round(Number(v) || 0))) }); }

    // ---- the bridge, started on demand behind an opened port ----------------------
    property var queued: []
    function send(obj) {
        if (bridge.running && root.ready) { bridge.write(JSON.stringify(obj) + "\n"); return; }
        root.queued = root.queued.concat([obj]);
        if (!bridge.running && !firewall.running) {
            firewall.opening = true;
            firewall.command = ["sh", "-c", '"$1" --state >/dev/null 2>&1 || exit 0; "$1" --add-port="$2"/tcp --add-port="$2"/udp', "sh", root.firewallCmd, String(root.port)];
            firewall.running = true;
        }
    }
    property bool ready: false
    // kept while the picker is open or a TV plays; let go a little after
    readonly property bool wanted: root.file !== "" || root.active || root.queued.length > 0
    onWantedChanged: if (wanted) idle.stop(); else idle.restart()
    Timer { id: idle; interval: 20000; onTriggered: if (!root.wanted && bridge.running) bridge.running = false }

    Process {
        id: firewall
        property bool opening: false
        onExited: {
            if (!opening) return;
            opening = false;
            bridge.running = true;           // the port is open (or there is no firewall): listen
        }
    }
    Process {
        id: bridge
        command: ["python3", root.tool, "serve"]
        stdinEnabled: true
        onRunningChanged: if (!running) {
            root.ready = false;
            root.scanning = false;
            root.now = { status: "idle", renderer: "", name: "", title: "", position: 0, duration: 0, volume: -1 };
            firewall.opening = false;
            firewall.command = ["sh", "-c", '"$1" --state >/dev/null 2>&1 || exit 0; "$1" --remove-port="$2"/tcp --remove-port="$2"/udp', "sh", root.firewallCmd, String(root.port)];
            firewall.running = true;
        }
        stdout: SplitParser {
            onRead: line => {
                let m;
                try { m = JSON.parse(line); } catch (e) { return; }
                if (m.type === "ready") {
                    root.ready = true;
                    const q = root.queued;
                    root.queued = [];
                    for (const o of q) bridge.write(JSON.stringify(o) + "\n");
                } else if (m.type === "renderers") {
                    root.renderers = m.renderers || [];
                    root.scanning = false;
                    root.searched = true;
                } else if (m.type === "state") {
                    root.now = m;
                    if (m.renderer !== "") root.error = "";
                } else if (m.type === "error") {
                    root.error = m.error ? m.error.charAt(0).toUpperCase() + m.error.slice(1) : Tr.t("The TV is not answering");
                    if (m.op === "discover") root.scanning = false;
                }
            }
        }
    }
}
