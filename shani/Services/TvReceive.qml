pragma Singleton
// Receive: phones and other computers play on this one. While Settings ›
// Sharing has it on, bridge/tvreceive.py makes this computer a DLNA media
// renderer named after it, like a TV - a phone's cast or "play to" button lists
// it. A video or a song opens in the Media Player, a picture in the Viewer; the
// phone's pause, seek and volume reach them, and the phone sees where they are.
// The first time an address plays here it is asked, as Nearby asks before a file;
// a yes holds for that address until sign-out. Off by default, on until turned
// off or sign-out, its port (53320/tcp, and 1900/udp for being found) open in
// the firewall only while it is on.
import Quickshell
import Quickshell.Io
import QtQuick
import qs.Common
import qs.Services
import "../Common/ToolPath.js" as ToolPath

Singleton {
    id: root
    readonly property string tool: ToolPath.of(Quickshell.env("SHANI_TVRECEIVE_TOOL"), "tvreceive.py")
    readonly property string firewallCmd: Quickshell.env("SHANI_FIREWALL_CMD") || "firewall-cmd"
    readonly property int port: parseInt(Quickshell.env("SHANI_TVRECEIVE_PORT") || "53320")

    property bool on: false                 // listening (the bridge said ready)
    property string name: ""                // the name phones see
    property string note: ""                // the last problem, for Settings
    property var allowed: ({})              // { address: true } said yes to, this session
    property var pending: null              // { uri, title, mime, from } waiting for a yes
    property string uri: ""                 // what plays from a phone now
    property string from: ""
    property string title: ""
    readonly property bool playing: uri !== "" && PlayQueue.current === uri

    function setOn(want) {
        if (want) {
            root.note = "";
            firewall.want = true;
            firewall.command = ["sh", "-c", '"$1" --state >/dev/null 2>&1 || exit 0; "$1" --add-port="$2"/tcp --add-port=1900/udp', "sh", root.firewallCmd, String(root.port)];
            firewall.running = true;
        } else {
            firewall.want = false;
            bridge.running = false;
        }
    }
    readonly property string askApp: Tr.t("Play on this computer")
    function allow(yes) {
        const p = root.pending;
        root.pending = null;
        Notifs.dismissApp(root.askApp);      // answered here or in Settings: the ask goes
        if (!p || !yes) return;
        const a = Object.assign({}, root.allowed);
        a[p.from] = true;
        root.allowed = a;
        root.open(p);
    }
    function open(p) {
        root.uri = p.uri; root.from = p.from; root.title = p.title || "";
        const label = p.title || Tr.t("From %1").arg(p.from);
        if (String(p.mime).startsWith("image/") || /\.(jpe?g|png|gif|webp)(\?|$)/i.test(p.uri)) {
            // the Viewer opens files: the picture is fetched first (100 MB at most), into the runtime folder
            fetch.command = ["python3", "-c", "import os,sys,time,urllib.request\n"
                + "u,ext=sys.argv[1],sys.argv[2]; d=os.path.join(os.environ.get('XDG_RUNTIME_DIR','/tmp'),'shani-received'); os.makedirs(d,exist_ok=True)\n"
                + "f=os.path.join(d,'picture-%d.%s'%(time.time()*1000,ext)); r=urllib.request.urlopen(u,timeout=30); b=r.read(104857601)\n"
                + "if len(b)>104857600: sys.exit(1)\n"
                + "open(f,'wb').write(b); print(f)",
                p.uri, (/(png|gif|webp)/i.exec(p.mime + p.uri) || ["jpg"])[0].toLowerCase()];
            fetch.running = true;
            return;
        }
        PlayQueue.playStream(p.uri, label, "");
        PlayQueue.shown = true;
    }
    Process {
        id: fetch
        stdout: StdioCollector { onStreamFinished: if (text.trim() !== "") Viewer.open(text.trim()) }
    }

    Process {
        id: firewall
        property bool want: false
        stderr: StdioCollector { id: fwErr }
        onExited: code => {
            if (!firewall.want) return;
            if (code === 0) bridge.running = true;
            else root.note = Tr.t("The firewall was not opened, so phones cannot reach this computer") + (fwErr.text.trim() ? ": " + fwErr.text.trim().split("\n").pop() : "");
        }
    }
    Process {
        id: bridge
        // named as Settings › About names the computer (its pretty name first)
        command: ["sh", "-c", 'n=$(hostnamectl hostname --pretty 2>/dev/null); [ -n "$n" ] || n=$(hostnamectl hostname 2>/dev/null || cat /etc/hostname 2>/dev/null); exec python3 "$1" serve --name "${n:-Shani OS}"', "sh", root.tool]
        stdinEnabled: true
        onRunningChanged: if (!running) {
            root.on = false;
            root.pending = null;
            root.allowed = ({});
            closeFw.running = true;
        }
        stdout: SplitParser {
            onRead: line => {
                let m;
                try { m = JSON.parse(line); } catch (e) { return; }
                if (m.type === "ready") { root.on = true; root.name = m.name; }
                else if (m.type === "error") root.note = m.error;
                else if (m.type === "open") {
                    if (root.allowed[m.from]) root.open(m);
                    else { root.pending = m; ask.offer(m); }
                } else if (!root.playing) {
                    return;                    // controls only reach what a phone started
                } else if (m.type === "play") PlayQueue.playRequested();
                else if (m.type === "pause") PlayQueue.pauseRequested();
                else if (m.type === "stop") PlayQueue.stop();
                else if (m.type === "seek") PlayQueue.seekRequested(m.position);
                else if (m.type === "volume") PlayQueue.volume = m.value / 100;
                else if (m.type === "mute") PlayQueue.muted = !!m.on;
            }
        }
    }
    Process {
        id: closeFw
        command: ["sh", "-c", '"$1" --state >/dev/null 2>&1 || exit 0; "$1" --remove-port="$2"/tcp --remove-port=1900/udp', "sh", root.firewallCmd, String(root.port)]
    }
    // the Media Player's state, back to the phone, while something of the phone's plays
    Timer {
        interval: 1000
        repeat: true
        running: root.on && root.playing
        onTriggered: bridge.write(JSON.stringify({ op: "state", status: PlayQueue.playing ? "playing" : "paused",
                                                   position: PlayQueue.position, duration: PlayQueue.duration,
                                                   volume: Math.round(PlayQueue.volume * 100), mute: PlayQueue.muted }) + "\n")
    }
    onPlayingChanged: if (!playing && on && uri !== "") {
        bridge.write(JSON.stringify({ op: "state", status: "stopped", position: 0 }) + "\n");
        uri = "";
    }
    // asked as a notification with Play and Not now (Settings › Sharing has the same)
    Process {
        id: ask
        function offer(m) {
            if (running) return;
            command = ["notify-send", "-a", root.askApp, "-i", "video-display", "-u", "critical", "-w",
                       "-A", "play=" + Tr.t("Play"), "-A", "no=" + Tr.t("Not now"),
                       Tr.t("%1 wants to play on this computer").arg(m.from), m.title || m.uri.split("/").pop()];
            running = true;
        }
        stdout: StdioCollector { onStreamFinished: if (root.pending) root.allow(text.trim() === "play") }
    }
}
