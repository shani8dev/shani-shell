pragma Singleton

// The files the person opened lately, newest first: the desktop's shared
// recently-used.xbel (GTK and most apps write it; GTK appends, so file order is
// oldest first). One reader for the whole shell: the launcher and the overview
// search used to parse it separately, and the overview's copy lost the sort and
// showed the ten oldest files.
//
//   RecentFiles.files   [{ path, name, when, app }], newest first, at most 40
import Quickshell
import Quickshell.Io
import QtQuick

Singleton {
    id: root
    readonly property int limit: 40
    property var files: []

    /// Parse recently-used.xbel text into [{ path, name, when, app }], newest first.
    function parse(raw) {
        const out = [];
        // one pass over the file: dates are on the bookmark element, the app
        // that opened it (when the writer recorded one) is in its metadata, so
        // the first application after a bookmark is that bookmark's. (Copying
        // the rest of the file per bookmark made this quadratic: hundreds of
        // milliseconds on the GUI thread for an 800-entry file.)
        const re = /<bookmark\s[^>]*>|<bookmark:application\b[^>]*\bname="([^"]+)"/g;
        let m, cur = null;
        while ((m = re.exec(raw)) !== null) {
            if (m[1] !== undefined) {
                if (cur && cur.app === "") cur.app = m[1];
                continue;
            }
            const tag = m[0];
            const href = tag.match(/href="file:\/\/([^"]+)"/);
            if (!href) { cur = null; continue; }
            const when = (tag.match(/\bmodified="([^"]+)"/) || tag.match(/\badded="([^"]+)"/)
                          || tag.match(/\bvisited="([^"]+)"/) || [])[1] || "";
            const path = decodeURIComponent(href[1]);
            cur = { path: path, name: path.split("/").pop(), when: when, app: "" };
            out.push(cur);
        }
        // ISO-8601 timestamps sort as strings
        return out.sort((a, b) => a.when < b.when ? 1 : (a.when > b.when ? -1 : 0)).slice(0, root.limit);
    }

    FileView {
        path: (Quickshell.env("XDG_DATA_HOME") || Quickshell.env("HOME") + "/.local/share") + "/recently-used.xbel"
        watchChanges: true
        printErrors: false
        onFileChanged: reload()
        onLoaded: root.files = root.parse(text())
    }
}
