pragma Singleton
// niri's own event stream ($NIRI_SOCKET, "EventStream"): workspaces, windows,
// focus, keyboard layouts and overview, pushed as they change — no polling.
// This one long-lived connection is the only socket the shell holds; every
// query (windowList, workspaces, focused window) is answered from it.
//
// Actions go through `niri msg action`, the same path a keybind uses — one
// short-lived process per action, only when the person (or a script) asks
// for one. Measured (idle-cost trace, dev/shell-test.sh): at rest the shell
// spawns zero niri processes, and an action is a few ms of fork+exec of a
// small binary. niri's socket takes one request per connection, so a shared
// connection would need a serialising queue plus reconnect handling for no
// idle benefit — measured and left as is (2026-11).
import Quickshell
import Quickshell.Io
import QtQuick
import qs.Common
import "ShellApps.js" as ShellApps

Singleton {
    id: root

    readonly property bool available: Quickshell.env("NIRI_SOCKET") !== ""
    property var workspaces: []          // sorted by output, then idx
    property var windows: ({})           // id -> window
    signal windowOpened(var window)
    property var focusedWindowId: null
    readonly property var focusedWindow: focusedWindowId === null ? null : (windows[focusedWindowId] || null)
    // the focused window's title, kept current also through title-only changes
    // (which leave `windows` itself alone - see handle())
    property string focusedTitle: ""
    onFocusedWindowChanged: focusedTitle = focusedWindow ? (focusedWindow.title || "") : ""
    signal windowTitleChanged(var id, string title)
    readonly property string focusedOutput: {
        const ws = workspaces.find(w => w.is_focused);
        return ws ? ws.output : "";
    }
    property var layouts: []
    property int layoutIndex: 0
    readonly property string layout: layouts[layoutIndex] || ""
    property bool overviewOpen: false
    signal screenshotSaved(string path)
    signal configLoaded(bool failed)
    property var focusOrder: []          // window ids, most recently focused first

    // One of the shell's own app windows (they all arrive as "org.quickshell"):
    // it is given the id of its desktop entry, by its title (ShellApps.js)
    function own(w) {
        if (w.app_id !== "org.quickshell")
            return w;
        const id = ShellApps.idFor(w.title);
        return Object.assign({}, w, { shell: true }, id ? { app_id: id } : {});
    }
    // the window of one of the shell's apps, to bring it forward when it is asked for again
    function appWindow(id) { return mru().find(w => w.app_id === id) || null; }
    function raiseApp(id) { const w = appWindow(id); if (w) focusWin(w); }
    function mru() {
        const seen = new Set(focusOrder.filter(id => windows[id]));
        const rest = Object.keys(windows).map(Number).filter(id => !seen.has(id));
        return [...seen, ...rest].map(id => windows[id]);
    }
    function workspaceLabel(id) {
        const w = workspaces.find(x => x.id === id);
        return w ? (w.name || "Workspace " + w.idx) : "";
    }
    onFocusedWindowIdChanged: {
        if (focusedWindowId !== null)
            focusOrder = [focusedWindowId].concat(focusOrder.filter(id => id !== focusedWindowId)).slice(0, 64);
    }

    // hidden workspace names + hide-empty (niri-workspaces). The focused
    // workspace is always kept — an operator on an invisible workspace with
    // no way back is worse than a spare dot.
    readonly property var hiddenWorkspaceNames: ["minimised"].concat(Settings.data.hiddenWorkspaces || [])
    readonly property bool hideEmptyWorkspaces: Settings.data.hideEmptyWorkspaces !== false
    // keepEmpty: a place to send a window to (the window menu) wants the empty
    // ones too - the bar leaves them out when hideEmptyWorkspaces is on
    function workspacesOn(output, keepEmpty) {
        return workspaces.filter(w => {
            if (w.output !== output) return false;
            if (w.is_active || w.is_focused) return true;
            if (hiddenWorkspaceNames.indexOf(w.name) >= 0) return false;
            if (hideEmptyWorkspaces && !keepEmpty && w.active_window_id === null) return false;
            return true;
        });
    }

    // ---- minimise and show desktop (niri has neither) ------------------------
    // A minimised window lives on a workspace named "minimised": the empty one
    // niri always keeps at the end, named the first time (set-workspace-name),
    // so the workspaces before it keep their numbers. The bar, the dock and
    // Alt+Tab treat it as hidden; activating a window there brings it back to
    // the workspace in front of you.
    readonly property string hiddenName: "minimised"
    readonly property var hiddenWorkspace: workspaces.find(w => w.name === hiddenName) || null
    function isMinimised(w) { return !!w && hiddenWorkspace !== null && w.workspace_id === hiddenWorkspace.id; }
    readonly property var minimised: Object.values(windows).filter(w => isMinimised(w))
    function minimise(id) {
        if (hiddenWorkspace) {
            action("move-window-to-workspace", "--window-id", id, "--focus", "false", hiddenName);
            return;
        }
        // naming is not instant: windows put away in the same moment (show
        // desktop) all go to the workspace chosen for the first
        if (pendingIdx < 0) {
            const ws = workspaces.filter(w => w.output === focusedOutput).sort((a, b) => a.idx - b.idx);
            const last = ws[ws.length - 1];
            if (!last) return;
            pendingIdx = last.idx;
            pendingReset.restart();
            Quickshell.execDetached(["sh", "-c", 'niri msg action move-window-to-workspace --window-id "$1" --focus false "$2" && niri msg action set-workspace-name --workspace "$2" "$3"',
                                     "sh", String(id), String(pendingIdx), hiddenName]);
            return;
        }
        action("move-window-to-workspace", "--window-id", id, "--focus", "false", pendingIdx);
    }
    property int pendingIdx: -1
    Timer { id: pendingReset; interval: 1500; onTriggered: root.pendingIdx = -1 }
    function restore(id) {
        const here = workspaces.find(w => w.is_focused);
        if (here)
            action("move-window-to-workspace", "--window-id", id, "--focus", "true", here.idx);
        action("focus-window", "--id", id);
    }
    // every activation of a window goes through here: a minimised one comes back
    // the window of the app a notification came from (its desktop entry, or its
    // name), the most recently used first
    function windowOfApp(entry, name) {
        const keys = [entry, name].map(k => String(k || "").toLowerCase().replace(/\.desktop$/, "")).filter(k => k !== "");
        return mru().find(w => {
            const id = String(w.app_id || "").toLowerCase();
            return keys.some(k => id === k || id.endsWith("." + k) || k.endsWith("." + id));
        }) || null;
    }
    function focusWin(w) {
        if (isMinimised(w)) restore(w.id);
        else action("focus-window", "--id", w.id);
    }
    // show the desktop: this workspace's windows away; again, the same ones back
    property var desktopShown: []        // window ids put away by show desktop
    function showDesktop() {
        const back = desktopShown.filter(id => windows[id] && isMinimised(windows[id]));
        if (back.length) {
            back.forEach(id => restore(id));
            desktopShown = [];
            return;
        }
        const here = workspaces.find(w => w.is_focused);
        const ids = Object.values(windows).filter(w => here && w.workspace_id === here.id).map(w => w.id);
        ids.forEach(id => minimise(id));
        desktopShown = ids;
    }

    // ---- on every workspace (a Picture-in-Picture video, a call): niri keeps a
    // window on one workspace, so a pinned one floats and is carried to each
    // workspace as it is shown. Videos' own PiP windows are pinned as they open.
    property var pinned: []              // window ids
    readonly property var pipTitle: /^picture.in.picture$/i
    function isPinned(id) { return pinned.indexOf(id) >= 0; }
    function togglePinned(id) {
        if (isPinned(id)) {
            pinned = pinned.filter(x => x !== id);
            return;
        }
        pinned = pinned.concat([id]);
        const w = windows[id];
        if (w && !w.is_floating)
            action("move-window-to-floating", "--id", id);
    }
    // whichever event says so (a workspace focused, one moved, a monitor focused)
    readonly property var focusedWorkspaceId: { const w = workspaces.find(x => x.is_focused); return w ? w.id : null; }
    onFocusedWorkspaceIdChanged: if (pinned.length) carryPinned()
    function carryPinned() {
        const here = workspaces.find(w => w.is_focused);
        if (!here || here.name === hiddenName)
            return;
        for (const id of pinned) {
            const w = windows[id];
            if (w && w.workspace_id !== here.id && !isMinimised(w))
                action("move-window-to-workspace", "--window-id", id, "--focus", "false", here.idx);
        }
    }

    // ---- windows by name (for scripts, automations, Chronoa, and a phone over
    // SSH - after niri-remote and the niri-ipc agent skill): a loose match on
    // the title or app id, the one in front of you first, then the most recent
    function findWindows(q) {
        const t = (q || "").toLowerCase().trim();
        if (!t) return [];
        const here = workspaces.find(w => w.is_focused);
        const hit = mru().filter(w => (w.title || "").toLowerCase().includes(t) || (w.app_id || "").toLowerCase().includes(t));
        return hit.filter(w => here && w.workspace_id === here.id).concat(hit.filter(w => !here || w.workspace_id !== here.id));
    }
    // to: a workspace number (on the window's monitor), a monitor's name, or a workspace's name
    function moveWindowTo(w, to) {
        const outs = [...new Set(workspaces.map(x => x.output))];
        if (/^\d+$/.test(to))
            action("move-window-to-workspace", "--window-id", w.id, "--focus", "false", to);
        else if (outs.indexOf(to) >= 0)
            action("move-window-to-monitor", "--id", w.id, to);
        else
            action("move-window-to-workspace", "--window-id", w.id, "--focus", "false", to);
    }

    // ---- swap what two monitors show (niri-remote's): the workspace in front on
    // each changes places, and each column is snapped to the nearest of the usual
    // widths of its new screen, so a half stays a half from an ultrawide to a 16:9
    function snapWidth(px, screenPx) {
        const r = px / Math.max(1, screenPx) * 100;
        return r > 85 ? 100 : r > 60 ? 66.667 : r > 40 ? 50 : r > 28 ? 33.333 : 25;
    }
    function swapMonitors(outputWidths) {
        const outs = [...new Set(workspaces.map(x => x.output))];
        if (outs.length < 2)
            return false;
        const a = focusedOutput || outs[0], b = outs.find(o => o !== a);
        const wa = workspaces.find(w => w.output === a && w.is_active), wb = workspaces.find(w => w.output === b && w.is_active);
        if (!wa || !wb)
            return false;
        const widths = [];
        for (const w of Object.values(windows)) {
            const from = w.workspace_id === wa.id ? a : w.workspace_id === wb.id ? b : "";
            if (from && !w.is_floating && w.layout && w.layout.tile_size)
                widths.push(w.id, snapWidth(w.layout.tile_size[0], outputWidths[from] || 1920).toFixed(3) + "%");
        }
        // b's workspace is named for a moment: unnamed ones are known by number, which the move shifts
        Quickshell.execDetached(["sh", "-c", 'a=$1 b=$2 old=$3 keep=$4; shift 4
            niri msg action focus-monitor "$b" && niri msg action set-workspace-name shani-swap
            niri msg action focus-monitor "$a" && niri msg action move-workspace-to-monitor "$b"
            niri msg action move-workspace-to-monitor --reference shani-swap "$a"
            if [ -n "$old" ]; then niri msg action set-workspace-name --workspace shani-swap "$old"; else niri msg action unset-workspace-name shani-swap; fi
            while [ $# -ge 2 ]; do niri msg action focus-window --id "$1" && niri msg action set-column-width "$2"; shift 2; done
            [ -n "$keep" ] && niri msg action focus-window --id "$keep"; true',
            "sh", a, b, wb.name || "", focusedWindowId === null ? "" : String(focusedWindowId)].concat(widths.map(String)));
        return true;
    }

    function action(...args) {
        Quickshell.execDetached(["niri", "msg", "action", ...args.map(String)]);
    }

    // two windows side by side: each tiled (out of floating) as a half-width
    // column, the other first so `a` lands beside it, `a` focused at the end
    function sideBySide(a, b) {
        if (a === null || b === null || a === undefined || b === undefined || a === b) return false;
        Quickshell.execDetached(["sh", "-c", 'for id in "$2" "$1"; do
                niri msg action focus-window --id "$id" &&
                niri msg action move-window-to-tiling --id "$id" &&
                niri msg action set-column-width 50%; done; true', "sh", String(a), String(b)]);
        return true;
    }

    // stop sharing the screen: every PipeWire screencast niri is making, ended
    // (`niri msg casts` lists them, `stop-cast --session-id` ends one)
    property var lastStoppedCasts: []     // for the tests
    function stopCasts() { castLister.running = true; }
    Process {
        id: castLister
        command: ["niri", "msg", "-j", "casts"]
        stdout: StdioCollector {
            onStreamFinished: {
                const ids = [];
                const walk = v => {
                    if (Array.isArray(v)) v.forEach(walk);
                    else if (v && typeof v === "object")
                        for (const k in v) {
                            if (k === "session_id" && typeof v[k] === "number" && ids.indexOf(v[k]) < 0) ids.push(v[k]);
                            else walk(v[k]);
                        }
                };
                try { walk(JSON.parse(text)); } catch (e) {}
                for (const id of ids)
                    root.action("stop-cast", "--session-id", id);
                root.lastStoppedCasts = ids;
            }
        }
    }

    function findWindow(q) {
        const low = String(q || "").toLowerCase();
        if (!low)
            return null;
        const wins = Object.values(windows);
        let w = wins.find(x => (x.title || "").toLowerCase() === low || (x.app_id || "").toLowerCase() === low);
        if (!w)
            w = wins.find(x => (x.title || "").toLowerCase().indexOf(low) >= 0 || (x.app_id || "").toLowerCase().indexOf(low) >= 0);
        return w || null;
    }

    // named on its own monitor (it is focused first: an index means the focused
    // monitor's); "" takes the name off
    function renameWorkspace(ws, name) {
        const n = String(name || "").trim();
        Quickshell.execDetached(["sh", "-c", 'niri msg action focus-monitor "$1"; niri msg action focus-workspace "$2" && '
            + (n ? 'niri msg action set-workspace-name "$3"' : 'niri msg action unset-workspace-name'),
            "sh", ws.output || "", String(ws.idx), n]);
    }
    function renameWorkspaceAt(idx, name) {
        const ws = workspaces.find(w => w.output === focusedOutput && w.idx === idx);
        if (ws)
            renameWorkspace(ws, name);
    }
    // the windows on a workspace, and "a new workspace" on an output: niri keeps
    // one empty at the end, so that is where a new one is (the dock and the rail)
    function windowsOn(ws) { return ws ? Object.values(windows).filter(x => x.workspace_id === ws.id) : []; }
    function newWorkspaceOn(output) {
        const all = workspacesOn(output, true);       // the empty one at the end is the new one
        const last = all[all.length - 1];
        if (last && windowsOn(last).length === 0)
            focusWorkspace(last);
        else if (last)
            action("focus-workspace", last.idx + 1);
    }
    function focusWorkspace(ws) {
        // niri resolves a named workspace on its own output, so skip the
        // focus-monitor pointer warp for those (niri-workspace-stack)
        const named = isNaN(Number(ws.name));
        if (!named && ws.output !== focusedOutput)
            action("focus-monitor", ws.output);
        action("focus-workspace", named ? ws.name : ws.idx);
    }

    // ---- smart window actions by title (niri-remote style) ----------------
    function closeWindow(q) {
        const w = findWindow(q);
        if (w) action("close-window", "--id", w.id);
        return !!w;
    }
    function fullscreenWindow(q) {
        const w = findWindow(q);
        if (w) action("fullscreen-window", "--id", w.id);
        return !!w;
    }
    function minimiseWindowByTitle(q) {
        const w = findWindow(q);
        if (w) minimise(w.id);
        return !!w;
    }
    function focusWindowByTitle(q) {
        const w = findWindow(q);
        if (w) focusWin(w);
        return !!w;
    }

    function sameButTitle(a, b) {
        return JSON.stringify(Object.assign({}, a, { title: "" })) === JSON.stringify(Object.assign({}, b, { title: "" }));
    }
    function handle(ev) {
        if (ev.WorkspacesChanged) {
            workspaces = ev.WorkspacesChanged.workspaces.slice().sort((a, b) => a.output === b.output ? a.idx - b.idx : (a.output < b.output ? -1 : 1));
        } else if (ev.WorkspaceActivated) {
            const id = ev.WorkspaceActivated.id;
            const target = workspaces.find(w => w.id === id);
            if (!target)
                return;
            workspaces = workspaces.map(w => {
                const c = Object.assign({}, w);
                if (w.output === target.output)
                    c.is_active = w.id === id;
                if (ev.WorkspaceActivated.focused)
                    c.is_focused = w.id === id;
                return c;
            });
        } else if (ev.WorkspaceActiveWindowChanged) {
            const e = ev.WorkspaceActiveWindowChanged;
            workspaces = workspaces.map(w => w.id === e.workspace_id ? Object.assign({}, w, { active_window_id: e.active_window_id }) : w);
        } else if (ev.WorkspaceUrgencyChanged) {
            const e = ev.WorkspaceUrgencyChanged;
            workspaces = workspaces.map(w => w.id === e.id ? Object.assign({}, w, { is_urgent: e.urgent }) : w);
        } else if (ev.WindowsChanged) {
            const m = {};
            let focused = null;
            for (const raw of ev.WindowsChanged.windows) {
                const w = own(raw);
                m[w.id] = w;
                if (w.is_focused)
                    focused = w.id;
            }
            windows = m;
            focusedWindowId = focused;
        } else if (ev.WindowOpenedOrChanged) {
            const w = own(ev.WindowOpenedOrChanged.window);
            if (!windows[w.id]) Qt.callLater(() => root.windowOpened(w));   // a new one (WorkspaceLayout)
            // only the title changed (a terminal's clock, a download's percent):
            // niri sends the whole window again, and a new map wakes every binding
            // on `windows` - measured 290 ms of CPU a second for a title ticking
            // 10 times a second behind other windows. The window is swapped in
            // place instead; what shows a title reads focusedTitle, or looks the
            // window up when it is drawn (Launcher, the dock's menu)
            const old = windows[w.id];
            if (old && old.title !== w.title && sameButTitle(old, w)) {
                windows[w.id] = w;
                if (w.id === focusedWindowId)
                    focusedTitle = w.title || "";
                windowTitleChanged(w.id, w.title || "");
                return;
            }
            if (!windows[w.id] && pipTitle.test(w.title || "") && !isPinned(w.id))
                togglePinned(w.id);
            const m = Object.assign({}, windows);
            m[w.id] = w;
            windows = m;
            if (w.is_focused)
                focusedWindowId = w.id;
        } else if (ev.WindowLayoutsChanged) {
            // a window moved or resized. Floating ones are what the bar and dock
            // step aside for; tiled ones carry pos_in_scrolling_layout / tile_size /
            // tile_pos_in_workspace_view, used by the workspace preview and ribbon
            // viewport indicators. Keep layout for both so scrolling stays cheap.
            let m = null;
            for (const [id, layout] of ev.WindowLayoutsChanged.changes) {
                const w = windows[id];
                if (!w)
                    continue;
                m = m || Object.assign({}, windows);
                m[id] = Object.assign({}, w, { layout: layout });
            }
            if (m)
                windows = m;
        } else if (ev.WindowClosed) {
            const m = Object.assign({}, windows);
            delete m[ev.WindowClosed.id];
            windows = m;
            if (isPinned(ev.WindowClosed.id))
                pinned = pinned.filter(x => x !== ev.WindowClosed.id);
            if (focusedWindowId === ev.WindowClosed.id)
                focusedWindowId = null;
        } else if (ev.WindowUrgencyChanged) {
            // a window asking for attention: its dock tile and workspace dot say so
            const e = ev.WindowUrgencyChanged;
            if (windows[e.id]) {
                const m = Object.assign({}, windows);
                m[e.id] = Object.assign({}, windows[e.id], { is_urgent: e.urgent });
                windows = m;
            }
        } else if (ev.WindowFocusChanged) {
            focusedWindowId = ev.WindowFocusChanged.id;
        } else if (ev.KeyboardLayoutsChanged) {
            layouts = ev.KeyboardLayoutsChanged.keyboard_layouts.names;
            layoutIndex = ev.KeyboardLayoutsChanged.keyboard_layouts.current_idx;
        } else if (ev.KeyboardLayoutSwitched) {
            layoutIndex = ev.KeyboardLayoutSwitched.idx;
        } else if (ev.ScreenshotCaptured) {
            if (ev.ScreenshotCaptured.path)
                screenshotSaved(ev.ScreenshotCaptured.path);
        } else if (ev.ConfigLoaded) {
            // niri read its config again (an include changed): NiriConfig undoes
            // the shell's own write when it failed
            configLoaded(!!ev.ConfigLoaded.failed);
        } else if (ev.OverviewOpenedOrClosed) {
            overviewOpen = ev.OverviewOpenedOrClosed.is_open;
        }
    }

    Socket {
        id: stream
        path: Quickshell.env("NIRI_SOCKET")
        connected: root.available
        onConnectedChanged: {
            if (connected) {
                write('"EventStream"\n');
                flush();
            }
        }
        parser: SplitParser {
            onRead: line => {
                let ev;
                try {
                    ev = JSON.parse(line);
                } catch (e) {
                    return;
                }
                if (!ev.Ok && !ev.Err)
                    root.handle(ev);
            }
        }
    }

    // A window that will not close: the polite `close-window` request is
    // ignored by a frozen app, so this is the person's own "close it anyway",
    // aimed at the focused window's process. The launcher offers it by name.
    // Every shell app window comes from the one org.quickshell process, so
    // SIGKILL on that pid would kill the whole desktop. Hide the owning window
    // instead (its gone() clears that app's Ui flag); kill external apps only.
    function forceCloseFocused() {
        const w = focusedWindow
        if (!w)
            return false
        if (w.shell === true || w.app_id === "org.quickshell") {
            const id = w.app_id !== "org.quickshell" ? w.app_id : ShellApps.idFor(w.title);
            if (Ui.closeAppWindow(id)) return true;
            // no registered window: a polite close still avoids the shared pid
            action("close-window", "--id", w.id);
            return true;
        }
        if (!w.pid)
            return false
        Quickshell.execDetached(["/bin/kill", "-9", String(w.pid)])
        return true
    }

    // niri restarts (config error, crash) close the stream; reconnect.
    Timer {
        interval: 1500
        running: root.available && !stream.connected
        repeat: true
        onTriggered: stream.connected = true
    }
}
