pragma Singleton
// Paint: the shell's own drawing and picture editor (Modules/Paint). This holds
// what is open - the file, its size, whether it changed - and the commands the
// window carries out on its canvas, so the launcher, the Image Viewer's "Edit",
// Files' "Open with" and the IPC all reach the same picture. The drawing itself
// is the window's: a raster canvas, with undo.
import Quickshell
import QtQuick
import qs.Common

Singleton {
    id: root
    property string file: ""              // what is open ("" for a new picture)
    property int width: 0
    property int height: 0
    property bool dirty: false
    property int undoCount: 0
    property int redoCount: 0
    property string saved: ""             // the last file written
    property string error: ""
    property string tool: "pen"           // pen | highlighter | eraser | line | arrow | rect | ellipse | fill | text | crop
    property color colour: "#e8453c"
    property int size: 6
    readonly property var palette: ["#000000", "#ffffff", "#7f7f7f", "#e8453c", "#f29a2e", "#f5d327",
                                    "#45b04a", "#2b9be0", "#3a5bd9", "#8e4fd1", "#e05fa8", "#8b5a2b"]
    readonly property var formats: /\.(png|jpe?g|webp|bmp)$/i

    // what the window does; it connects to these
    signal newRequested(int w, int h)
    signal openRequested(string path)
    signal strokeRequested(string tool, var points, color colour, int size)
    signal fillRequested(int x, int y, color colour)
    signal textRequested(int x, int y, string text, color colour, int size)
    signal cropRequested(int x, int y, int w, int h)
    signal rotateRequested(int quarterTurns)
    signal flipRequested(bool horizontal)
    signal resizeRequested(int w, int h)
    signal undoRequested()
    signal redoRequested()
    signal saveRequested(string path)

    // the last new/open asked for: the window is made on first use, after the
    // signal has gone, and does this when it is ready
    property var request: null
    function show() { Ui.closeAll(); Ui.paint = true; }
    function newPicture(w, h) {
        root.file = ""; root.error = ""; root.saved = "";
        const W = Math.max(1, Math.min(8000, w || 1280)), H = Math.max(1, Math.min(8000, h || 800));
        root.request = { kind: "new", w: W, h: H };
        root.show();
        root.newRequested(W, H);
    }
    function open(path) {
        const p = String(path || "").replace(/^file:\/\//, "");
        if (p === "") { root.show(); return; }
        if (!root.formats.test(p)) { root.error = Tr.t("Paint opens PNG, JPEG, WebP and BMP pictures"); return; }
        root.error = ""; root.saved = "";
        root.request = { kind: "open", path: decodeURIComponent(p) };
        root.show();
        root.openRequested(decodeURIComponent(p));
    }
    // save over the file it came from, or (a new picture) into Pictures
    function save(path) {
        const p = String(path || "") || root.file
            || ((Quickshell.env("XDG_PICTURES_DIR") || (Quickshell.env("HOME") || "") + "/Pictures") + "/Drawing " + Qt.formatDateTime(new Date(), "yyyy-MM-dd HH.mm.ss") + ".png");
        if (!root.formats.test(p)) { root.error = Tr.t("Save as .png, .jpg, .webp or .bmp"); return; }
        root.error = "";
        root.saveRequested(p);
    }
}
