pragma Singleton
// Downloads: one queue for everything the shell fetches from the web - a link
// pasted or dropped in the Downloads window, a link dropped on a folder in
// Files, a podcast episode, "download that" asked of Chronoa. bridge/fetch.py
// does the work: aria2c for a file (resumes after a pause or a restart), yt-dlp
// for a video page (the picture and sound, or the sound only). Two run at once;
// the rest wait their turn. The list is kept across restarts (what was running
// comes back paused), and a finished one says so with a notification that
// opens it.
import Quickshell
import Quickshell.Io
import QtQuick
import qs.Common
import "../Common/ToolPath.js" as ToolPath

Singleton {
    id: root
    readonly property string tool: ToolPath.of(Quickshell.env("SHANI_FETCH_TOOL"), "fetch.py")
    readonly property string folder: (Quickshell.env("XDG_DOWNLOAD_DIR") || ((Quickshell.env("HOME") || "") + "/Downloads"))
    readonly property int parallel: 2

    // [{ id, url, dir, name, audio, owner, state, done, total, speed, eta, path, error, added }]
    // state: queued | running | paused | done | failed
    property var items: []
    readonly property int running: items.filter(i => i.state === "running").length
    readonly property int waiting: items.filter(i => i.state === "queued").length
    property string lastError: ""          // why the last add was refused (the window shows it)
    // what the tests read (shell.qml's state)
    readonly property var summary: items.map(i => ({ id: i.id, name: i.name, state: i.state, done: i.done, total: i.total, path: i.path, error: i.error, owner: i.owner }))

    function isLink(t) { return /^https?:\/\/[^\s\/]+/i.test(String(t || "").trim()); }

    // opts: { dir, name, audio, owner }; returns the new id, or "" (lastError says why)
    function add(url, opts) {
        const u = String(url || "").trim();
        opts = opts || {};
        if (!root.isLink(u)) { root.lastError = Tr.t("Only web links (http or https) can be downloaded"); return ""; }
        root.lastError = "";
        const id = "d" + Date.now().toString(36) + Math.floor(Math.random() * 1e4).toString(36);
        root.items = [{ id: id, url: u, dir: opts.dir || root.folder, name: opts.name || "", audio: !!opts.audio,
                        owner: opts.owner || "", state: "queued", done: 0, total: 0, speed: 0, eta: -1,
                        path: "", error: "", added: Date.now() }].concat(root.items);
        root.save();
        root.pump();
        return id;
    }
    function find(id) { return root.items.find(i => i.id === id) || null; }
    function update(id, fields) {
        root.items = root.items.map(i => i.id === id ? Object.assign({}, i, fields) : i);
    }
    function pause(id) {
        const j = root.jobs[id];
        if (j) { j.pausing = true; j.signal(15); }
        else if ((root.find(id) || {}).state === "queued") { root.update(id, { state: "paused" }); root.save(); }
    }
    function resume(id) {
        const i = root.find(id);
        if (!i || i.state === "running" || i.state === "done") return;
        root.update(id, { state: "queued", error: "" });
        root.save();
        root.pump();
    }
    function retry(id) { root.resume(id); }
    // stopped, and what had arrived is thrown away (a finished file is kept: remove() just forgets it)
    function cancel(id) {
        const i = root.find(id);
        if (!i) return;
        const j = root.jobs[id];
        if (j) { j.cancelling = true; j.signal(15); return; }
        root.dropPartial(i);
        root.items = root.items.filter(x => x.id !== id);
        root.save();
    }
    function remove(id) {
        const i = root.find(id);
        if (i && i.state !== "done") return root.cancel(id);
        root.items = root.items.filter(x => x.id !== id);
        root.save();
    }
    function clearFinished() { root.items = root.items.filter(i => i.state !== "done"); root.save(); }
    function open(id) { const i = root.find(id); if (i && i.path) Qt.openUrlExternally("file://" + i.path); }
    function showInFolder(id) {
        const i = root.find(id);
        if (i) Files.show(i.path ? i.path.replace(/\/[^\/]*$/, "") : i.dir);
    }
    function dropPartial(i) {
        if (!i.name || i.state === "done") return;
        Quickshell.execDetached(["sh", "-c", 'cd "$1" 2>/dev/null && rm -f -- "$2" "$2.aria2" "$2.part"', "sh", i.dir, i.name]);
    }

    // ---- the jobs: one bridge per running download ------------------------------
    property var jobs: ({})               // id -> Process
    function pump() {
        let free = root.parallel - Object.keys(root.jobs).length;
        // oldest first: the list is newest first
        const queued = root.items.filter(i => i.state === "queued").slice().reverse();
        for (const i of queued) {
            if (free <= 0) break;
            root.startJob(i);
            free--;
        }
    }
    function startJob(i) {
        const args = ["python3", root.tool, "get", i.url, i.dir];
        if (i.audio) args.push("--audio");
        if (i.name) args.push("--name", i.name);
        const p = jobComp.createObject(root, { itemId: i.id });
        const j = Object.assign({}, root.jobs); j[i.id] = p; root.jobs = j;
        root.update(i.id, { state: "running", error: "" });
        p.command = args;
        p.running = true;
    }
    function event(id, m) {
        if (m.event === "start")
            root.update(id, { name: m.name || "", total: m.total || 0 });
        else if (m.event === "progress")
            root.update(id, { done: m.done || 0, total: m.total || 0, speed: m.speed || 0, eta: m.eta === undefined ? -1 : m.eta });
        else if (m.event === "done") {
            root.update(id, { state: "done", path: m.path || "", speed: 0, eta: 0 });
            const i = root.find(id);
            if (i && i.owner === "")
                root.tell(Tr.t("Downloaded"), (i.path || "").split("/").pop(), i.path);
        } else if (m.event === "error") {
            root.update(id, { state: "failed", error: m.error || Tr.t("The download stopped"), speed: 0 });
            const i = root.find(id);
            if (i && i.owner === "")
                root.tell(Tr.t("Download failed"), (i.name || i.url) + " — " + i.error, "");
        } else if (m.event === "paused")
            root.update(id, { state: "paused", speed: 0 });
    }
    function finished(id, p) {
        const j = Object.assign({}, root.jobs); delete j[id]; root.jobs = j;
        const i = root.find(id);
        if (i && p.cancelling) {
            root.dropPartial(i);
            root.items = root.items.filter(x => x.id !== id);
        } else if (i && i.state === "running")
            root.update(id, { state: p.pausing ? "paused" : "failed", error: p.pausing ? "" : (i.error || Tr.t("The download stopped")), speed: 0 });
        root.save();
        p.destroy();
        root.pump();
    }
    property Component jobComp: Component {
        Process {
            id: job
            property string itemId: ""
            property bool pausing: false
            property bool cancelling: false
            stdout: SplitParser {
                onRead: line => {
                    let m;
                    try { m = JSON.parse(line); } catch (e) { return; }
                    root.event(job.itemId, m);
                }
            }
            onExited: root.finished(job.itemId, job)
        }
    }

    function tell(title, body, path) {
        const args = ["notify-send", "-a", Tr.t("Downloads"), "-i", "folder-download"];
        if (path) args.push("-A", "open=" + Tr.t("Open"), "-A", "folder=" + Tr.t("Show in folder"));
        notify.path = path;
        notify.command = args.concat([title, body]);
        notify.running = true;
    }
    Process {
        id: notify
        property string path: ""
        stdout: StdioCollector {
            onStreamFinished: {
                const a = text.trim();
                if (a === "open" && notify.path) Qt.openUrlExternally("file://" + notify.path);
                else if (a === "folder" && notify.path) Files.show(notify.path.replace(/\/[^\/]*$/, ""));
            }
        }
    }

    // ---- kept across restarts --------------------------------------------------
    function save() {
        store.setText(JSON.stringify(root.items.map(i => Object.assign({}, i, { speed: 0 }))));
    }
    FileView {
        id: store
        path: Quickshell.statePath("downloads.json")
        printErrors: false               // none yet: nothing downloaded
        onLoaded: {
            try {
                const list = JSON.parse(text());
                if (Array.isArray(list))
                    root.items = list.map(i => Object.assign({}, i, { state: i.state === "running" ? "paused" : i.state, speed: 0 }));
                root.pump();
            } catch (e) {}
        }
    }
}
