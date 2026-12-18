pragma Singleton
// What each workspace looks like, for the left rail's tiles and their hover
// preview: a small picture of a screen's active workspace (grim over
// wlr-screencopy, as WindowPreview does), taken a moment after its windows
// change. Niri draws only the workspace in view, so a workspace left behind
// keeps the last picture taken of it - what it looked like when you left it.
// Nothing is taken while nothing changes (idle-cost), while locked, or while
// the overview is open (it would picture the overview).
import Quickshell
import Quickshell.Io
import QtQuick
import qs.Common

Singleton {
    id: root
    readonly property string dir: (Quickshell.env("XDG_RUNTIME_DIR") || "/tmp") + "/shani-shell-workspaces"
    property var shots: ({})          // workspace id -> file:// url (with a version, so the image reloads)
    property int version: 0
    function shotOf(ws) { return ws ? (root.shots[ws.id] || "") : ""; }

    // a change settles before the picture: a window opening animates for a moment
    Timer { id: settle; interval: 900; onTriggered: root.takeAll() }
    function poke() { if (Settings.data.leftRail) settle.restart(); }
    Connections {
        target: Niri
        function onWindowsChanged() { root.poke(); }
        function onWorkspacesChanged() { root.poke(); }
        function onFocusedWindowIdChanged() { root.poke(); }
        function onOverviewOpenChanged() { root.poke(); }
    }

    property var queue: []
    function takeAll() {
        if (Lock.locked || Niri.overviewOpen)
            return;
        const q = [];
        for (const s of Quickshell.screens) {
            const ws = Niri.workspacesOn(s.name).find(w => w.is_active);
            if (ws)
                q.push({ output: s.name, id: ws.id });
        }
        root.queue = q;
        root.next();
    }
    function next() {
        if (grab.running || !root.queue.length)
            return;
        const job = root.queue[0];
        root.queue = root.queue.slice(1);
        grab.job = job;
        grab.command = ["sh", "-c", 'mkdir -p "$1" && grim -o "$2" -s 0.2 -l 1 "$3.tmp" 2>/dev/null && mv "$3.tmp" "$3" && printf ok',
            "sh", root.dir, job.output, root.dir + "/ws-" + job.id + ".png"];
        grab.running = true;
    }
    Process {
        id: grab
        property var job: null
        stdout: StdioCollector {
            onStreamFinished: {
                if (text.trim() !== "ok" || !grab.job)
                    return;
                root.version++;
                const o = Object.assign({}, root.shots);
                o[grab.job.id] = "file://" + root.dir + "/ws-" + grab.job.id + ".png?v=" + root.version;
                // workspaces niri has dropped take their pictures with them
                const live = new Set(Niri.workspaces.map(w => String(w.id)));
                for (const k of Object.keys(o))
                    if (!live.has(String(k)))
                        delete o[k];
                root.shots = o;
            }
        }
        onExited: Qt.callLater(root.next)
    }
}
