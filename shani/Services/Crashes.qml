pragma Singleton
// "Files stopped unexpectedly": an app of this person's that crashed is said by
// name, once. systemd-coredump records each crash in the journal (MESSAGE_ID
// below); one journalctl follows those entries for this user's own programs -
// no poll, nothing at rest. Settings > Notifications, "Tell me when an app
// crashes", turns it off.
import Quickshell
import Quickshell.Io
import QtQuick
import qs.Common

Singleton {
    id: root
    // systemd's catalog id for "process dumped core"
    readonly property string messageId: "fc2e22bc6ee647b6b90729ab34a250b1"
    readonly property bool wanted: Settings.loaded && Settings.data.crashNotices !== false
    property var last: null               // { app, signal, at } - the last one told (the tests read it)
    property var _told: ({})              // app -> when it was last told: a crash loop is one notice a minute

    function nameOf(comm, exe) {
        const id = String(comm || exe || "").split("/").pop();
        const e = id ? (DesktopEntries.byId(id) || DesktopEntries.heuristicLookup(id)) : null;
        return e ? e.name : id;
    }
    function crashed(entry) {
        const app = root.nameOf(entry.COREDUMP_COMM, entry.COREDUMP_EXE);
        if (!app)
            return;
        const now = Date.now();
        if (root._told[app] && now - root._told[app] < 60000)
            return;
        root._told[app] = now;
        root.last = { app: app, signal: entry.COREDUMP_SIGNAL_NAME || "", at: now };
        Quickshell.execDetached(["notify-send", "-a", Tr.t("System"), "-i", "dialog-warning",
            Tr.t("%1 stopped unexpectedly").arg(app),
            Tr.t("It closed after an error. Opening it again usually works.")]);
    }

    Process {
        running: root.wanted
        command: Quickshell.env("SHANI_CRASH_FEED")
            ? ["sh", "-c", Quickshell.env("SHANI_CRASH_FEED")]
            : ["sh", "-c", 'exec journalctl -f -n 0 -o json MESSAGE_ID="$1" COREDUMP_UID="$(id -u)"', "sh", root.messageId]
        stdout: SplitParser {
            onRead: line => {
                let e;
                try { e = JSON.parse(line); } catch (err) { return; }
                root.crashed(e);
            }
        }
    }
}
