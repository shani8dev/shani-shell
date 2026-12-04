// Paint: draw on a blank picture, or edit one - pen, highlighter, eraser,
// shapes, fill, text; crop, rotate, flip, resize; undo and redo; save as PNG,
// JPEG, WebP or BMP. A raster canvas the size of the picture, shown fitted to
// the window (zoom in and out). Services/Paint holds what is open and carries
// the commands from the launcher, the Image Viewer, Files and the IPC.
import Quickshell
import QtQuick
import QtQuick.Layouts
import qs.Common
import qs.Services

AppWindow {
    id: win
    appName: "Paint"
    doc: Paint.file !== "" ? Paint.file.split("/").pop() : (Paint.width ? Tr.t("New picture") : "")
    visible: Ui.paint
    onGone: Ui.paint = false
    implicitWidth: Theme.px(1100)
    implicitHeight: Theme.px(760)

    property real zoom: 1
    property bool fit: true
    readonly property real shown: fit ? Math.min(1, (stage.width - 24) / Math.max(1, Paint.width), (stage.height - 24) / Math.max(1, Paint.height)) : zoom
    property var undo: []                 // ImageData snapshots, newest last
    property var redo: []
    readonly property int keep: 15

    function ctx() { return board.getContext("2d"); }
    // the canvas has no context until it is on screen (and none for a moment
    // after its size changes): work waits for it
    // ... and while a picture is being put back (undo, crop, a turn): that loads
    // an image first, and what was asked after must not run before it lands
    property var queue: []
    property int busy: 0
    function later(f) {
        if (board.available && win.busy === 0) Qt.callLater(f);
        else win.queue = win.queue.concat([f]);
    }
    function flush() {
        if (!board.available || win.busy > 0) return;
        const q = win.queue;
        win.queue = [];
        for (const f of q) Qt.callLater(f);
    }
    // a picture as it is now: a PNG data URL with its size. (This canvas's
    // ImageData does not carry pixels back through putImageData here; an
    // image drawn with drawImage does.)
    function snapshot() { return { url: board.toDataURL("image/png"), w: Paint.width, h: Paint.height }; }
    property var drawing: ({})            // data URL -> what to draw once it has loaded
    // the canvas at size w x h, then draw(ctx, url) once the snapshot's image is loaded
    function fromSnapshot(snap, w, h, draw) {
        win.busy++;
        Paint.width = w; Paint.height = h;
        board.width = w; board.height = h;
        const d = Object.assign({}, win.drawing); d[snap.url] = draw; win.drawing = d;
        Qt.callLater(() => {
            board.loadImage(snap.url);
            if (board.isImageLoaded(snap.url)) win.imagesLoaded();
        });
    }
    function imagesLoaded() {
        for (const url of Object.keys(win.drawing)) {
            if (!board.isImageLoaded(url)) continue;
            const draw = win.drawing[url];
            const d = Object.assign({}, win.drawing); delete d[url]; win.drawing = d;
            const c = win.ctx();
            c.save();
            c.setTransform(1, 0, 0, 1, 0, 0);
            c.globalCompositeOperation = "source-over"; c.globalAlpha = 1;
            c.clearRect(0, 0, Paint.width, Paint.height);
            draw(c, url);
            c.restore();
            board.unloadImage(url);
            win.shown_();
            win.busy--;
        }
        win.flush();
    }
    function remember() {
        const u = win.undo.concat([win.snapshot()]);
        win.undo = u.length > win.keep ? u.slice(u.length - win.keep) : u;
        win.redo = [];
        Paint.undoCount = win.undo.length; Paint.redoCount = 0;
        Paint.dirty = true;
    }
    function shown_() { board.markDirty(Qt.rect(0, 0, Paint.width, Paint.height)); }

    // ---- the commands -----------------------------------------------------------
    Connections {
        target: Paint
        function onNewRequested(w, h) {
            win.undo = []; win.redo = []; Paint.undoCount = 0; Paint.redoCount = 0; Paint.dirty = false;
            Paint.width = w; Paint.height = h; board.width = w; board.height = h;
            win.later(() => { const c = win.ctx(); c.fillStyle = "#ffffff"; c.fillRect(0, 0, w, h); win.shown_(); });
        }
        function onOpenRequested(path) {
            const url = "file://" + path.split("/").map(encodeURIComponent).join("/");
            win.pendingOpen = { path: path, url: url };
            probe.source = url;               // its size first, then the canvas takes it
        }
        function onStrokeRequested(tool, points, colour, size) { win.later(() => { win.remember(); win.drawStroke(tool, points, colour, size); win.shown_(); }); }
        function onFillRequested(x, y, colour) { win.later(() => { win.remember(); win.flood(x, y, colour); win.shown_(); }); }
        function onTextRequested(x, y, text, colour, size) { win.later(() => { win.remember(); win.drawText(x, y, text, colour, size); win.shown_(); }); }
        function onCropRequested(x, y, w, h) { win.later(() => win.crop(x, y, w, h)); }
        function onRotateRequested(q) { win.later(() => { win.remember(); win.transformed((q % 4 + 4) % 4, false, false); }); }
        function onFlipRequested(h) { win.later(() => { win.remember(); win.transformed(0, h, !h); }); }
        function onResizeRequested(w, h) { win.later(() => { win.remember(); win.scaledTo(Math.max(1, w), Math.max(1, h)); }); }
        function onUndoRequested() { win.later(() => { win.step(true); }); }
        function onRedoRequested() { win.later(() => { win.step(false); }); }
        function onSaveRequested(path) { win.later(() => win.saveNow(path)); }
    }
    function crop(x, y, w, h) {
        const x0 = Math.max(0, Math.min(x, Paint.width - 1)), y0 = Math.max(0, Math.min(y, Paint.height - 1));
        const cw = Math.max(1, Math.min(w, Paint.width - x0)), ch = Math.max(1, Math.min(h, Paint.height - y0));
        win.remember();
        win.fromSnapshot(win.snapshot(), cw, ch, (c, url) => c.drawImage(url, x0, y0, cw, ch, 0, 0, cw, ch));
    }
    function saveNow(path) {
        const ok = board.save(path);
        if (ok) { Paint.file = path; Paint.saved = path; Paint.dirty = false; Paint.error = ""; }
        else Paint.error = Tr.t("Could not save %1").arg(path.split("/").pop());
    }
    property var pendingOpen: null
    Image {
        id: probe
        visible: false
        asynchronous: false
        cache: false
        onStatusChanged: {
            if (!win.pendingOpen) return;
            if (status === Image.Error) { Paint.error = Tr.t("That picture could not be read"); win.pendingOpen = null; return; }
            if (status !== Image.Ready) return;
            const o = win.pendingOpen;
            win.undo = []; win.redo = []; Paint.undoCount = 0; Paint.redoCount = 0; Paint.dirty = false;
            Paint.width = implicitWidth; Paint.height = implicitHeight;
            board.width = implicitWidth; board.height = implicitHeight;
            win.loading = o;
            board.loadImage(o.url);
            if (board.isImageLoaded(o.url)) win.drawLoaded();
        }
    }
    property var loading: null
    function drawLoaded() {
        const o = win.loading;
        if (!o) return;
        win.loading = null; win.pendingOpen = null;
        win.later(() => {
            const c = win.ctx();
            c.clearRect(0, 0, Paint.width, Paint.height);
            c.drawImage(o.url, 0, 0);
            board.unloadImage(o.url);
            Paint.file = o.path;
            win.shown_();
        });
    }

    // ---- drawing ------------------------------------------------------------------
    function style(c, tool, colour, size) {
        c.globalCompositeOperation = tool === "eraser" ? "destination-out" : "source-over";
        c.globalAlpha = tool === "highlighter" ? 0.35 : 1;
        c.strokeStyle = colour; c.fillStyle = colour;
        c.lineWidth = tool === "highlighter" ? size * 3 : size;
        c.lineCap = "round"; c.lineJoin = "round";
    }
    function drawStroke(tool, pts, colour, size, onto) {
        if (!pts || !pts.length) return;
        const c = onto || win.ctx();
        c.save();
        win.style(c, tool, colour, size);
        const a = pts[0], b = pts[pts.length - 1];
        c.beginPath();
        if (tool === "rect") c.rect(Math.min(a.x, b.x), Math.min(a.y, b.y), Math.abs(b.x - a.x), Math.abs(b.y - a.y));
        else if (tool === "ellipse") {
            const cx = (a.x + b.x) / 2, cy = (a.y + b.y) / 2, rx = Math.abs(b.x - a.x) / 2, ry = Math.abs(b.y - a.y) / 2;
            c.ellipse(cx - rx, cy - ry, rx * 2, ry * 2);
        } else if (tool === "line" || tool === "arrow") {
            c.moveTo(a.x, a.y); c.lineTo(b.x, b.y);
            if (tool === "arrow") {
                const ang = Math.atan2(b.y - a.y, b.x - a.x), head = Math.max(10, size * 3);
                c.moveTo(b.x, b.y); c.lineTo(b.x - head * Math.cos(ang - 0.45), b.y - head * Math.sin(ang - 0.45));
                c.moveTo(b.x, b.y); c.lineTo(b.x - head * Math.cos(ang + 0.45), b.y - head * Math.sin(ang + 0.45));
            }
        } else {
            c.moveTo(a.x, a.y);
            if (pts.length === 1) c.lineTo(a.x + 0.01, a.y);
            for (let i = 1; i < pts.length; i++) c.lineTo(pts[i].x, pts[i].y);
        }
        c.stroke();
        c.restore();
    }
    function drawText(x, y, text, colour, size) {
        const c = win.ctx();
        c.save();
        c.globalCompositeOperation = "source-over"; c.globalAlpha = 1;
        c.fillStyle = colour;
        c.font = Math.max(10, size * 4) + "px \"" + Theme.font + "\"";
        c.textBaseline = "top";
        c.fillText(text, x, y);
        c.restore();
    }
    // the region of like colour around (x, y), filled - scanlines, a tolerance
    // of 32 per channel so an anti-aliased edge stops it. The pixels are only
    // read (a canvas's ImageData does not carry writes back here); the region is
    // painted as the runs of each line
    function flood(x, y, colour) {
        const W = Paint.width, H = Paint.height;
        x = Math.floor(x); y = Math.floor(y);
        if (x < 0 || y < 0 || x >= W || y >= H) return;
        const c = win.ctx(), d = c.getImageData(0, 0, W, H).data;
        const col = Qt.color(colour);
        const fr = Math.round(col.r * 255), fg = Math.round(col.g * 255), fb = Math.round(col.b * 255);
        const at = (y * W + x) * 4, tr = d[at], tg = d[at + 1], tb = d[at + 2], ta = d[at + 3];
        if (Math.abs(tr - fr) < 2 && Math.abs(tg - fg) < 2 && Math.abs(tb - fb) < 2 && ta === 255) return;
        const tol = 32;
        const done = new Uint8Array(W * H);
        const like = (px, py) => {
            const k = py * W + px;
            if (done[k]) return false;
            const i = k * 4;
            return Math.abs(d[i] - tr) <= tol && Math.abs(d[i + 1] - tg) <= tol && Math.abs(d[i + 2] - tb) <= tol && Math.abs(d[i + 3] - ta) <= tol;
        };
        const runs = [];
        const stack = [x, y];
        while (stack.length) {
            const sy = stack.pop(), sx = stack.pop();
            if (!like(sx, sy)) continue;
            let lx = sx, rx = sx;
            while (lx > 0 && like(lx - 1, sy)) lx--;
            while (rx < W - 1 && like(rx + 1, sy)) rx++;
            for (let px = lx; px <= rx; px++) done[sy * W + px] = 1;
            runs.push([lx, sy, rx - lx + 1]);
            for (const ny of [sy - 1, sy + 1]) {
                if (ny < 0 || ny >= H) continue;
                let inside = false;
                for (let px = lx; px <= rx; px++) {
                    const ok = like(px, ny);
                    if (ok && !inside) stack.push(px, ny);
                    inside = ok;
                }
            }
        }
        c.save();
        c.globalCompositeOperation = "source-over"; c.globalAlpha = 1;
        c.fillStyle = Qt.rgba(fr / 255, fg / 255, fb / 255, 1);
        for (const r of runs) c.fillRect(r[0], r[1], r[2], 1);
        c.restore();
    }
    // a quarter turn and/or a mirror of the picture as it is
    function transformed(q, flipH, flipV) {
        const W = Paint.width, H = Paint.height;
        const nw = q % 2 ? H : W, nh = q % 2 ? W : H;
        win.fromSnapshot(win.snapshot(), nw, nh, (c, url) => {
            c.translate(nw / 2, nh / 2);
            c.rotate(q * Math.PI / 2);
            c.scale(flipH ? -1 : 1, flipV ? -1 : 1);
            c.drawImage(url, -W / 2, -H / 2);
        });
    }
    function scaledTo(nw, nh) {
        const W = Paint.width, H = Paint.height;
        win.fromSnapshot(win.snapshot(), nw, nh, (c, url) => c.drawImage(url, 0, 0, W, H, 0, 0, nw, nh));
    }
    function step(back) {
        const from = back ? win.undo : win.redo;
        if (!from.length) return;
        const to = (back ? win.redo : win.undo).concat([win.snapshot()]);
        const snap = from[from.length - 1];
        if (back) { win.undo = from.slice(0, -1); win.redo = to; } else { win.redo = from.slice(0, -1); win.undo = to; }
        Paint.undoCount = win.undo.length; Paint.redoCount = win.redo.length; Paint.dirty = true;
        win.fromSnapshot(snap, snap.w, snap.h, (c, url) => c.drawImage(url, 0, 0));
    }

    // ---- the window ---------------------------------------------------------------
    Shortcut { sequence: StandardKey.Undo; onActivated: Paint.undoRequested() }
    Shortcut { sequence: StandardKey.Redo; onActivated: Paint.redoRequested() }
    Shortcut { sequence: StandardKey.Save; onActivated: Paint.save("") }
    Shortcut { sequence: StandardKey.ZoomIn; onActivated: { win.zoom = win.shown * 1.25; win.fit = false; } }
    Shortcut { sequence: StandardKey.ZoomOut; onActivated: { win.zoom = win.shown / 1.25; win.fit = false; } }

    function saveAs() {
        FilePicker.open({ mode: "save", title: Tr.t("Save the picture as…"),
            defaultName: Paint.file ? Paint.file.split("/").pop() : "Drawing.png", filters: ["png", "jpg", "webp", "bmp"],
            onPicked: paths => { if (paths && paths.length) Paint.save(paths[0]); } });
    }
    function pick() {
        FilePicker.open({ mode: "open", title: Tr.t("Open a picture"), filters: ["png", "jpg", "jpeg", "webp", "bmp"],
            onPicked: paths => { if (paths && paths.length) Paint.open(paths[0]); } });
    }
    tools: [
        IconButton { size: Theme.px(30); icon: "document-new"; tip: Tr.t("New picture"); onClicked: newMenu.visible = !newMenu.visible },
        IconButton { size: Theme.px(30); icon: "document-open"; tip: Tr.t("Open") + " (Ctrl+O)"; onClicked: win.pick() },
        Button { text: Tr.t("Save"); kind: Paint.dirty ? "primary" : "plain"; enabled: Paint.width > 0; onClicked: Paint.save("") },
        Button { text: Tr.t("Save as…"); flat: true; enabled: Paint.width > 0; onClicked: win.saveAs() },
        IconButton { size: Theme.px(30); icon: "edit-undo"; tip: Tr.t("Undo") + " (Ctrl+Z)"; enabled: Paint.undoCount > 0; onClicked: Paint.undoRequested() },
        IconButton { size: Theme.px(30); icon: "edit-redo"; tip: Tr.t("Redo") + " (Ctrl+Shift+Z)"; enabled: Paint.redoCount > 0; onClicked: Paint.redoRequested() },
        IconButton { size: Theme.px(30); icon: "object-rotate-left"; tip: Tr.t("Rotate left"); enabled: Paint.width > 0; onClicked: Paint.rotateRequested(-1) },
        IconButton { size: Theme.px(30); icon: "object-rotate-right"; tip: Tr.t("Rotate right"); enabled: Paint.width > 0; onClicked: Paint.rotateRequested(1) },
        IconButton { size: Theme.px(30); icon: "object-flip-horizontal"; tip: Tr.t("Flip left to right"); enabled: Paint.width > 0; onClicked: Paint.flipRequested(true) },
        IconButton { size: Theme.px(30); icon: "object-flip-vertical"; tip: Tr.t("Flip upside down"); enabled: Paint.width > 0; onClicked: Paint.flipRequested(false) },
        IconButton { size: Theme.px(30); icon: "zoom-fit-best"; tip: Tr.t("Fit to the window"); on: win.fit; onClicked: win.fit = true },
        IconButton { size: Theme.px(30); icon: "zoom-original"; tip: Tr.t("Actual size"); onClicked: { win.zoom = 1; win.fit = false; } }
    ]

    Component.onCompleted: {
        const r = Paint.request;
        if (r && r.kind === "open") Paint.openRequested(r.path);
        else if (r && r.kind === "new") Paint.newRequested(r.w, r.h);
        else if (Paint.width === 0 && Paint.file === "") Paint.newRequested(1280, 800);
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        // tools, colour, size
        ActionStrip {
            Layout.fillWidth: true
            Layout.margins: Theme.space(1)
            Repeater {
                model: [
                    { id: "pen", icon: "draw-freehand", name: Tr.t("Pen") },
                    { id: "highlighter", icon: "draw-highlight", name: Tr.t("Highlighter") },
                    { id: "eraser", icon: "draw-eraser", name: Tr.t("Eraser") },
                    { id: "line", icon: "draw-line", name: Tr.t("Line") },
                    { id: "arrow", icon: "draw-arrow", name: Tr.t("Arrow") },
                    { id: "rect", icon: "draw-rectangle", name: Tr.t("Rectangle") },
                    { id: "ellipse", icon: "draw-ellipse", name: Tr.t("Ellipse") },
                    { id: "fill", icon: "color-fill", name: Tr.t("Fill") },
                    { id: "text", icon: "draw-text", name: Tr.t("Text") },
                    { id: "crop", icon: "transform-crop", name: Tr.t("Crop") }
                ]
                IconButton {
                    required property var modelData
                    size: Theme.px(30)
                    icon: modelData.icon
                    tip: modelData.name
                    on: Paint.tool === modelData.id
                    onClicked: Paint.tool = modelData.id
                }
            }
            Rectangle { Layout.preferredWidth: 1; Layout.preferredHeight: Theme.px(22); color: Theme.border }
            Repeater {
                model: Paint.palette
                Rectangle {
                    required property var modelData
                    width: Theme.px(24); height: width; radius: width / 2
                    color: modelData
                    border.width: Qt.colorEqual(Paint.colour, modelData) ? 3 : 1
                    border.color: Qt.colorEqual(Paint.colour, modelData) ? Theme.accent : Theme.border
                    Accessible.role: Accessible.RadioButton
                    Accessible.name: Tr.t("Colour %1").arg(modelData)
                    Accessible.checked: Qt.colorEqual(Paint.colour, modelData)
                    Accessible.onPressAction: Paint.colour = modelData
                    Accessible.onToggleAction: Paint.colour = modelData
                    MouseArea { anchors.fill: parent; onClicked: Paint.colour = parent.modelData }
                    KeyFocus { onActivated: Paint.colour = parent.modelData }
                }
            }
            Rectangle { Layout.preferredWidth: 1; Layout.preferredHeight: Theme.px(22); color: Theme.border }
            SliderRow {
                Layout.preferredWidth: Theme.px(190)
                icon: "draw-brush"
                label: Tr.t("Brush size")
                value: (Paint.size - 1) / 63
                onMoved: v => Paint.size = Math.max(1, Math.min(64, Math.round(1 + v * 63)))
            }
            Text { text: Paint.size + " px"; color: Theme.dim; font.family: Theme.font; font.pixelSize: Theme.type("small"); font.features: { "tnum": 1 } }
        }

        // the new-picture sizes
        RowLayout {
            id: newMenu
            visible: false
            Layout.fillWidth: true
            Layout.leftMargin: Theme.space(2)
            spacing: Theme.space(1)
            Text { text: Tr.t("New picture:"); color: Theme.dim; font.family: Theme.font; font.pixelSize: Theme.type("small") }
            Repeater {
                model: [[800, 600], [1280, 720], [1920, 1080], [1080, 1080], [1240, 1754]]
                Choice {
                    required property var modelData
                    text: modelData[0] + " × " + modelData[1] + (modelData[1] === 1754 ? " (A4)" : "")
                    onClicked: { newMenu.visible = false; Paint.newPicture(modelData[0], modelData[1]); }
                }
            }
        }
        InfoBanner { Layout.fillWidth: true; Layout.margins: Theme.space(1); visible: Paint.error !== ""; tone: "error"; text: Paint.error }

        // the picture, on a checkerboard (transparent parts show as such)
        Rectangle {
            id: stage
            Layout.fillWidth: true
            Layout.fillHeight: true
            color: Theme.surface1
            clip: true
            Flickable {
                id: flick
                anchors.fill: parent
                contentWidth: Math.max(width, Paint.width * win.shown + 24)
                contentHeight: Math.max(height, Paint.height * win.shown + 24)
                interactive: !win.fit && Paint.tool === ""
                Item {
                    id: holder
                    x: Math.max(12, (flick.contentWidth - width) / 2)
                    y: Math.max(12, (flick.contentHeight - height) / 2)
                    width: Paint.width * win.shown
                    height: Paint.height * win.shown
                    // the see-through checks: one tiled 24 px picture (it was up to
                    // 20,000 squares, made again at every zoom step)
                    Image {
                        anchors.fill: parent
                        fillMode: Image.Tile
                        smooth: false
                        source: "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAABgAAAAYCAAAAADFHGIkAAAAG0lEQVR42mP4ggTOIAGGUQkMCWQOsqJRCQwJAMTq+BDZTRFKAAAAAElFTkSuQmCC"
                    }
                    Canvas {
                        id: board
                        width: 1; height: 1
                        transformOrigin: Item.TopLeft
                        scale: win.shown
                        // Immediate (the default): drawing happens at once, so a save that follows sees it
                        renderStrategy: Canvas.Immediate
                        onImageLoaded: { win.drawLoaded(); win.imagesLoaded(); }
                        onAvailableChanged: if (available) win.flush()
                        Accessible.role: Accessible.Graphic
                        Accessible.name: Tr.t("The picture, %1 by %2").arg(Paint.width).arg(Paint.height)
                    }
                    // the shape being dragged out, and the crop frame, before they are drawn in
                    Canvas {
                        id: preview
                        width: Paint.width; height: Paint.height
                        transformOrigin: Item.TopLeft
                        scale: win.shown
                        property var pts: []
                        onPaint: {
                            const c = getContext("2d");
                            c.clearRect(0, 0, width, height);
                            if (!pts.length) return;
                            if (Paint.tool === "crop") {
                                const a = pts[0], b = pts[pts.length - 1];
                                c.save(); c.setLineDash([6, 4]); c.strokeStyle = "#2b9be0"; c.lineWidth = 2 / win.shown;
                                c.strokeRect(Math.min(a.x, b.x), Math.min(a.y, b.y), Math.abs(b.x - a.x), Math.abs(b.y - a.y)); c.restore();
                            } else win.drawStroke(Paint.tool, pts, Paint.colour, Paint.size, c);
                        }
                    }
                    MouseArea {
                        // drawing is a pointer's (the tools, the shortcuts and the menus are keys')
                        objectName: "nav:pointer"
                        anchors.fill: parent
                        cursorShape: Paint.tool === "fill" ? Qt.PointingHandCursor : Paint.tool === "text" ? Qt.IBeamCursor : Qt.CrossCursor
                        function at(m) { return { x: m.x / win.shown, y: m.y / win.shown }; }
                        onPressed: m => {
                            if (Paint.tool === "fill") { const p = at(m); Paint.fillRequested(p.x, p.y, Paint.colour); return; }
                            if (Paint.tool === "text") { const p = at(m); textBox.place(p.x, p.y, m.x, m.y); return; }
                            preview.pts = [at(m)];
                            preview.requestPaint();
                        }
                        onPositionChanged: m => {
                            if (!pressed || !preview.pts.length) return;
                            const p = at(m);
                            preview.pts = /^(pen|highlighter|eraser)$/.test(Paint.tool) ? preview.pts.concat([p]) : [preview.pts[0], p];
                            preview.requestPaint();
                        }
                        onReleased: {
                            const pts = preview.pts;
                            preview.pts = []; preview.requestPaint();
                            if (!pts.length) return;
                            if (Paint.tool === "crop") {
                                const a = pts[0], b = pts[pts.length - 1];
                                if (Math.abs(b.x - a.x) > 2 && Math.abs(b.y - a.y) > 2)
                                    Paint.cropRequested(Math.round(Math.min(a.x, b.x)), Math.round(Math.min(a.y, b.y)), Math.round(Math.abs(b.x - a.x)), Math.round(Math.abs(b.y - a.y)));
                            } else Paint.strokeRequested(Paint.tool, pts, Paint.colour, Paint.size);
                        }
                    }
                    TextField {
                        id: textBox
                        visible: false
                        width: Theme.px(260)
                        placeholder: Tr.t("Type, then Enter")
                        label: Tr.t("Text to put on the picture")
                        property real px: 0
                        property real py: 0
                        function place(ix, iy, sx, sy) { px = ix; py = iy; x = sx; y = sy; text = ""; visible = true; input.forceActiveFocus(); }
                        onAccepted: { if (text !== "") Paint.textRequested(px, py, text, Paint.colour, Paint.size); visible = false; }
                        Keys.onEscapePressed: visible = false
                    }
                }
            }
        }

        Text {
            Layout.fillWidth: true
            Layout.margins: Theme.space(1)
            text: [Paint.width + " × " + Paint.height, Math.round(win.shown * 100) + "%", Paint.dirty ? Tr.t("Not saved") : (Paint.saved ? Tr.t("Saved") : "")].filter(x => x).join("  ·  ")
            color: Theme.dim; font.family: Theme.font; font.pixelSize: Theme.type("small")
        }
    }
}
