// The dock, after Latte: pinned apps then whatever else is running, with
// parabolic zoom — the icon under the pointer and its neighbours swell along a
// smooth curve and grow upward — a bounce when an app is launched, and glowing
// indicators counting its windows (niri's event stream). Click focuses the
// app (again: the next window) or launches it; middle-click opens a new one;
// right-click pins or unpins. It stays (always), steps out of a window's way
// (smart: Services/Hiding) or waits below the edge (hide); hidden, it rises when
// the pointer rests against the bottom.
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import Quickshell.Widgets
import QtQuick
import QtQuick.Controls
import Qt.labs.folderlistmodel
import qs.Common
import qs.Services
import "../../Common/Gestures.js" as Hold

PanelWindow {
    id: win
    required property var modelData     // its screen: a dock on each
    screen: modelData
    visible: Settings.data.dock && !Lock.locked
    anchors.bottom: true
    // a classroom board's bar is at the bottom (docs/FORM-FACTORS.md): the dock
    // rides above it, still within reach, never under it
    readonly property real barLift: FormFactor.barEdge(output) === "bottom" ? Theme.barHeight + 8 : 0
    readonly property real phoneNavInset: phone && Settings.data.navButtons ? Theme.px(44) : 0
    margins.bottom: phone ? barLift + phoneNavInset : barLift
    // the screen's width: never resized on a pointer move, and never narrower than
    // the base. A width counted from the items once fell behind as the dock grew
    // (multitasking, show desktop, workspaces, the trash): the base outgrew its
    // surface and its rounded ends were cut off square. Input stays the dock's
    // own (mask: zone), so the transparent rest takes no clicks.
    implicitWidth: screen ? screen.width : 1920
    // room for a zoomed icon and its label (147 at 48 px: peak 79 + 68), and the menu above it while open
    implicitHeight: peak + 68 + (menuFor >= 0 ? Math.max(230, menuHeight + 40) : 0)
    color: "transparent"
    readonly property string mode: Settings.data.dockVisibility
    // always and smart keep their space (windows never tile under the dock); hide gives the windows the whole height
    exclusionMode: phone || mode === "hide" || !shown ? ExclusionMode.Ignore : ExclusionMode.Normal
    // a window maximized to the edges reaches the bottom edge: the dock gives it
    // that edge, and when the pointer brings it back it comes over the window
    // without the window being pushed up and down
    exclusiveZone: phone || mode === "hide" || !shown || filled ? 0 : base + 32 + barLift
    readonly property bool filled: !phone && Hiding.filled(output)
    WlrLayershell.namespace: "shani-dock"
    WlrLayershell.layer: WlrLayer.Top
    // the keyboard reaches the dock on request (Ui.dockFocus: IPC focusDock, a controller):
    // it takes the keyboard until Escape, never otherwise
    WlrLayershell.keyboardFocus: (Ui.dockFocus) && !Osk.remote ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
    BackgroundEffect.blurRegion: Settings.blurWanted && shown ? dockRegion : null
    Region { id: dockRegion; item: dock; radius: dock.radius }

    readonly property bool covered: mode === "smart" && (filled || Hiding.covered(output, "bottom", base + 32 + 2 + barLift, screen ? screen.height : 1080,
        ((screen ? screen.width : 1920) - dock.width) / 2, ((screen ? screen.width : 1920) + dock.width) / 2))
    readonly property bool phoneHasWindow: phone && Niri.windowsOn(allSpaces.find(w => w.is_active)).length > 0
    readonly property bool shown: menuFor >= 0 || dragging || Ui.dockFocus || (revealed && hover.hovered)
        || Niri.overviewOpen || (phone ? !phoneHasWindow && !Osk.shown : mode === "always" || (mode === "smart" && (!covered || Hiding.urgent)))
    Component.onCompleted: { Hiding.setDockShown(output, shown); Hiding.setDockFits(output, baseFits); }
    // the base fits its surface (the tests read it: a base wider than the surface
    // had its rounded ends cut off square)
    readonly property bool baseFits: dock.width <= width
    onBaseFitsChanged: Hiding.setDockFits(output, baseFits)
    readonly property var info: ({ base: Math.round(base), wanted: wanted, overflow: overflow, first: firstApp, cap: overflow ? appsCap : appCount, count: appCount })
    onInfoChanged: Hiding.setDockInfo(output, info)
    property bool dragging: false        // a file carried to the bottom edge brings the dock up to drop on
    // the first time a smart dock steps aside, say where it went - once
    onShownChanged: {
        Hiding.setDockShown(output, shown);
        if (!shown && !phone && (mode === "smart" || mode === "hide") && Settings.loaded && !Settings.data.dockHintSeen && modelData === Quickshell.screens[0])
            showHint();
    }
    function showHint() {
        Settings.data.dockHintSeen = true;     // (the first time it steps aside, or starts hidden)
        hintTimer.restart();
    }
    Timer { id: hintTimer; interval: 8000 }
    // pressure reveal (Pantheon, macOS): a hidden dock comes up after the pointer
    // rests against the bottom edge a moment, not as it passes on its way to a
    // window's bottom edge or a scrollbar
    property bool revealed: false
    Connections { target: hover; function onHoveredChanged() { if (!hover.hovered) { win.revealed = false; Qt.callLater(win.refit); } } }
    // Hidden, the dock takes input only on its edge strip (mask: edge), so any
    // hover on it then is the pointer at the edge. The strip's own HoverHandler
    // never saw it: the dock's items above it took the hover (measured with
    // dev/vpointer.py - the dock never came back for the pointer).
    Timer { interval: 150; running: hover.hovered && !win.shown && !win.revealed; onTriggered: win.revealed = true }
    property int menuFor: -1            // the cell whose right-click menu is open
    property string menuAppId: ""       // the app the open menu belongs to (survives reorder)
    property Item menuAnchor: null      // tile focus to restore when the menu closes
    property real menuHeight: 0         // the open menu's, which grows with an app's windows and actions
    property bool speedDialOpen: false  // the Speed Dial rows in the open app menu
    // An app's menu is about that app: the shell's tools are in the launcher,
    // the app grid and the sidebar's tiles, not in every app's right-click menu.
    function setMenu(index, anchor) {
        win.speedDialOpen = false;
        if (index >= 0 && index < win.items.length) {
            win.menuFor = index;
            win.menuAppId = win.items[index].id;
            if (anchor !== undefined)
                win.menuAnchor = anchor;
        } else {
            const a = win.menuAnchor;
            win.menuFor = -1;
            win.menuAppId = "";
            win.menuAnchor = null;
            if (a && a.visible && a.enabled)
                Qt.callLater(() => { if (a.visible && a.enabled) a.forceActiveFocus(Qt.TabFocusReason); });
        }
    }
    // `qs ipc call shell dockMenu <app>` opens an app's menu as a right-click would (the tests)
    Connections {
        target: Ui
        function onDockMenuChanged() {
            win.setMenu(Ui.dockMenu ? win.items.findIndex(x => x.id === Ui.dockMenu || (x.entry && x.entry.id === Ui.dockMenu)) : -1);
        }
    }
    // when hidden only a 4 px strip at the bottom edge takes input
    mask: Region { item: win.menuFor >= 0 ? whole : win.shown ? zone : edge }

    // this screen's workspaces, for the dock's switcher (Pantheon's): the ones in
    // use or shown; niri keeps one empty at the end, which "+" goes to
    readonly property string output: screen ? screen.name : Niri.focusedOutput
    readonly property var allSpaces: Niri.workspacesOn(output)
    readonly property var spaces: allSpaces.filter(w => w.is_active || Object.values(Niri.windows).some(x => x.workspace_id === w.id))
    function windowsOn(ws) { return Niri.windowsOn(ws); }
    function newWorkspace() { Niri.newWorkspaceOn(output); }
    // the left rail, when it is on, is where the workspaces are: the dock does
    // not show a second copy of them
    // Back and the keyboard as buttons on a touch screen, which has no keys
    // a phone's dock is its favourites only (up to five), as a phone's is; its
    // Back, Home and Recents are the navigation bar below it (Modules/PhoneNav)
    readonly property bool phone: FormFactor.of(output).profile === "phone"
    readonly property bool touchNav: Settings.data.navButtons && ["tablet", "board", "handheld"].indexOf(FormFactor.of(output).profile) >= 0
    readonly property bool spacesHere: !(Settings.data.leftRail && Settings.data.railContent !== "apps" && FormFactor.hasRail(output))
    // the apps (pinned, then running) and what a click does: one list with the
    // bar's taskbar and the rail (Services/Taskbar)
    readonly property var entryOf: Taskbar.entryOf
    readonly property var running: Taskbar.running
    readonly property var items: Taskbar.items
    // uninstalling an app (or its last window going away) can drop the cell a
    // menu was open on, and a reorder can move its index. Track by app id so
    // the menu follows its app, or closes when the app is gone.
    // onItemsChanged: if (menuFor >= items.length) menuFor = -1
    onItemsChanged: {
        if (menuFor < 0)
            return;
        if (menuFor < items.length && items[menuFor].id === menuAppId)
            return;
        const i = menuAppId ? items.findIndex(x => x.id === menuAppId) : -1;
        if (i >= 0)
            menuFor = i;
        else
            setMenu(-1);
    }

    // parabolic zoom: a subtle lift, not a magnifier, sized by Settings.dockZoom
    // (0 = flat; 0.12 by default like Latte's restrained setting) over base
    // (48 px by default, Settings.dockIconSize), falling off over about one icon
    // Too many apps for the screen: every icon shrinks evenly until the dock
    // fits (as macOS does), down to `floor`; past that the apps scroll
    // (appsView). Everything in the row scales with base, so the row's width
    // per pixel of icon (`perPx`) says the size that fits - measured, then
    // set, never bound to the row's own width (that would be a binding loop).
    readonly property real wanted: Settings.data.dockIconSize
    readonly property real floor: Math.min(wanted, Theme.px(28))
    property real fitBase: wanted
    readonly property real base: phone ? wanted : Math.max(floor, Math.min(wanted, fitBase))
    readonly property bool crowded: base < wanted - 0.5
    // past the floor: a window of the apps, moved by the wheel or the arrow
    // tiles at its ends; the dock's own tiles (the views, Shelf, Trash) stay
    property int firstApp: 0
    property int appsCap: 100000
    readonly property int appCount: phone ? 0 : items.length
    readonly property bool overflow: !phone && appCount > appsCap
    readonly property int hiddenBefore: overflow ? firstApp : 0
    readonly property int hiddenAfter: overflow ? Math.max(0, appCount - firstApp - appsCap) : 0
    // the wheel in whole notches: a touchpad's two-finger scroll sends many small
    // steps, which one app each would race through the dock
    property real wheelAcc: 0
    function wheelApps(e) {
        const d = Math.abs(e.angleDelta.y) >= Math.abs(e.angleDelta.x) ? e.angleDelta.y : e.angleDelta.x;
        wheelAcc += d;
        while (Math.abs(wheelAcc) >= 120) {
            scrollApps(wheelAcc < 0 ? 1 : -1);
            wheelAcc += wheelAcc < 0 ? 120 : -120;
        }
    }
    function scrollApps(by) {
        if (!overflow)
            return;
        firstApp = Math.max(0, Math.min(appCount - appsCap, firstApp + by));
    }
    function revealApp(i) {
        if (!overflow || i < 0)
            return;
        if (i < firstApp)
            firstApp = i;
        else if (i >= firstApp + appsCap)
            firstApp = i - appsCap + 1;
    }
    onAppCountChanged: { firstApp = Math.max(0, Math.min(firstApp, appCount - appsCap)); Qt.callLater(refit); }
    // an app brought forward from elsewhere (Alt+Tab, the launcher) comes into view
    Connections {
        target: Niri
        function onFocusedWindowIdChanged() {
            win.revealApp(win.items.findIndex(x => x.windows.some(w => w.id === Niri.focusedWindowId)));
        }
    }
    function refit() {
        // not while the pointer is on the dock: magnified icons change sizes under
        // it, and macOS keeps its dock's size while you are on it too
        if (phone || base <= 0 || hover.hovered)
            return;
        // counted, not measured: the dock's own tiles (each a fixed multiple of
        // base) plus every app at rest size. Reading the live row gave nonsense
        // while it re-laid itself out after a scroll (it once fitted 1 app).
        let own = 0, n = 0;
        for (const c of row.children) {
            if (!c.visible || c.isAppCell || c.isScroll || c.width <= 0)
                continue;
            own += c.width;
            n++;
        }
        const gap = row.spacing / base;                            // spacing per pixel of icon
        const ownPx = own / base;
        const room = width - Theme.px(48);
        // the whole row per pixel of icon, plus the half icon of base round it
        const perPx = ownPx + appCount + (n + appCount - 1) * gap + 0.5;
        const fit = Math.floor(room / perPx);
        if (Math.abs(fit - fitBase) >= 1)
            fitBase = fit;
        // once scrolling, it stops only with clear room (no flipping at the edge)
        if (fit >= floor + (overflow ? 2 : 0)) {
            appsCap = 100000;
            return;
        }
        // at the floor: as many apps as fit beside the dock's own tiles and the two arrows
        const cap = Math.max(1, Math.floor((room / floor - ownPx - (n + 1) * gap - 2 * (0.6 + gap) - 0.5) / (1 + gap)));
        if (cap !== appsCap)
            appsCap = cap;
        firstApp = Math.max(0, Math.min(firstApp, appCount - appsCap));
    }
    onWidthChanged: Qt.callLater(refit)
    onWantedChanged: { fitBase = wanted; Qt.callLater(refit); }
    // magnification: with icons shrunk to fit, the one under the pointer still
    // swells back towards the chosen size, as macOS's does (none at zoom 0)
    readonly property real peak: Math.round((Settings.data.dockZoom || 0) > 0
        ? Math.max(base * (1 + Settings.data.dockZoom), crowded ? wanted : 0) : base)
    property real pointerX: -1000
    function sizeAt(centerX) {
        if (!hover.hovered)
            return base;
        const d = (centerX - pointerX) / (base * 0.9);
        return base + (peak - base) * Math.exp(-d * d);
    }

    signal launched(string id)

    function activate(it) {
        if (Taskbar.activate(it))
            launched(it.id);
    }
    // move a pinned app one place along the pinned list
    function movePin(it, by) {
        const list = Array.from(Settings.data.dockPinned);
        const i = list.indexOf(it.entry ? it.entry.id : it.id), j = i + by;
        if (i < 0 || j < 0 || j >= list.length)
            return;
        list.splice(i, 1);
        list.splice(j, 0, it.entry ? it.entry.id : it.id);
        Settings.data.dockPinned = list;
    }
    function closeAll(it) {
        for (const w of it.windows)
            Niri.action("close-window", "--id", String(w.id));
    }
    function togglePin(it) {
        const list = Array.from(Settings.data.dockPinned);
        const i = list.indexOf(it.entry ? it.entry.id : it.id);
        if (i >= 0)
            list.splice(i, 1);
        else if (it.entry)
            list.push(it.entry.id);
        Settings.data.dockPinned = list;
    }
    // an app dragged from the launcher carries its desktop id as shani-app:<id>
    function dropAppId(d) {
        const t = String(d.text || "");
        return t.indexOf("shani-app:") === 0 ? t.slice("shani-app:".length) : "";
    }
    function pinApp(id) {
        if (!id || !win.entryOf(id) || !AppFilter.allowed(id))
            return;
        const list = Array.from(Settings.data.dockPinned);
        if (list.indexOf(id) < 0)
            Settings.data.dockPinned = list.concat([id]);
    }

    HoverHandler { id: hover }
    Item { id: whole; anchors.fill: parent }
    // a click anywhere else closes the menu
    MouseArea {
        objectName: "nav:pointer"          // a click outside closes the menu; Escape does with keys
        anchors.fill: parent
        visible: win.menuFor >= 0
        onClicked: win.setMenu(-1)
    }

    // input: the base plus the space a zoomed icon rises into
    Item {
        id: zone
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        width: dock.width
        height: win.peak + 60
    }
    Item {
        id: edge
        anchors.bottom: parent.bottom
        anchors.horizontalCenter: parent.horizontalCenter
        width: Math.min(parent.width, dock.width + 120)   // under the dock, not the whole screen's edge
        height: Theme.px(4)
        // a drag gives no hover: carrying a file to the edge raises the dock too
        DropArea { anchors.fill: parent; onEntered: { win.dragging = true; dragOff.restart(); } }
    }
    property int dropsIn: 0              // cells a drag is over now
    Timer { id: dragOff; interval: 2500; onTriggered: if (win.dropsIn <= 0) win.dragging = false; else restart() }

    // the slim base the icons stand on; it never zooms, the icons rise above it
    Glass {
        id: dock
        strong: true
        // even breathing room around the icons, at any size
        width: row.width + win.base * 0.5
        height: win.base * 1.42
        radius: height * 0.32
        anchors.horizontalCenter: parent.horizontalCenter
        y: win.shown ? parent.height - height - 10 : parent.height + 4
        Behavior on y { NumberAnimation { duration: Theme.mot(200); easing.type: Easing.OutCubic } }
        Behavior on width { NumberAnimation { duration: Theme.mot(90) } }
        // the gaps between tiles and the base's ends: the wheel moves along the apps there too
        WheelHandler {
            enabled: win.overflow
            onWheel: e => win.wheelApps(e)
        }
    }

    MouseArea {
        anchors.fill: row
        anchors.topMargin: -30
        hoverEnabled: true
        acceptedButtons: Qt.NoButton
        onPositionChanged: m => win.pointerX = mapToItem(row, m.x, m.y).x
        onExited: win.pointerX = -1000
    }

    Connections {
        target: Ui
        function onDockFocusChanged() { if (Ui.dockFocus) Ui.focusFirst(row); else win.setMenu(-1); }
    }
    Row {
        id: row
        // a tile appearing or going (a workspace, the rotate tile) can change the fit
        onWidthChanged: Qt.callLater(win.refit)
        focus: Ui.dockFocus
        // Escape: a menu first, then the dock gives the keyboard back; Home/End jump to the ends
        Keys.onPressed: e => {
            if (e.key === Qt.Key_Escape) {
                if (win.menuFor >= 0) win.setMenu(-1); else Ui.dockFocus = false;
            } else if (e.key === Qt.Key_Home) {
                Ui.focusFirst(row);
            } else if (e.key === Qt.Key_End) {
                const last = row.nextItemInFocusChain(false);
                if (last) last.forceActiveFocus(Qt.TabFocusReason);
            } else
                return;
            e.accepted = true;
        }
        anchors.horizontalCenter: dock.horizontalCenter
        anchors.bottom: dock.bottom
        anchors.bottomMargin: (dock.height - win.base) / 2
        spacing: Math.round(win.base * 0.18)

        // ---- the dock after Pantheon's (elementary OS 8): every item is an
        // app-sized square, so the row keeps one rhythm. First Multitasking View
        // and show the desktop; after the apps and a hairline, the workspaces -
        // each a square holding its apps, a 2x2 grid, the one shown tinted with
        // the accent (a click on it opens the overview) - and "+" for a new one.
        Row {
            id: controls
            visible: !win.phone           // a phone's Back, Home and Recents are its navigation bar (Modules/PhoneNav)
            spacing: row.spacing
            // a touch screen has no Back, Esc or Super key: Back here, as Android's
            // taskbar and the board makers' toolbars have it (Overview and Show
            // the desktop, next, are Recents and Home)
            DockTile {
                id: backTile
                visible: win.touchNav
                tip: Tr.t("Back")
                icon: "go-previous"
                onActivated: Ui.back()
                Icon { anchors.centerIn: parent; name: "go-previous"; size: parent.width * 0.5; color: Theme.text }
            }
            // Multitasking View (Pantheon's first item): every workspace and its windows
            DockTile {
                id: multi
                on: Niri.overviewOpen
                tip: Tr.t("Multitasking view")
                icon: "focus-windows"
                onActivated: Niri.action("toggle-overview")
                // two windows above a strip of workspaces, drawn as Pantheon's icon is
                Item {
                    anchors.centerIn: parent
                    width: parent.width * 0.56
                    height: width
                    readonly property color ink: multi.on ? Theme.accent : Theme.text
                    Rectangle { x: 0; y: 0; width: parent.width * 0.58; height: parent.height * 0.56; radius: Theme.px(3); color: parent.ink; opacity: 0.9 }
                    Rectangle { x: parent.width * 0.66; y: 0; width: parent.width * 0.34; height: parent.height * 0.25; radius: 2; color: parent.ink; opacity: 0.9 }
                    Rectangle { x: parent.width * 0.66; y: parent.height * 0.31; width: parent.width * 0.34; height: parent.height * 0.25; radius: 2; color: parent.ink; opacity: 0.9 }
                    Row {
                        anchors.bottom: parent.bottom
                        anchors.horizontalCenter: parent.horizontalCenter
                        spacing: parent.width * 0.08
                        Repeater {
                            model: 3
                            Rectangle { width: parent.parent.width * 0.26; height: parent.parent.height * 0.26; radius: 2; color: "transparent"; border.width: 1.5; border.color: parent.parent.ink }
                        }
                    }
                }
            }
            // held another way with auto-rotate off: turn the screen to match (a few seconds)
            DockTile {
                id: rotateTile
                visible: win.touchNav && AutoRotate.suggest !== ""
                on: true
                tip: Tr.t("Rotate the screen")
                icon: "object-rotate-right"
                onActivated: AutoRotate.rotateToHeld()
                Icon { anchors.centerIn: parent; name: "object-rotate-right"; size: parent.width * 0.5; color: Theme.accent }
            }
            // ...and the keyboard, for typing anywhere (a field in the shell opens it by itself)
            DockTile {
                id: keysTile
                visible: win.touchNav
                on: Osk.shown
                tip: Osk.shown ? Tr.t("Hide the keyboard") : Tr.t("Show the keyboard")
                icon: "input-keyboard"
                onActivated: Osk.toggle()
                Icon { anchors.centerIn: parent; name: "input-keyboard"; size: parent.width * 0.5; color: keysTile.on ? Theme.accent : Theme.text }
            }
            DockTile {
                id: desk
                on: Niri.desktopShown.length > 0
                tip: Tr.t("Show the desktop")
                icon: "computer"
                onActivated: Niri.showDesktop()
                // a small screen with nothing on it (drawn: icon themes disagree on this one)
                Item {
                    anchors.centerIn: parent
                    width: parent.width * 0.5
                    height: width * 0.86
                    readonly property color ink: desk.on ? Theme.accent : Theme.text
                    Rectangle {
                        width: parent.width
                        height: parent.height * 0.72
                        radius: Theme.px(4)
                        color: "transparent"
                        border.width: 2
                        border.color: parent.ink
                    }
                    Rectangle {
                        anchors.horizontalCenter: parent.horizontalCenter
                        anchors.bottom: parent.bottom
                        width: parent.width * 0.5
                        height: 2
                        radius: 1
                        color: parent.ink
                    }
                }
            }
        }
        // the two system buttons, then the apps: a hairline between, so each group reads as one
        DockSeparator { visible: !win.phone }

        // a phone's dock opens all its apps (a phone's app drawer); swiping up from
        // the bottom edge does the same (Modules/EdgeStrips)
        DockTile {
            id: appsTile
            visible: win.phone
            on: Ui.launcher
            tip: Tr.t("All apps")
            icon: "view-app-grid"
            onActivated: Ui.toggleLauncher("")
            Icon { anchors.centerIn: parent; name: "view-app-grid"; size: parent.width * 0.5; color: appsTile.on ? Theme.accent : Theme.text }
        }

        ScrollTile { id: prevApps; back: true; count: win.hiddenBefore }
        Repeater {
            model: win.phone ? win.items.filter(x => x.pinned).slice(0, 5) : win.items
            Item {
                id: cell
                required property var modelData
                required property int index
                readonly property bool menuOpen: win.menuFor >= 0        // the dock's (HoverPeek has its own `win`)
                // the pinned list's index, not the visible row's: a pin with no
                // desktop entry (uninstalled) or one AppFilter hides is skipped
                // above, so cell.index drifts while the real list does not
                readonly property int pinIndex: Settings.data.dockPinned.indexOf(modelData.entry ? modelData.entry.id : modelData.id)
                readonly property bool focused: modelData.windows.some(w => w.id === Niri.focusedWindowId)
                // the app's own count (LauncherEntry) when it gives one, else its notifications
                readonly property var launcherEntry: LauncherEntries.of(modelData.entry, modelData.id)
                readonly property int badge: launcherEntry && launcherEntry.countVisible ? launcherEntry.count : Notifs.countFor(modelData.entry, modelData.id)
                readonly property real progress: launcherEntry && launcherEntry.progressVisible ? Math.max(0, Math.min(1, launcherEntry.progress)) : -1
                Accessible.role: Accessible.Button
                Accessible.name: (modelData.entry ? modelData.entry.name : modelData.id)
                    + (badge ? ", " + (badge === 1 ? Tr.t("1 notification") : Tr.t("%1 notifications", badge)) : "")
                    + (progress >= 0 ? ", " + Tr.t("%1% done", Math.round(progress * 100)) : "")
                    // the dots are drawn, not spoken: say how many windows and
                    // whether this one is a pin, so the reader matches the eye
                    + (modelData.windows.length ? ", " + (modelData.windows.length === 1 ? Tr.t("1 window") : Tr.t("%1 windows", modelData.windows.length)) : "")
                    + (modelData.pinned ? ", " + Tr.t("Pinned") : "")
                    + (cell.locked ? ", " + Tr.t("Kept open") : "")
                Accessible.onPressAction: win.activate(modelData)
                // the cell's centre in the row, at base size (stable, so the curve does not chase itself)
                readonly property bool isAppCell: true                    // refit counts the apps itself
                readonly property bool locked: modelData.windows.length > 0 && AppLocks.isLocked(modelData.windows[0])
                readonly property int slot: index - win.hiddenBefore      // its place among the apps shown
                visible: !win.overflow || (slot >= 0 && slot < win.appsCap)
                readonly property real restCenter: controls.width + row.spacing + (win.overflow ? prevApps.width + row.spacing : 0)
                    + slot * (win.base + row.spacing) + win.base / 2
                readonly property real size: win.sizeAt(restCenter)
                width: size
                height: size
                Behavior on width { NumberAnimation { duration: Theme.mot(120); easing.type: Easing.OutCubic } }

                AppIcon {
                    id: icon
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.bottom: parent.bottom
                    implicitSize: cell.size
                    icon: cell.modelData.entry ? cell.modelData.entry.icon : cell.modelData.id
                    name: cell.modelData.entry ? cell.modelData.entry.name : cell.modelData.id

                    // launch lift: a small hop, not a bounce
                    transform: Translate { id: lift; y: 0 }
                    SequentialAnimation {
                        id: bounce
                        loops: 2
                        NumberAnimation { target: lift; property: "y"; to: -10; duration: Theme.mot(180); easing.type: Easing.OutQuad }
                        NumberAnimation { target: lift; property: "y"; to: 0; duration: Theme.mot(200); easing.type: Easing.OutCubic }
                    }
                }
                // a download's or a copy's progress, as the app reports it
                Rectangle {
                    visible: cell.progress >= 0
                    anchors.horizontalCenter: icon.horizontalCenter
                    anchors.bottom: icon.bottom
                    anchors.bottomMargin: 2
                    width: icon.width * 0.8
                    height: Theme.px(5)
                    radius: 2.5
                    color: Theme.alpha(Theme.bg, 0.8)
                    Rectangle {
                        width: parent.width * Math.max(0, cell.progress)
                        height: parent.height
                        radius: parent.radius
                        color: Theme.accent
                        Behavior on width { NumberAnimation { duration: Theme.anim } }
                    }
                }
                // kept open by Close all (Services/AppLocks): a small lock, as on Android's card
                Rectangle {
                    visible: cell.locked
                    anchors.left: icon.left
                    anchors.top: icon.top
                    anchors.topMargin: -2
                    anchors.leftMargin: -2
                    width: Math.max(Theme.px(14), cell.size * 0.36)
                    height: width
                    radius: width / 2
                    color: Theme.bg
                    border.width: 1
                    border.color: Theme.stroke
                    Icon { anchors.centerIn: parent; name: "changes-prevent-symbolic"; size: parent.width * 0.62; color: Theme.accent }
                }
                // unread notifications (macOS's red badge, Android's dot)
                Rectangle {
                    visible: cell.badge > 0
                    anchors.right: icon.right
                    anchors.top: icon.top
                    anchors.topMargin: -2
                    anchors.rightMargin: -2
                    height: Theme.px(18)
                    width: Math.max(18, badgeText.implicitWidth + 10)
                    radius: Theme.px(9)
                    color: Theme.red
                    border.width: 1.5
                    border.color: Theme.bg
                    Text {
                        id: badgeText
                        anchors.centerIn: parent
                        text: cell.badge > 99 ? "99+" : cell.badge
                        color: "white"
                        font.family: Theme.font
                        font.pixelSize: Theme.type("caption")
                        font.weight: Font.DemiBold
                    }
                }
                Connections {
                    target: win
                    function onLaunched(id) {
                        if (id === cell.modelData.id)
                            bounce.restart();
                    }
                }

                // Latte-style indicators: glowing pips, a bar for the focused app
                Row {
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.top: parent.bottom
                    anchors.topMargin: 2
                    spacing: Theme.px(3)
                    Repeater {
                        model: Math.min(3, cell.modelData.windows.length)
                        Rectangle {
                            required property int index
                            readonly property bool activePip: cell.focused && index === 0
                            width: activePip ? 14 : 5
                            height: Theme.px(4)
                            radius: 2
                            color: activePip ? Theme.accent : Theme.dim
                            Rectangle {
                                anchors.centerIn: parent
                                width: parent.width + 6
                                height: parent.height + 6
                                radius: height / 2
                                color: Theme.alpha(parent.color, 0.25)
                                z: -1
                            }
                        }
                    }
                    // the pips stop at three: say how many more windows there are
                    Text {
                        visible: cell.modelData.windows.length > 3
                        text: "+" + (cell.modelData.windows.length - 3)
                        color: Theme.text
                        font.family: Theme.font
                        font.pixelSize: Theme.type("caption")
                        font.weight: Font.DemiBold
                    }
                }

                // files dragged onto an app open in it (Plank, the macOS dock, the taskbar)
                DropArea {
                    id: drop
                    anchors.fill: parent
                    property bool pinDrag: false
                    onEntered: d => {
                        win.dropsIn++;
                        drop.pinDrag = !!win.dropAppId(d);
                        d.accept((drop.pinDrag || (d.hasUrls && cell.modelData.entry)) ? Qt.CopyAction : Qt.IgnoreAction);
                    }
                    onExited: { win.dropsIn = Math.max(0, win.dropsIn - 1); drop.pinDrag = false; dragOff.restart(); }
                    // held there: its windows come forward one by one, to drop into one of them
                    Timer {
                        interval: 700
                        repeat: true
                        running: drop.containsDrag && !drop.pinDrag && cell.modelData.windows.length > 0
                        onTriggered: win.activate(cell.modelData)
                    }
                    onDropped: d => {
                        win.dropsIn = 0; win.dragging = false;
                        const appId = win.dropAppId(d);
                        if (appId) {
                            win.pinApp(appId);
                            drop.pinDrag = false;
                            bounce.restart();
                            return;
                        }
                        drop.pinDrag = false;
                        if (!cell.modelData.entry)
                            return;
                        const files = d.urls.map(u => decodeURIComponent(String(u).replace(/^file:\/\//, "")));
                        Ui.openFilesWith(cell.modelData.entry.id, files);
                        bounce.restart();
                    }
                }
                Rectangle {
                    visible: drop.containsDrag
                    anchors.fill: parent
                    anchors.margins: -4
                    radius: Theme.px(12)
                    color: Theme.accentSoft
                    border.color: Theme.accent
                    z: -1
                }
                MouseArea {
                    id: area
                    anchors.fill: parent
                    hoverEnabled: true
                    acceptedButtons: Qt.LeftButton | Qt.MiddleButton | Qt.RightButton
                    cursorShape: Qt.PointingHandCursor
                    onEntered: hoverPeek.forceActive()
                    onExited: hoverPeek.cancel()
                    onPressAndHold: win.setMenu(cell.index, tileFocus)
                    onWheel: w => {
                        // more apps than fit: the wheel moves along them
                        if (win.overflow) {
                            win.wheelApps(w);
                            return;
                        }
                        const ids = cell.modelData.windows.filter(x => !Niri.isMinimised(x)).map(x => x.id).sort((p, q) => p - q);
                        if (!ids.length)
                            return;
                        const cur = ids.indexOf(Niri.focusedWindowId), by = w.angleDelta.y < 0 ? 1 : -1;
                        Niri.focusWin(Niri.windows[ids[cur < 0 ? 0 : (cur + by + ids.length) % ids.length]]);
                    }
                    onClicked: e => {
                        if (e.button === Qt.RightButton)
                            win.setMenu(win.menuFor === cell.index ? -1 : cell.index, tileFocus);
                        else if (e.button === Qt.MiddleButton && cell.modelData.entry) {
                            Launch.app(cell.modelData.entry.id);
                            bounce.restart();
                        } else
                            win.activate(cell.modelData);
                    }
                }
                // hover preview: a cropped capture of the window this tile
                // represents (only when it has a running window)
                HoverPeek {
                    id: hoverPeek
                    // the delegate can be torn down while this is still being
                    // evaluated, and then modelData is null
                    // `win` here is HoverPeek's own (the window to show): the dock's menu state comes through the cell
                    visible: cell.modelData && cell.modelData.windows.length > 0 && !cell.menuOpen
                    function previewWindow() {
                        if (!cell.modelData) return null;
                        const ws = cell.modelData.windows.filter(x => !Niri.isMinimised(x));
                        const focus = ws.find(x => x.id === Niri.focusedWindowId);
                        return focus || (Niri.windows[ws[0] && ws[0].id] || ws[0] || null);
                    }
                    function previewOutput() {
                        const w = previewWindow();
                        const ws = w ? Niri.workspaces.find(x => x.id === w.workspace_id) : null;
                        return ws ? ws.output : Niri.focusedOutput;
                    }
                    win: previewWindow()
                    output: previewOutput()
                    delay: 250
                }
                // keyboard and controller: Enter opens or focuses it, Menu (X) its menu
                KeyFocus {
                    id: tileFocus
                    name: cell.Accessible.name
                    radius: Theme.px(12)
                    onActivated: { win.activate(cell.modelData); Ui.dockFocus = false; }
                    menuable: true
                    onMenu: { win.setMenu(cell.index, tileFocus); Ui.focusFirst(menuBox); }
                }
                // the right-click menu: what can be done with this app
                Glass {
                    id: menuBox
                    visible: win.menuFor === cell.index
                    onHeightChanged: if (visible) win.menuHeight = height
                    onVisibleChanged: if (visible) win.menuHeight = height
                    strong: true
                    radius: Theme.px(12)
                    width: Theme.px(190)
                    height: Math.min(menuCol.implicitHeight + 12, Theme.px(420))
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.bottom: parent.top
                    anchors.bottomMargin: Theme.px(16)
                    z: 10
                    Accessible.role: Accessible.Pane
                    Accessible.name: cell.modelData.entry ? cell.modelData.entry.name : cell.modelData.id
                    // many windows/actions: the menu scrolls, capped
                    Flickable {
                        anchors.fill: parent
                        anchors.margins: Theme.px(6)
                        clip: true
                        contentHeight: menuCol.implicitHeight
                        boundsBehavior: Flickable.StopAtBounds
                        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
                    Column {
                        id: menuCol
                        width: parent.width
                        Repeater {
                            model: [
                                // its windows by title (the taskbar's window list), then the
                                // app's own actions (Plank's and Windows' jump list)
                                ...cell.modelData.windows.slice(0, 8).map(w => ({ label: (Niri.isMinimised(w) ? "▾ " : "") + ((Niri.windows[w.id] || w).title || cell.modelData.id), show: true, sep: false,
                                    run: () => Niri.focusWin(w) })),
                                // Speed Dial's own pins, from the same service the Files
                                // sidebar uses. The first row expands a short list; each
                                // place opens through SpeedDial.open (dirs in Files).
                                { label: Tr.t("Open Speed Dial place…"), sep: cell.modelData.windows.length > 0, show: SpeedDial.places().length > 0, keep: true,
                                  run: () => { win.speedDialOpen = !win.speedDialOpen; Ui.focusFirst(menuBox); } },
                                ...(win.speedDialOpen ? SpeedDial.places().slice(0, 10).map(p => ({
                                    label: "  " + p.name + " · " + p.section, show: true, sep: false,
                                    run: () => SpeedDial.open(p.path) })) : []),
                                ...(cell.modelData.entry ? Array.from(cell.modelData.entry.actions).slice(0, 6).map((act, i) => ({ label: act.name, show: true, sep: i === 0 && cell.modelData.windows.length > 0,
                                    run: () => { Launch.app(cell.modelData.entry.id, { action: act.id }); bounce.restart(); } })) : []),
                                { label: Tr.t("New window"), sep: true, show: !!cell.modelData.entry, run: () => { Launch.app(cell.modelData.entry.id); bounce.restart(); } },
                                { label: "Open on " + (Gpu.other ? Gpu.other.name.split(" ").slice(0, 3).join(" ") : "the other GPU"), show: !!cell.modelData.entry && Gpu.hasChoice,
                                  run: () => { Gpu.launchOnOther(cell.modelData.entry.id); bounce.restart(); } },
                                { label: cell.modelData.pinned ? "Unpin from dock" : "Pin to dock", show: !!cell.modelData.entry, run: () => win.togglePin(cell.modelData) },
                                { label: Tr.t("Move left"), show: cell.modelData.pinned && cell.pinIndex > 0, run: () => win.movePin(cell.modelData, -1) },
                                { label: Tr.t("Move right"), show: cell.modelData.pinned && cell.pinIndex < Settings.data.dockPinned.length - 1, run: () => win.movePin(cell.modelData, 1) },
                                // Android's lock: "Close all" (the overview's) leaves a kept app open
                                { label: cell.locked ? Tr.t("Let Close all close it") : Tr.t("Keep open when closing all"), show: cell.modelData.windows.length > 0,
                                  run: () => AppLocks.toggle(cell.modelData.windows[0].app_id) },
                                { label: cell.modelData.windows.length > 1 ? "Close " + cell.modelData.windows.length + " windows" : "Close window", sep: true, danger: true, show: cell.modelData.windows.length > 0, run: () => win.closeAll(cell.modelData) }
                            ].filter(x => x.show)
                            Rectangle {
                                required property var modelData
                                required property int index
                                width: menuCol.width
                                height: Theme.px(30)
                                radius: Theme.px(8)
                                Rectangle {
                                    visible: !!parent.modelData.sep && parent.index > 0
                                    width: parent.width - 16; x: 8; height: 1; y: -1
                                    color: Theme.stroke
                                }
                                color: item.containsMouse ? Theme.hover : "transparent"
                                Accessible.role: Accessible.MenuItem
                                Accessible.name: modelData.label
                                // what it needs taken first: an entry that changes the menu (the lock's
                                // label) rebuilds it, and this delegate is gone once run returns
                                Accessible.onPressAction: { const d = win, f = tileFocus, e = modelData; e.run(); if (!e.keep) { d.setMenu(-1); f.forceActiveFocus(Qt.TabFocusReason); } }
                                Text {
                                    anchors.verticalCenter: parent.verticalCenter
                                    x: 10
                                    text: parent.modelData.label
                                    width: parent.width - 20
                                    elide: Text.ElideRight
                                    color: !!parent.modelData.danger ? Theme.danger : Theme.text
                                    font.family: Theme.font
                                    font.pixelSize: Theme.type("body")
                                }
                                MouseArea {
                                    id: item
                                    anchors.fill: parent
                                    hoverEnabled: true
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: { const d = win, f = tileFocus, e = parent.modelData; e.run(); if (!e.keep) { d.setMenu(-1); f.forceActiveFocus(Qt.TabFocusReason); } }
                                }
                                KeyFocus { radius: Theme.px(8); onActivated: { parent.modelData.run(); if (!parent.modelData.keep) { win.setMenu(-1); tileFocus.forceActiveFocus(Qt.TabFocusReason); } } }
                            }
                        }
                    }
                    }
                }
                ToolTipText {
                    visible: area.containsMouse && win.menuFor < 0
                    text: (cell.modelData.entry ? cell.modelData.entry.name : cell.modelData.id)
                        + (cell.modelData.windows.length ? " — " + (cell.modelData.windows.length === 1 ? Tr.t("1 window") : Tr.t("%1 windows", cell.modelData.windows.length)) : "")
                        + (cell.modelData.pinned ? " · " + Tr.t("Pinned") : "")
                }
            }
        }


        // the shelf (Yoink's, in the dock): drop files here to keep them for later;
        // they wait at the top of the sidebar's Shelf, and drag out from there
        ScrollTile { id: nextApps; back: false; count: win.hiddenAfter }
        DockTile {
            id: shelfTile
            visible: !win.phone
            tip: Shelf.parked.length ? Tr.t("Shelf: %1 kept for later - drop more here", Shelf.parked.length)
                                     : Tr.t("Shelf: drop files here to keep them for later")
            Accessible.name: Tr.t("Shelf")
            on: shelfDrop.containsDrag
            onActivated: Ui.toggleControlCenter()
            Icon { anchors.centerIn: parent; name: "user-bookmarks"; size: parent.width * 0.46; color: shelfTile.on ? Theme.accent : Theme.text }
            Rectangle {
                visible: Shelf.parked.length > 0
                anchors.right: parent.right; anchors.top: parent.top
                width: Math.max(16, countText.implicitWidth + 8); height: Theme.px(16); radius: Theme.px(8)
                color: Theme.accent
                Text { id: countText; anchors.centerIn: parent; text: Shelf.parked.length; color: Theme.accentInk; font.family: Theme.font; font.pixelSize: Theme.type("caption"); font.weight: Font.DemiBold }
            }
            DropArea {
                id: shelfDrop
                anchors.fill: parent
                onEntered: d => { win.dropsIn++; d.accept(d.hasUrls ? Qt.CopyAction : Qt.IgnoreAction); }
                onExited: { win.dropsIn = Math.max(0, win.dropsIn - 1); dragOff.restart(); }
                onDropped: d => { win.dropsIn = 0; win.dragging = false; Shelf.park(d.urls); d.acceptProposedAction(); }
            }
        }
        DockSeparator { visible: win.spacesHere && !win.phone }
        Repeater {
            model: win.spacesHere && !win.phone ? win.spaces.concat([null]) : []
            DockTile {
                id: wsCell
                required property var modelData
                required property int index
                readonly property bool plus: modelData === null
                readonly property var wins: plus ? [] : win.windowsOn(modelData)
                on: !plus && modelData.is_active
                tip: plus ? Tr.t("New workspace") : on ? Tr.t("All workspaces") : Tr.t("Workspace %1", index + 1)
                Accessible.name: plus ? Tr.t("New workspace")
                    : Tr.t("Workspace %1", index + 1) + ", " + (wins.length === 1 ? Tr.t("1 window") : Tr.t("%1 windows", wins.length))
                onActivated: {
                    if (plus) win.newWorkspace();
                    else if (on) Niri.action("toggle-overview");
                    else Niri.focusWorkspace(modelData);
                }
                Icon {
                    visible: wsCell.plus
                    anchors.centerIn: parent
                    name: "list-add"
                    size: parent.width * 0.42
                    color: Theme.dim
                }
                // nothing open there: its number
                Text {
                    visible: !wsCell.plus && wsCell.wins.length === 0
                    anchors.centerIn: parent
                    text: wsCell.index + 1
                    color: wsCell.on ? Theme.accent : Theme.dim
                    font.family: Theme.font
                    font.pixelSize: parent.height * 0.4
                    font.weight: Font.DemiBold
                }
                Grid {
                    visible: !wsCell.plus && wsCell.wins.length > 0
                    anchors.centerIn: parent
                    columns: 2
                    spacing: parent.width * 0.06
                    Repeater {
                        model: wsCell.wins.slice(0, 4)
                        AppIcon {
                            required property var modelData
                            readonly property var entry: win.entryOf(modelData.app_id || "")
                            implicitSize: wsCell.width * 0.34
                            icon: entry ? entry.icon : (modelData.app_id || "")
                            name: entry ? entry.name : (modelData.app_id || "")
                        }
                    }
                }
                // more windows than the four shown: a +N badge, so the strip
                // never silently hides windows (niri-workspace-stack)
                Text {
                    visible: !wsCell.plus && wsCell.wins.length > 4
                    anchors { right: parent.right; bottom: parent.bottom; margins: Theme.px(1) }
                    text: "+" + (wsCell.wins.length - 4)
                    color: Theme.text
                    font.family: Theme.font
                    font.pixelSize: Math.max(7, wsCell.width * 0.16)
                    font.weight: Font.DemiBold
                }
            }
        }
        // the trash, last: drop files to throw them away; a click opens it in
        // Files; right-click twice empties it. Watched by inotify, never polled.
        DockSeparator { visible: Settings.data.dockTrash && !win.phone }
        DockTile {
            id: trashTile
            visible: Settings.data.dockTrash && !win.phone
            property bool arming: false
            readonly property int count: trashFiles.count
            onCountChanged: Ui.trashCount = count
            tip: arming ? Tr.t("Right-click again to empty the trash")
                : count > 0 ? Tr.t("Trash: %1 - drop files here, right-click to empty").arg(count === 1 ? Tr.t("1 item") : Tr.t("%1 items").arg(count))
                : Tr.t("Trash is empty - drop files here")
            Accessible.name: Tr.t("Trash")
                + (count ? ", " + (count === 1 ? Tr.t("1 item") : Tr.t("%1 items").arg(count)) : "")
                + (arming ? ", " + Tr.t("Right-click again to empty the trash") : "")
            on: trashDrop.containsDrag || arming
            onActivated: Qt.openUrlExternally("trash:///")
            readonly property string trashDir: (Quickshell.env("XDG_DATA_HOME") || Quickshell.env("HOME") + "/.local/share") + "/Trash/files"
            // made first: a FolderListModel on a folder that is not there lists / instead
            Process { running: true; command: ["mkdir", "-p", trashTile.trashDir]; onExited: trashFiles.folder = "file://" + trashTile.trashDir }
            FolderListModel {
                id: trashFiles
                showHidden: true
                showDirs: true
            }
            Icon { anchors.centerIn: parent; name: trashTile.count > 0 ? "user-trash-full" : "user-trash"; size: parent.width * 0.5; color: trashTile.arming ? Theme.danger : Theme.text }
            Timer { running: trashTile.arming; interval: 4000; onTriggered: trashTile.arming = false }
            // the Menu key (a controller's X) is the right-click: arm, then empty
            onMenuRequested: requestEmpty()
            function requestEmpty() {
                if (count === 0)
                    return;
                if (arming) {
                    arming = false;
                    Quickshell.execDetached(["gio", "trash", "--empty"]);
                } else {
                    arming = true;
                }
            }
            MouseArea {
                id: trashMenu
                anchors.fill: parent
                acceptedButtons: Qt.LeftButton | Qt.RightButton
                // a finger has no right button: a long press arms the bin
                property var held: Hold.state()
                onPressed: Hold.press(held)
                onPressAndHold: Hold.hold(held)
                onClicked: e => {
                    if (Hold.swallowed(held) || e.button === Qt.RightButton)
                        trashTile.requestEmpty();
                    else
                        trashTile.activated();
                }
            }
            DropArea {
                id: trashDrop
                anchors.fill: parent
                onEntered: d => { win.dropsIn++; d.accept(d.hasUrls ? Qt.MoveAction : Qt.IgnoreAction); }
                onExited: { win.dropsIn = Math.max(0, win.dropsIn - 1); dragOff.restart(); }
                onDropped: d => {
                    win.dropsIn = 0; win.dragging = false;
                    Quickshell.execDetached(["gio", "trash"].concat(d.urls.map(u => String(u))));
                    d.acceptProposedAction();
                }
            }
        }
    }

    // an app-sized square for the dock's own controls: a soft translucent tile,
    // tinted with the accent when it is "on", lifted a touch under the pointer
    // the ends of the apps when not all fit: which way, and how many are there
    component ScrollTile: Item {
        id: st
        property bool back: false
        property int count: 0
        readonly property bool isScroll: true
        visible: win.overflow
        width: Math.round(win.base * 0.6)
        height: win.base
        opacity: count > 0 ? 1 : 0.35
        Accessible.role: Accessible.Button
        Accessible.name: back ? Tr.t("%1 more apps before", count) : Tr.t("%1 more apps after", count)
        function page() { win.scrollApps((st.back ? -1 : 1) * Math.max(1, win.appsCap - 1)); }
        Accessible.onPressAction: page()
        Column {
            anchors.centerIn: parent
            spacing: 0
            Icon { anchors.horizontalCenter: parent.horizontalCenter; name: st.back ? "go-previous" : "go-next"; size: win.base * 0.4; color: stArea.containsMouse ? Theme.accent : Theme.text }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                visible: st.count > 0
                text: String(st.count)
                color: Theme.dim
                font.family: Theme.font
                font.pixelSize: Math.max(Theme.type("caption") - 2, win.base * 0.26)
            }
        }
        MouseArea {
            id: stArea
            anchors.fill: parent
            hoverEnabled: true
            enabled: st.count > 0
            cursorShape: Qt.PointingHandCursor
            onClicked: st.page()
            onWheel: w => win.wheelApps(w)
        }
        KeyFocus { name: st.Accessible.name; onActivated: st.page() }
    }
    component DockTile: Item {
        id: tile
        property bool on: false
        property string tip: ""
        // the icon theme's own icon (Papirus has multitasking-view, show-desktop):
        // drawn like an app; the tile and its drawn glyph only where a theme has none
        property string icon: ""
        readonly property string themed: AppIconPath.pathFor(icon, true)
        signal activated()
        signal menuRequested()
        default property alias content: face.data
        width: win.base
        height: win.base
        IconImage {
            visible: tile.themed !== ""
            anchors.centerIn: parent
            implicitSize: win.base * (tileArea.pressed ? 0.94 : 1)
            source: tile.themed
            Behavior on implicitSize { NumberAnimation { duration: Theme.anim } }
        }
        // on (the overview open, the desktop shown): a pip below, like a running app
        Rectangle {
            visible: tile.themed !== "" && tile.on
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.top: parent.bottom
            anchors.topMargin: 2
            width: Theme.px(14)
            height: Theme.px(4)
            radius: 2
            color: Theme.accent
        }
        Accessible.role: Accessible.Button
        Accessible.name: tip
        Accessible.onPressAction: activated()
        Rectangle {
            id: face
            visible: tile.themed === ""
            anchors.fill: parent
            anchors.margins: win.base * 0.04
            radius: width * 0.24
            color: tile.on ? Theme.accentSoft : Theme.alpha(Theme.text, tileArea.containsMouse ? 0.14 : 0.08)
            border.width: tile.on ? 1.5 : 1
            border.color: tile.on ? Theme.accent : Theme.alpha(Theme.text, 0.08)
            scale: tileArea.pressed ? 0.94 : 1
            Behavior on color { ColorAnimation { duration: Theme.anim } }
            Behavior on scale { NumberAnimation { duration: Theme.anim } }
        }
        MouseArea {
            id: tileArea
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: tile.activated()
        }
        KeyFocus { name: tile.Accessible.name; radius: width * 0.24; menuable: true; onActivated: tile.activated(); onMenu: tile.menuRequested() }
        ToolTipText { visible: tileArea.containsMouse; text: tile.tip }
    }

    component DockSeparator: Item {
        width: Theme.px(13)
        height: win.base
        Rectangle {
            anchors.centerIn: parent
            width: 1
            height: win.base * 0.56
            radius: 0.5
            color: Theme.alpha(Theme.text, 0.14)
        }
    }

    component ToolTipText: Glass {
        property alias text: tip.text
        strong: true
        width: tip.implicitWidth + 16
        height: Theme.px(24)
        radius: Theme.px(8)
        anchors.horizontalCenter: parent.horizontalCenter
        y: -32
        Text {
            id: tip
            anchors.centerIn: parent
            color: Theme.text
            font.family: Theme.font
            font.pixelSize: Theme.type("small")
        }
    }

    Rectangle {
        visible: hintTimer.running && !win.shown
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: Theme.px(12)
        width: hintRow.implicitWidth + 28
        height: hintRow.implicitHeight + 16
        radius: height / 2
        color: Theme.alpha(Theme.bg, 0.92)
        border.width: 1
        border.color: Theme.accentLine
        Row {
            id: hintRow
            anchors.centerIn: parent
            spacing: Theme.px(8)
            Icon { name: "go-down"; size: Theme.px(16); color: Theme.accent; anchors.verticalCenter: parent.verticalCenter }
            Text { text: Tr.t("The dock steps aside for your windows — rest the pointer on the bottom edge to bring it back"); color: Theme.text; font.family: Theme.font; font.pixelSize: Theme.type("body") }
        }
    }
}
