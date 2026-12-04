// The screen keyboard. It never takes keyboard focus (taps on a layer surface
// with focus None leave the app's text field focused), reserves the bottom of
// the screen like a phone keyboard, and types through Services/Osk.
import Quickshell
import Quickshell.Wayland
import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Layouts
import qs.Common
import qs.Services

PanelWindow {
    id: win
    visible: Osk.shown && !Lock.locked
    screen: Quickshell.screens.find(s => s.name === Niri.focusedOutput) || Quickshell.screens[0]
    anchors { bottom: true; left: true; right: true }
    color: "transparent"
    WlrLayershell.namespace: "shani-osk"
    WlrLayershell.layer: WlrLayer.Overlay
    // remote mode takes the keys (arrows, OK, Back); otherwise never, so the
    // app's field keeps the focus and the keys type into it
    WlrLayershell.keyboardFocus: Osk.remote ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
    // compact keeps every key but makes each row shorter; the fixed size is
    // the original full keyboard. Remote keeps its own taller draft line.
    implicitHeight: {
        const full = Osk.remote ? 360 : (Osk.compact ? 232 : 300);
        return Math.min(full, screen ? Math.floor(screen.height * 0.6) : full);
    }
    exclusiveZone: implicitHeight
    Binding { target: Osk; property: "height"; value: win.visible ? win.height : 0 }
    Binding { target: Osk; property: "output"; value: win.visible && win.screen ? win.screen.name : "" }
    BackgroundEffect.blurRegion: Settings.blurWanted ? kbRegion : null
    Region { id: kbRegion; item: board; radius: Theme.radiusLarge }

    readonly property bool narrowBoard: board.width < Theme.px(620)
    readonly property bool shortScreen: !!screen && screen.height < Theme.px(500)

    readonly property var layouts: ({
        "en": {
            name: "English",
            letters: [
                "q w e r t y u i o p".split(" "),
                "a s d f g h j k l".split(" "),
                ["⇧"].concat("z x c v b n m".split(" ")).concat(["⌫"])
            ],
            symbols: [
                "1 2 3 4 5 6 7 8 9 0".split(" "),
                "@ # ₹ _ & - + ( ) /".split(" "),
                "* \" ' : ; ! ? , .".split(" ").concat(["⌫"])
            ]
        },
        "mr": {
            name: "मराठी",
            letters: [
                "अ आ इ ई उ ऊ ए ऐ ओ औ".split(" "),
                "क ख ग घ ङ च छ ज झ ञ".split(" "),
                "ट ठ ड ढ ण त थ द ध न".split(" "),
                "प फ ब भ म य र ल व ळ".split(" "),
                "श ष स ह क्ष ज्ञ ् ं ः".split(" ").concat(["⌫"])
            ],
            symbols: [
                "० १ २ ३ ४ ५ ६ ७ ८ ९".split(" "),
                "ऋ ॲ ऑ ँ ़ ऱ । ॥ ॐ ₹".split(" "),
                ", . ? ! - ( ) : '".split(" ").concat(["⌫"])
            ]
        }
    })
    // Every layout as rows of { n: base, s: shifted } keys. Hand-made ones are
    // above; anything else is generated from xkb (Services/Osk.xkb).
    function keysOf(row, upper) {
        return row.map(k => ({ n: k, s: upper && k.length === 1 ? k.toUpperCase() : k }));
    }
    readonly property var hand: layouts[Osk.lang] || null
    readonly property string layoutName: hand ? hand.name : (Osk.current ? Osk.current.name : Osk.lang)
    readonly property var rows: {
        if (Osk.page === "symbols" || (!hand && !Osk.current))
            return (hand || layouts["en"]).symbols.map(r => keysOf(r, false));
        if (hand)
            return hand.letters.map(r => keysOf(r, Osk.lang === "en"));
        // xkb: the letter rows (the number row lives on the symbols page)
        const r = Osk.current.rows.slice(1).map(row => row.slice());
        if (r.length)
            r[r.length - 1].push({ n: "⌫", s: "⌫" });
        return r;
    }
    // the language list, over the keys: each language, and adding one in Settings
    property bool langMenu: false
    // the keyboard's own size / opacity / suggestions controls (Settings has no OSK page)
    property bool oskMenu: false
    property bool showTools: false
    function openPage(page) {
        win.langMenu = false;
        win.oskMenu = false;
        win.showTools = false;
        if (page === "emoji") Characters.loadEmoji();
        Osk.page = Osk.page === page ? "letters" : page;
    }
    function toggleLayouts() {
        win.oskMenu = false;
        win.langMenu = !win.langMenu;
        win.cursor = null;
        if (win.langMenu) layoutScroll.contentY = 0;
        Qt.callLater(() => {
            if (!Osk.padDriven || !win.visible) return;
            if (win.langMenu) win.setCursor(enabledLayouts.itemAt(Osk.langIndex));
            else win.setCursor(globe);
        });
    }
    function langName(id) { return (layouts[id] && layouts[id].name) || (Osk.xkb[id] && Osk.xkb[id].name) || id; }

    function tap(k) {
        if (k === "⌫")
            Osk.press("BackSpace");
        else if (k === "⇧" || k === "⇪")
            Osk.tapShift();          // two quick taps: caps lock
        else
            Osk.press(k);
    }

    // ---- swipe, space-bar slide and long-press alternates (SwiftKey's) ------
    // A key's own touch area keeps the finger after it leaves the key, so the
    // path is read there: over the letters it is a swipe (the word engine
    // decodes it on release), along the space bar it moves the cursor.
    property bool swiping: false
    property string swipePath: ""
    property bool sliding: false
    property real slideX: 0
    function keyAt(x, y) {                 // the key under a point of the board
        let it = board, px = x, py = y;
        while (it) {
            const c = it.childAt(px, py);
            if (!c) return null;
            const q = it.mapToItem(c, px, py);
            px = q.x; py = q.y; it = c;
            if (it.isOskKey) return it;
        }
        return null;
    }
    function trackSwipe(fromKey, area, mx, my) {
        const p = area.mapToItem(board, mx, my);
        if (fromKey.isSpace) {
            const step = Theme.px(22);
            if (!win.sliding) {
                if (Math.abs(mx - fromKey.pressX) < Theme.px(16)) return;
                win.sliding = true;
                win.slideX = p.x;
                Osk.press("BackSpace");              // the space the press typed
            }
            while (p.x - win.slideX > step) { Osk.press("Right"); win.slideX += step; }
            while (win.slideX - p.x > step) { Osk.press("Left"); win.slideX -= step; }
            return;
        }
        if (Osk.privateInput || Osk.page !== "letters" || !Osk.suggestions) return;
        const k = win.keyAt(p.x, p.y);
        if (!k || !/^[A-Za-z]$/.test(k.label)) return;
        const ch = k.label.toLowerCase();
        if (!win.swiping) {
            if (k === fromKey || !/^[A-Za-z]$/.test(fromKey.label)) return;
            win.swiping = true;
            Osk.stopRepeat();
            win.swipePath = fromKey.label.toLowerCase();
        }
        if (win.swipePath.slice(-1) !== ch) win.swipePath += ch;
    }
    function endSwipe() {
        if (win.swiping) Osk.swipe(win.swipePath);
        win.swiping = false;
        win.swipePath = "";
        win.sliding = false;
    }
    // held: the letter's accents (and the digit on the top row), as phones have them
    readonly property var alternatesOf: ({
        q: "1", w: "2", e: "3èéêëēėę", r: "4ř", t: "5ţť", y: "6ÿý", u: "7ûüùúū", i: "8îïíīįì", o: "9ôöòóœøōõ", p: "0",
        a: "àáâäæãåā", s: "ßśšş", d: "ďð", g: "ğ", l: "łľ", z: "žźż", c: "çćč", n: "ñńň",
        ".": ",?!'\"-:;@#"
    })
    function alternatesFor(ch) {
        if (Osk.lang !== "en" || Osk.page !== "letters") return [];
        const a = win.alternatesOf[String(ch).toLowerCase()] || "";
        return Array.from(a).map(x => ch !== ch.toLowerCase() ? x.toUpperCase() : x);
    }
    property var altKey: null
    property var altList: []
    function showAlternates(key) { win.altKey = key; win.altList = key.alternates; }
    function pickAlternate(ch) { Osk.replaceLast(ch); win.altKey = null; win.altList = []; }

    // the clipboard is the word channel to the Dictionary, which seeds its
    // search box from it on open; Ui.dictionary is the flag the shell's
    // dictionaryOpen IPC sets too, so no the Ui singleton source file change is needed
    function defineWord() {
        const word = Osk.currentWord();
        if (word === "") return;
        Quickshell.clipboardText = word;
        Ui.dictionary = false;   // re-open so Dictionary re-reads the clipboard
        Ui.dictionary = true;
    }

    // ---- a controller on the keys (Services/Osk.pad): a highlighted key moved by
    // where the keys are on screen, so every layout - hand-made, xkb, the
    // handwriting page's side keys, the wide bottom row - works the same
    property Item cursor: null
    property point cursorAt: Qt.point(0, 0)  // where it was: a new page keeps it near
    onCursorChanged: Osk.cursorLabel = cursor ? cursor.label || cursor.accessibleName : ""
    function keyItems(item, out) {
        for (const c of item.children) {
            if (c.isOskKey === true) {
                if (c.visible && c.width > 0)
                    out.push(c);
            } else if (c.visible !== false)
                keyItems(c, out);
        }
        return out;
    }
    function centre(k) { return k.mapToItem(board, k.width / 2, k.height / 2); }
    function nearest(keys, p) {
        let best = null, bd = Infinity;
        for (const k of keys) {
            const c = centre(k), d = Math.hypot(c.x - p.x, (c.y - p.y) * 2);
            if (d < bd) { bd = d; best = k; }
        }
        return best;
    }
    function setCursor(k) {
        cursor = k;
        if (!k) return;
        for (let p = k.parent; p; p = p.parent) {
            if (!(p instanceof Flickable)) continue;
            const at = k.mapToItem(p.contentItem, 0, 0);
            if (p.contentHeight > p.height)
                p.contentY = Math.max(p.originY, Math.min(p.originY + p.contentHeight - p.height,
                    Math.max(at.y + k.height - p.height, Math.min(at.y, p.contentY))));
            if (p.contentWidth > p.width)
                p.contentX = Math.max(p.originX, Math.min(p.originX + p.contentWidth - p.width,
                    Math.max(at.x + k.width - p.width, Math.min(at.x, p.contentX))));
        }
        cursorAt = centre(k);
    }
    function padMove(dir) {
        const keys = keyItems(win.langMenu ? layoutPicker : board, []);
        if (!keys.length)
            return;
        if (!cursor || keys.indexOf(cursor) < 0) {      // first use, or the page changed under it
            // it starts on the first letter, not on the suggestions/tools strip
            // above the keys (Up reaches that from the top row)
            const inStrip = k => { for (let p = k.parent; p; p = p.parent) if (p === suggestionBar) return true; return false; };
            const first = keys.find(k => !inStrip(k)) || keys[0];
            setCursor(nearest(keys, cursorAt.x || cursorAt.y ? cursorAt : centre(first)));
            return;
        }
        const here = centre(cursor);
        const rowOf = k => keys.filter(o => Math.abs(centre(o).y - centre(k).y) < k.height / 2);
        if (dir === "left" || dir === "right") {
            const row = rowOf(cursor).sort((a, b) => centre(a).x - centre(b).x);
            const i = row.indexOf(cursor) + (dir === "right" ? 1 : -1);
            setCursor(row[(i + row.length) % row.length]);
            return;
        }
        // up / down: the key nearest across in the row above or below (wrapping)
        const ys = [];
        for (const k of keys) {
            const y = centre(k).y;
            if (!ys.some(v => Math.abs(v - y) < k.height / 2))
                ys.push(y);
        }
        ys.sort((a, b) => a - b);
        const at = ys.findIndex(v => Math.abs(v - here.y) < cursor.height / 2);
        const to = ys[(at + (dir === "down" ? 1 : -1) + ys.length) % ys.length];
        const row = keys.filter(k => Math.abs(centre(k).y - to) < k.height / 2);
        setCursor(nearest(row, Qt.point(here.x, to)));
    }
    Connections {
        target: Osk
        function onPadMove(direction) { win.padMove(direction); }
        function onPadTap() {
            if (!win.cursor || !win.cursor.visible)
                win.padMove("none");
            else
                win.cursor.tapped();
        }
        function onShownChanged() { win.cursor = null; win.cursorAt = Qt.point(0, 0); win.langMenu = false; win.oskMenu = false; }
    }

    // The remote draft is drawn by the OSK itself, so it never inherits the
    // target field's echoMode. Mirror it: shell fields register with
    // Ui.textInput (Common/TextField.qml), whose echoMode says if it is a secret.
    // Limits: fields outside the shell never register, and the OSK's exclusive
    // keyboard focus can clear Ui.textInput right after it opens, so latch the
    // secret state on focus-in and fall back to Ui.promptKeyboard. shell.qml
    // still copies the raw draft/typed text into state dumps — that needs a
    // shell.qml change, which is out of scope here.
    property bool draftSecret: false
    readonly property bool targetIsSecret: draftSecret || Ui.promptKeyboard ||
        (Ui.textInput !== null && Ui.textInput.echoMode !== TextInput.Normal)
    readonly property string shownDraft: Osk.draft === "" ? "" :
        (targetIsSecret ? "•".repeat(Osk.draft.length) : Osk.draft)
    Connections {
        target: Ui
        function onTextInputChanged() {
            if (Ui.textInput && Ui.textInput.echoMode !== TextInput.Normal)
                win.draftSecret = true;
        }
    }
    Connections {
        target: Osk
        function onRemoteChanged() { if (!Osk.remote) win.draftSecret = false; }
    }

    onVisibleChanged: {
        if (visible) {
            boardIn.restart();
        } else {
            langMenu = false;
            oskMenu = false;
            showTools = false;
            altKey = null;
            altList = [];
        }
    }
    // the remote's keys, in remote mode: the same moves as a controller's
    Item {
        id: remoteKeys
        focus: Osk.remote
        Keys.onPressed: e => {
            const move = { [Qt.Key_Up]: "up", [Qt.Key_Down]: "down", [Qt.Key_Left]: "left", [Qt.Key_Right]: "right" }[e.key];
            if (move) Osk.pad(move);
            else if ((e.key === Qt.Key_Escape || e.key === Qt.Key_Back) && win.langMenu) win.toggleLayouts();
            else if (e.key === Qt.Key_Return || e.key === Qt.Key_Enter || e.key === Qt.Key_Select) Osk.pad("press");
            else if (e.key === Qt.Key_Escape || e.key === Qt.Key_Back) Osk.cancelRemote();
            else if (e.key === Qt.Key_Backspace) Osk.press("BackSpace");
            else if (e.text !== "" && e.text.trim() !== "" && !(e.modifiers & (Qt.ControlModifier | Qt.AltModifier))) Osk.press(e.text);
            else return;
            e.accepted = true;
        }
    }
    Connections {
        target: Osk
        function onRemoteChanged() { if (Osk.remote) focusLater.restart(); }
    }
    // after the window is up and niri has given it the keys
    Timer { id: focusLater; interval: 120; onTriggered: if (Osk.remote) remoteKeys.forceActiveFocus() }
    NumberAnimation { id: boardIn; target: boardRise; property: "y"; from: 60; to: 0; duration: Theme.anim * 1.5; easing.type: Easing.OutCubic }

    Glass {
        id: board
        solid: win.narrowBoard || win.shortScreen
        transform: Translate { id: boardRise }
        // a held letter's alternates, over the key (a tap picks one)
        Rectangle {
            id: altPopup
            visible: win.altKey !== null && win.altList.length > 0
            z: 20
            radius: Theme.px(10)
            color: Theme.bg
            border.color: Theme.accent
            readonly property point at: win.altKey ? win.altKey.mapToItem(board, 0, 0) : Qt.point(0, 0)
            width: altRow.implicitWidth + Theme.px(8)
            height: Theme.px(50)
            x: Math.max(0, Math.min(board.width - width, at.x - Theme.px(4)))
            y: Math.max(0, at.y - height - Theme.px(4))
            Row {
                id: altRow
                anchors.centerIn: parent
                spacing: Theme.px(4)
                Repeater {
                    model: win.altList
                    Key {
                        required property string modelData
                        width: Theme.px(42)
                        height: Theme.px(42)
                        label: modelData
                        accessibleName: Tr.t("Type %1", modelData)
                        onTapped: win.pickAlternate(modelData)
                    }
                }
            }
        }
        strong: true
        // one-handed mode narrows the board to 82% and pins it to one side;
        // center keeps the full 8 px-inset width. Both are reached by a thumb.
        readonly property bool oneHanded: Osk.hand !== "center"
        readonly property real fullWidth: parent.width - 2 * Theme.px(8)
        readonly property real boardWidth: oneHanded ? Math.round(fullWidth * 0.82) : fullWidth
        width: boardWidth
        // the target uses boardWidth, not the animating width, so x and width
        // run the same short move instead of chasing each other
        x: Osk.hand === "right" ? parent.width - Theme.px(8) - boardWidth : Theme.px(8)
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        anchors.topMargin: Theme.px(8)
        anchors.bottomMargin: Theme.px(6)
        Behavior on width { NumberAnimation { duration: Theme.mot(140) } }
        Behavior on x { NumberAnimation { duration: Theme.mot(140) } }
        radius: Theme.radiusLarge
        opacity: Osk.panelOpacity
        Behavior on opacity { NumberAnimation { duration: Theme.mot(140) } }

        Glass {
            visible: win.oskMenu
            z: 6
            strong: true
            radius: Theme.px(14)
            x: 12
            anchors.bottom: parent.bottom
            anchors.bottomMargin: Theme.px(70)
            width: Math.min(Theme.px(320), Math.max(0, parent.width - 2 * x))
            height: Math.min(menuCol.implicitHeight + Theme.px(16), Math.max(0, parent.height - anchors.bottomMargin))
            Flickable {
                id: menuScrollmenuCol
                anchors.fill: parent
                anchors.margins: Theme.px(8)
                clip: true
                contentWidth: width
                contentHeight: menuCol.implicitHeight
                boundsBehavior: Flickable.StopAtBounds
                Column {
                    id: menuCol
                    width: menuScrollmenuCol.width
                    ListRow {
                        width: menuCol.width
                        icon: "input-keyboard"
                        title: Osk.compact ? Tr.t("Keyboard: compact") : Tr.t("Keyboard: fixed")
                        onClicked: Osk.toggleSize()
                    }
                    ListRow {
                        width: menuCol.width
                        icon: "preferences-desktop"
                        title: Tr.t("Keyboard opacity: %1%", Math.round(Osk.panelOpacity * 100))
                        onClicked: Osk.cycleOpacity()
                    }
                    ListRow {
                        width: menuCol.width
                        icon: "edit-find"
                        title: Osk.suggestions ? Tr.t("Word suggestions: on") : Tr.t("Word suggestions: off")
                        onClicked: Osk.toggleSuggestions()
                    }
                    ListRow {
                        width: menuCol.width
                        icon: "tools-check-spelling"
                        title: Osk.autocorrect ? Tr.t("Autocorrect: on") : Tr.t("Autocorrect: off")
                        subtitle: Tr.t("Backspace right after a correction undoes it")
                        onClicked: Osk.toggleAutocorrect()
                    }
                    ListRow {
                        width: menuCol.width
                        icon: "format-text-uppercase"
                        title: Osk.autoCaps ? Tr.t("Capitals and full stops: on") : Tr.t("Capitals and full stops: off")
                        subtitle: Tr.t("A capital to start a sentence; two spaces type \". \"")
                        onClicked: Osk.toggleAutoCaps()
                    }
                    ListRow {
                        width: menuCol.width
                        icon: "edit-clear-history"
                        title: Tr.t("Forget learned words")
                        subtitle: Tr.t("What the keyboard learned from your typing, on this computer")
                        onClicked: { Osk.forgetLearned(); win.oskMenu = false; }
                    }
                    ListRow {
                        width: menuCol.width
                        icon: "input-keyboard"
                        title: Tr.t("Keyboard") + ": " + (Osk.hand === "left" ? Tr.t("Left") : Osk.hand === "right" ? Tr.t("Right") : Tr.t("Center"))
                        onClicked: Osk.cycleHand()
                    }
                }
            }
        }

        Glass {
            id: layoutPicker
            visible: win.langMenu
            z: 5
            solid: true
            strong: true
            radius: Theme.radiusLarge
            anchors.centerIn: parent
            width: Math.min(board.width, Theme.px(460))
            height: Math.min(board.height, layoutChoices.implicitHeight + Theme.px(54) + addLayout.implicitHeight)
            Accessible.role: Accessible.Pane
            Accessible.name: Tr.t("Keyboard layouts")
            ColumnLayout {
                anchors.fill: parent
                anchors.margins: Theme.px(8)
                spacing: Theme.px(4)
                RowLayout {
                    Layout.fillWidth: true
                    SectionTitle { Layout.fillWidth: true; text: Tr.t("Keyboard layouts") }
                    Key {
                        Layout.preferredWidth: Theme.px(44)
                        Layout.preferredHeight: Theme.px(34)
                        icon: "window-close"
                        accessibleName: Tr.t("Close keyboard layouts")
                        onTapped: win.toggleLayouts()
                    }
                }
                Flickable {
                    id: layoutScroll
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    contentWidth: width
                    contentHeight: layoutChoices.height
                    boundsBehavior: Flickable.StopAtBounds
                    Controls.ScrollBar.vertical: Controls.ScrollBar {
                        policy: layoutScroll.contentHeight > layoutScroll.height ? Controls.ScrollBar.AlwaysOn : Controls.ScrollBar.AlwaysOff
                    }
                    Column {
                        id: layoutChoices
                        width: layoutScroll.width - (layoutScroll.contentHeight > layoutScroll.height ? Theme.px(10) : 0)
                        spacing: Theme.px(4)
                        Repeater {
                            id: enabledLayouts
                            model: Osk.languages
                            Key {
                                required property string modelData
                                width: layoutChoices.width
                                height: Math.max(Theme.touchTarget, Theme.px(36))
                                label: win.langName(modelData)
                                accent: Osk.lang === modelData
                                Accessible.checkable: true
                                Accessible.checked: accent
                                onTapped: {
                                    Osk.selectLanguage(modelData);
                                    win.toggleLayouts();
                                }
                            }
                        }
                    }
                }
                Key {
                    id: addLayout
                    Layout.fillWidth: true
                    implicitHeight: Math.max(Theme.touchTarget, Theme.px(36))
                    label: Tr.t("Add a layout…")
                    onTapped: {
                        win.toggleLayouts();
                        Osk.remote ? Osk.cancelRemote() : Osk.toggle();
                        Ui.openSettings("input", "oskLanguages");
                    }
                }
            }
        }

        ColumnLayout {
            enabled: !win.langMenu
            opacity: win.langMenu ? 0.2 : 1
            Accessible.ignored: win.langMenu
            anchors.fill: parent
            anchors.margins: Theme.px(Osk.compact ? 6 : 10)
            spacing: Theme.px(win.shortScreen ? 3 : Osk.compact ? 4 : 6)

            // remote mode: what is being typed, before it goes to the app
            Rectangle {
                visible: Osk.remote
                Layout.fillWidth: true
                Layout.preferredHeight: Theme.px(48)
                radius: Theme.px(10)
                color: Theme.alpha(Theme.text, 0.06)
                border.color: Theme.accent
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.left: parent.left
                    anchors.leftMargin: Theme.px(14)
                    text: Osk.draft === "" ? Tr.t("Type with the arrows and OK · Done sends it · Back cancels") : win.shownDraft + "▏"
                    color: Osk.draft === "" ? Theme.dim : Theme.text
                    font.family: Theme.font
                    font.pixelSize: (Osk.draft === "" ? 14 : 20) * Theme.fontScale
                }
            }

            // the top bar, SwiftKey's way: three predictions while a word is typed
            // (the middle one is what a space would make it - the correction or
            // the best guess), the next word after a space, a swipe's other
            // words; the keyboard's tools when there is nothing to predict
            Rectangle {
                id: suggestionBar
                readonly property string word: Osk.currentWord()
                readonly property var picks: {
                    if (Osk.swiped.length) return Osk.swiped.slice(0, 3);
                    const p = Osk.suggestionsFor(word).filter(x => x !== word.toLowerCase() && x !== Osk.correction);
                    if (Osk.correction !== "" && word !== "")
                        return [word, Osk.correction].concat(p).slice(0, 3);   // keep what was typed, the fix in the middle
                    return p.slice(0, 3);
                }
                // a dismissed word stays dismissed; between words (word "") the next-word
                // guesses show, and × clears them
                readonly property bool predicting: Osk.suggestions && Osk.page === "letters" && !Osk.secret && !Osk.literalInput
                    && !(word !== "" && Osk.dismissedWord === word) && picks.length > 0
                Layout.fillWidth: true
                Layout.preferredHeight: Theme.px(win.shortScreen ? 30 : Osk.compact ? 34 : 40)
                radius: Theme.px(10)
                color: Theme.alpha(Theme.text, 0.04)
                border.color: Theme.stroke
                RowLayout {
                    anchors.fill: parent
                    anchors.margins: Theme.px(3)
                    spacing: Theme.px(4)
                    Key {
                        Layout.preferredWidth: Theme.px(44)
                        Layout.fillHeight: true
                        label: "☺"
                        accent: Osk.page === "emoji"
                        accessibleName: Tr.t("Emoji")
                        onTapped: win.openPage("emoji")
                    }
                    RowLayout {
                        visible: suggestionBar.predicting && !win.showTools
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        spacing: Theme.px(4)
                        Repeater {
                            model: suggestionBar.picks
                            Key {
                                required property string modelData
                                required property int index
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                label: modelData
                                // the one a space would type stands out
                                accent: (Osk.correction !== "" && modelData === Osk.correction) || (Osk.correction === "" && index === 0 && suggestionBar.word !== "")
                                accessibleName: Tr.t("Use %1", modelData)
                                onTapped: Osk.swiped.length ? Osk.replaceSwiped(modelData)
                                    : (modelData === suggestionBar.word ? Osk.keepTyped() : Osk.applySuggestion(modelData))
                            }
                        }
                        Key {
                            Layout.preferredWidth: Theme.px(34)
                            Layout.fillHeight: true
                            label: "×"
                            accessibleName: Tr.t("Dismiss suggestions")
                            onTapped: { Osk.swiped = []; Osk.predicted = []; Osk.dismissSuggestions(); }
                        }
                    }
                    // the tools, when there is nothing to predict
                    RowLayout {
                        visible: !suggestionBar.predicting || win.showTools
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        spacing: Theme.px(4)
                        Key { Layout.fillWidth: true; Layout.fillHeight: true; icon: "edit-paste"; accent: Osk.page === "clip"; accessibleName: Tr.t("Clipboard")
                              onTapped: win.openPage("clip") }
                        // voice typing: tap, speak, tap again — the words land where the keys would
                        Key {
                            Layout.fillWidth: true; Layout.fillHeight: true
                            label: Dictation.phase === "transcribing" ? "…" : ""
                            icon: Dictation.phase === "transcribing" ? "" : "audio-input-microphone"
                            accent: Dictation.phase === "recording"
                            danger: Dictation.phase === "recording"
                            onTapped: Dictation.toggle()
                        }
                        Key { Layout.fillWidth: true; Layout.fillHeight: true; label: "✎"; accent: Osk.page === "write"; accessibleName: Tr.t("Write by hand")
                              onTapped: win.openPage("write") }
                        // look the word being typed up in the offline Dictionary
                        Key { Layout.fillWidth: true; Layout.fillHeight: true; icon: "accessories-dictionary"; accessibleName: Tr.t("Define"); onTapped: win.defineWord() }
                        // one-handed: shift the board left or right, tap again for center
                        Key {
                            Layout.fillWidth: true; Layout.fillHeight: true
                            label: Osk.hand === "left" ? "◧" : (Osk.hand === "right" ? "◨" : "↔")
                            accessibleName: Tr.t("Keyboard") + ": " + (Osk.hand === "left" ? Tr.t("Left") : Osk.hand === "right" ? Tr.t("Right") : Tr.t("Center"))
                            accent: Osk.hand !== "center"
                            onTapped: Osk.cycleHand()
                        }
                        // size, opacity, suggestions, autocorrect, capitals, without leaving the keyboard
                        Key { Layout.fillWidth: true; Layout.fillHeight: true; label: "⚙"; accessibleName: Tr.t("Keyboard options"); accent: win.oskMenu
                              onTapped: { win.langMenu = false; win.oskMenu = !win.oskMenu; } }
                    }
                    Key {
                        visible: suggestionBar.predicting
                        Layout.preferredWidth: Theme.px(36)
                        Layout.fillHeight: true
                        icon: "view-more"
                        accent: win.showTools
                        accessibleName: win.showTools ? Tr.t("Show word suggestions") : Tr.t("Show keyboard tools")
                        onTapped: win.showTools = !win.showTools
                    }
                }
            }

            // ---- emoji: a page per group (Unicode's order), recents first -------
            ColumnLayout {
                visible: Osk.page === "emoji"
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.preferredHeight: Theme.px(3)
                spacing: Theme.px(4)
                property int group: Characters.recents.length ? -1 : 0
                id: emojiPage
                readonly property var shown: group < 0 ? Characters.recents : ((Characters.emojiGroups[group] || {}).items || [])
                GridView {
                    id: emojiGrid
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.minimumHeight: Theme.px(win.shortScreen ? 56 : 72)
                    clip: true
                    cellWidth: width / Math.max(1, Math.floor(width / Theme.px(Osk.compact ? 46 : 54)))
                    cellHeight: Theme.px(Osk.compact ? 42 : 50)
                    model: emojiPage.shown
                    boundsBehavior: Flickable.StopAtBounds
                    delegate: Key {
                        required property var modelData
                        width: emojiGrid.cellWidth - Theme.px(4)
                        height: emojiGrid.cellHeight - Theme.px(4)
                        label: modelData.ch
                        bigLabel: true
                        accessibleName: modelData.name || modelData.ch
                        onTapped: { Osk.press(modelData.ch); Characters.used(modelData); }
                    }
                }
                // the groups, a slim row under the grid (it must not grow into it)
                ActionStrip {
                    Layout.fillWidth: true
                    Layout.minimumHeight: implicitHeight
                    spacing: Theme.px(4)
                    Key { Layout.preferredWidth: Theme.px(44); Layout.preferredHeight: Theme.px(34); label: "🕘"; accent: emojiPage.group < 0; visible: Characters.recents.length > 0
                          accessibleName: Tr.t("Recently used"); onTapped: emojiPage.group = -1 }
                    Repeater {
                        model: Characters.emojiGroups
                        Key {
                            required property var modelData
                            required property int index
                            Layout.preferredWidth: Theme.px(38)
                            Layout.preferredHeight: Theme.px(34)
                            label: modelData.items[0].ch
                            accent: emojiPage.group === index
                            accessibleName: modelData.group
                            onTapped: { emojiPage.group = index; emojiGrid.positionViewAtBeginning(); }
                        }
                    }
                    Key { Layout.preferredWidth: Theme.px(56); Layout.preferredHeight: Theme.px(34); label: "⌫"; repeatKey: "BackSpace"; onTapped: Osk.press("BackSpace") }
                }
            }

            // ---- the clipboard: recent copies and the pinned ones, a tap pastes --
            // (Paste first: what is on the clipboard now, in one tap, as before)
            Key {
                visible: Osk.page === "clip"
                Layout.fillWidth: true
                Layout.preferredHeight: Theme.px(40)
                icon: "edit-paste"
                accent: true
                accessibleName: Tr.t("Paste")
                onTapped: Osk.paste()
            }
            ListView {
                id: clipList
                visible: Osk.page === "clip"
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.preferredHeight: Theme.px(3)
                clip: true
                spacing: Theme.px(4)
                boundsBehavior: Flickable.StopAtBounds
                model: Osk.page === "clip" ? Array.from(Settings.data.clipPins).map(t => ({ pinned: true, text: t }))
                                               .concat(Clipboard.entries.filter(e => !e.image).slice(0, 30)) : []
                delegate: Key {
                    required property var modelData
                    width: clipList.width
                    height: Theme.px(44)
                    label: (modelData.pinned ? "📌 " : "") + String(modelData.text || modelData.preview || "").replace(/\s+/g, " ").slice(0, 80)
                    accessibleName: Tr.t("Paste %1", String(modelData.text || modelData.preview || "").slice(0, 40))
                    onTapped: modelData.pinned ? Osk.typeText(modelData.text) : Clipboard.copyAndPaste(modelData)
                }
                Text {
                    anchors.centerIn: parent
                    visible: clipList.count === 0
                    text: Tr.t("Nothing copied yet")
                    color: Theme.dim
                    font.family: Theme.font
                    font.pixelSize: Theme.type("body")
                }
            }

            // the handwriting pad, in place of the letters; editing keys beside it
            RowLayout {
                visible: Osk.page === "write"
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.preferredHeight: Theme.px(3)
                spacing: Theme.px(6)
                Rectangle {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    radius: Theme.px(10)
                    color: Theme.alpha(Theme.text, 0.04)
                    border.color: Theme.stroke
                    WritePad { anchors.fill: parent; visible: Osk.page === "write" }
                }
                GridLayout {
                    Layout.fillHeight: true
                    Layout.preferredWidth: Theme.px(200)
                    columns: 2
                    rowSpacing: Theme.px(6)
                    columnSpacing: Theme.px(6)
                    Repeater {
                        model: [{ l: "⌫", k: "BackSpace" }, { l: "⌦", k: "Delete" }, { l: "⇥", k: "Tab" }, { l: "Esc", k: "Escape" },
                                { l: "←", k: "Left" }, { l: "→", k: "Right" }, { l: "↑", k: "Up" }, { l: "↓", k: "Down" }]
                        Key { required property var modelData; Layout.fillWidth: true; Layout.fillHeight: true; label: modelData.l; onTapped: Osk.press(modelData.k) }
                    }
                }
            }
            Repeater {
                model: Osk.page === "letters" || Osk.page === "symbols" ? win.rows : []
                RowLayout {
                    id: keyRow
                    required property var modelData
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    spacing: Theme.px(6)
                    Repeater {
                        model: keyRow.modelData
                        Key {
                            required property var modelData
                            readonly property string ch: Osk.shift ? modelData.s : modelData.n
                            // held single characters repeat; ⌫ repeats as a named
                            // key, while the shift key and multi-codepoint keys do not
                            alternates: win.alternatesFor(ch)
                            repeatKey: modelData.n === "⌫" ? "BackSpace"
                                : (modelData.n !== "⇧" && modelData.n.length === 1 && alternates.length === 0 ? ch : "")
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            Layout.preferredWidth: ch === "⇧" || ch === "⌫" ? 150 : 100
                            accent: (ch === "⇧" && Osk.shift) || ch === "्"
                            label: ch === "⇧" && Osk.capsLock ? "⇪" : ch
                            onTapped: win.tap(ch)
                        }
                    }
                }
            }

            // the bottom row: page, language, space, enter, hide
            RowLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                spacing: Theme.px(win.narrowBoard ? 3 : 6)
                Key { Layout.preferredWidth: Theme.px(win.narrowBoard ? 45 : 130); Layout.fillHeight: true; label: Osk.page !== "letters" ? "abc" : (Osk.lang === "mr" ? "?१२३" : "?123"); accessibleName: Osk.page === "letters" ? Tr.t("Numbers and symbols") : Tr.t("Letters"); onTapped: win.openPage(Osk.page === "letters" ? "symbols" : Osk.page) }
                // Ctrl and Alt, sticky (one tap: the next key; two: held); the tools are in the top bar
                Key { Layout.preferredWidth: Theme.px(win.narrowBoard ? 34 : 80); Layout.fillHeight: true; label: Osk.ctrl === 2 ? "Ctrl ●" : "Ctrl"; accent: Osk.ctrl > 0; onTapped: Osk.tapMod("ctrl") }
                Key { Layout.preferredWidth: Theme.px(win.narrowBoard ? 34 : 80); Layout.fillHeight: true; label: Osk.alt === 2 ? "Alt ●" : "Alt"; accent: Osk.alt > 0; onTapped: Osk.tapMod("alt") }
                Key { Layout.preferredWidth: Theme.px(win.narrowBoard ? 34 : 90); Layout.fillHeight: true; label: Osk.capsLock ? "⇪" : "⇧"; visible: Osk.isXkb; accent: Osk.shift; onTapped: Osk.tapShift() }
                Key {
                    id: globe
                    Layout.preferredWidth: Theme.px(win.narrowBoard ? 44 : 66)
                    Layout.fillHeight: true
                    icon: "preferences-desktop-locale"
                    accessibleName: Tr.t("Keyboard layouts")
                    onTapped: win.toggleLayouts()
                }
                // the space bar: the language in use; slide along it to move the cursor
                Key { Layout.fillWidth: true; Layout.fillHeight: true; label: win.sliding ? "◀ ▶" : win.layoutName; dim: true; isSpace: true; onTapped: Osk.press("space") }
                Key { Layout.preferredWidth: Theme.px(win.narrowBoard ? 45 : 130); Layout.fillHeight: true; label: Osk.remote ? Tr.t("Done") : "⏎"; accent: true; onTapped: Osk.remote ? Osk.commit() : Osk.press("Return") }
                // hide it to see the whole screen; the floating button (OskButton) or the bar brings it back
                Key { Layout.preferredWidth: Theme.px(win.narrowBoard ? 34 : 90); Layout.fillHeight: true; label: "⌄"; Accessible.name: Tr.t("Hide keyboard"); onTapped: Osk.remote ? Osk.cancelRemote() : Osk.toggle() }
            }
        }
    }

    component Key: Rectangle {
        id: key
        readonly property bool isOskKey: true
        property string label
        property bool accent: false
        property bool danger: false
        property string icon: ""
        property bool dim: false
        property bool bigLabel: false          // an emoji: drawn larger than a letter
        property bool isSpace: false           // the space bar: a slide moves the cursor
        property var alternates: []            // held: these to pick from (accents, a digit)
        property real pressX: 0
        signal tapped()
        signal held()
        property bool holdable: false      // has something to show when held: waits for the release
        property string repeatKey: ""      // non-empty: holding this key repeats it

        Accessible.role: Accessible.Button
        property string accessibleName: ""
        // instances may name themselves; the icon default must not overwrite it
        Accessible.name: key.accessibleName !== "" ? key.accessibleName : (key.icon !== "" ? Tr.t("Microphone") : key.label)
        Accessible.onPressAction: key.tapped()
        radius: Theme.px(10)
        color: key.danger ? Theme.red : key.accent ? Theme.accent : (area.pressed ? Theme.pressed : Theme.hover)
        // the controller's cursor
        border.width: Osk.padDriven && win.cursor === key ? 3 : 0
        border.color: Theme.accent
        scale: Osk.padDriven && win.cursor === key ? 1.06 : 1
        z: Osk.padDriven && win.cursor === key ? 1 : 0
        Behavior on scale { NumberAnimation { duration: Theme.anim / 2 } }
        Icon {
            visible: key.icon !== ""
            anchors.centerIn: parent
            name: key.icon
            size: Theme.px(22)
            color: key.accent || key.danger ? Theme.accentInk : Theme.text
        }
        Text {
            anchors.centerIn: parent
            width: Math.max(0, key.width - Theme.px(4))
            horizontalAlignment: Text.AlignHCenter
            elide: Text.ElideRight
            text: key.label
            color: key.accent ? Theme.accentInk : (key.dim ? Theme.dim : Theme.text)
            font.family: Theme.font
            font.pixelSize: (key.bigLabel ? 26 : key.label.length > 3 ? 13 : 20) * Theme.fontScale
        }
        MouseArea {
            id: area
            anchors.fill: parent
            // a key types on press (fast typing); one that can be held waits for the release
            onPressed: mouse => {
                key.pressX = mouse.x;
                win.altKey = null;
                if (!key.holdable) {
                    key.tapped();
                    if (key.repeatKey !== "")
                        Osk.startRepeat(key.repeatKey);
                }
            }
            onPositionChanged: mouse => { if (pressed) win.trackSwipe(key, area, mouse.x, mouse.y); }
            onReleased: { Osk.stopRepeat(); win.endSwipe(); }
            onCanceled: { Osk.stopRepeat(); win.endSwipe(); }
            onClicked: if (key.holdable) key.tapped()
            pressAndHoldInterval: 450
            onPressAndHold: {
                if (key.holdable) key.held();
                else if (key.alternates.length && !win.swiping) { Osk.stopRepeat(); win.showAlternates(key); }
            }
        }
    }
}
