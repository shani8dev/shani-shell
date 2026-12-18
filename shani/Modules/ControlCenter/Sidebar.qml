// The sidebar (after Budgie's Raven): one column sliding in from the right edge,
// everything you reach for without opening an app. Top to bottom: the hour and
// the power row, sliders, the quick-settings tiles and their detail lists, a
// calendar, what is playing, and the notifications — each with "Ask Chronoa".
// A tile appears only where it can work (no flashlight on a desktop, no
// auto-rotate without an accelerometer).
import Quickshell
import Quickshell.Wayland
import Quickshell.Widgets
import Quickshell.Services.Mpris
import Quickshell.Services.Pipewire
import Quickshell.Services.Notifications
import Quickshell.Bluetooth
import Quickshell.Networking
import QtQuick
import QtQuick.Layouts
import QtQuick.Controls
import qs.Common
import qs.Services
import qs.Modules.Notifications
import "../../Common/Gestures.js" as G

PanelWindow {
    id: win
    // after the opening focus (Ui.focusFirst keeps the first control in view,
    // which scrolled straight back to the top) and the details' own layout
    Timer { id: detailsScroll; interval: 200; onTriggered: win.showDetails() }
    // a section jump stays pending until the column has settled tall enough
    // to actually reach it (notes/details load async and grow the column)
    property bool scrollPending: false
    function showDetails() {
        if (Ui.expanded === "")
            return;
        scrollPending = true;
        applyScroll();
        // and the keyboard with it: focus left on the first control at the top
        // pulled the panel back up the moment anything in the list relaid out
        // (a rename, a device connecting), since the focused control is kept in view.
        // The bell's section has no detail pane, so focus lands there instead.
        if (!win.narrow)
            Ui.focusFirst(Ui.expanded === "notifications" ? notifSection : details);
    }
    function applyScroll() {
        // the bell's "notifications" has no detail pane: its section is at
        // the foot of the column. Anything else unknown opens at the sliders.
        const target = Ui.expanded === "notifications" ? notifSection
            : details.visible ? details : null;
        if (!target || Ui.expanded === "") {
            scrollPending = false;
            return;
        }
        const top = target.y - Theme.px(8);
        // already on screen: do not jump (expanding from a tile in view
        // used to yank the column away from under the pointer)
        if (top >= flick.contentY && top < flick.contentY + flick.height) {
            scrollPending = false;
            return;
        }
        flick.contentY = Math.max(flick.originY, Math.min(top, flick.originY + flick.contentHeight - flick.height));
        // clamped short of the target: stay pending for the next relayout
        if (top >= flick.contentY && top < flick.contentY + flick.height)
            scrollPending = false;
    }
    screen: Ui.screen
    Accessible.role: Accessible.Pane
    Accessible.name: Tr.t("Control centre")
    // a phone: the sidebar is a shade that covers the screen, so while it is
    // closed it must not be there at all - a transparent window would still
    // take the taps meant for the desktop
    readonly property bool narrow: FormFactor.focused.profile === "phone"
    visible: Ui.controlCenter || exitDelay.running
    anchors { top: true; bottom: true; left: true; right: true }
    color: "transparent"
    exclusionMode: ExclusionMode.Ignore
    WlrLayershell.namespace: "shani-sidebar"
    WlrLayershell.layer: WlrLayer.Overlay
    // while it is open it owns the keyboard: OnDemand let the arrows reach the
    // window behind the shade, so the d-pad walked out of the grid and B
    // (Escape) closed nothing
    WlrLayershell.keyboardFocus: Ui.controlCenter ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
    BackgroundEffect.blurRegion: Settings.blurWanted && Ui.controlCenter ? sideRegion : null
    Region { id: sideRegion; item: slide; radius: Theme.radiusLarge }

    NavWindow {}     // known to the keys-and-controller reach check (Ui.navAuditAll)
    Timer { id: exitDelay; interval: Theme.animExit }

    readonly property var player: Media.current
    // the compass reads only while this is open
    Binding { target: Compass; property: "wanted"; value: Ui.controlCenter }
    readonly property var bt: Bluetooth.defaultAdapter
    property string confirm: ""        // the power action waiting for a second click

    // click outside closes
    MouseArea {
        objectName: "nav:pointer"          // a click outside closes it; Escape (a pad's B) does with keys
        anchors.fill: parent
        onClicked: Ui.closeAll()
    }

    Glass {
        id: slide
        strong: true
        // never wider than the screen (a phone's is ~412)
        readonly property bool narrow: win.narrow
        width: narrow ? parent.width : Math.min(Theme.px(420), parent.width - 20)
        // clear of the bar: on a board the bar is at the bottom, so the sidebar
        // starts at the top instead of below a bar that is not there
        readonly property bool bottomBar: FormFactor.barEdge(win.screen.name) === "bottom"
        // stepped aside (a smart or hidden bar, Services/Hiding): no bar to clear
        readonly property bool barGone: Hiding.barShown[win.screen ? win.screen.name : ""] === false
        // a phone: a shade down from the top, the whole width - it follows the
        // finger that pulled it from the top edge, as a phone's does; everywhere
        // else one column in from the right, clear of the bar (docs/FORM-FACTORS.md)
        readonly property real insetTop: narrow || barGone ? Theme.px(10) : (bottomBar ? Theme.px(10) : Theme.barHeight + 18)
        y: narrow ? (Ui.controlCenter ? insetTop : -height - Theme.px(10)) : insetTop
        height: Math.max(0, (win.screen ? win.screen.height : 0) - Osk.heightOn(win.screen ? win.screen.name : "") - insetTop
                            - (narrow ? 0 : bottomBar ? (barGone ? Theme.px(10) : Theme.barHeight + 18) : 10))
        x: narrow ? 0 : (Ui.controlCenter ? parent.width - width - 10 : parent.width + 10)
        radius: Theme.radiusLarge
        Behavior on x {
            NumberAnimation {
                duration: Ui.controlCenter ? Theme.animEnter : Theme.animExit
                easing.type: Easing.BezierSpline
                easing.bezierCurve: Ui.controlCenter ? Theme.emphasized : Theme.emphasizedExit
            }
        }
        Behavior on y {
            NumberAnimation {
                duration: Ui.controlCenter ? Theme.animEnter : Theme.animExit
                easing.type: Easing.BezierSpline
                easing.bezierCurve: Ui.controlCenter ? Theme.emphasized : Theme.emphasizedExit
            }
        }
        opacity: Ui.controlCenter ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: Ui.controlCenter ? Theme.animEnter / 2 : Theme.animExit } }
        focus: Ui.controlCenter
        Keys.onEscapePressed: Ui.closeAll()
        Keys.onPressed: (e) => {
            if (e.key === Qt.Key_Home) { flick.contentY = 0; e.accepted = true; }
            else if (e.key === Qt.Key_End) { flick.contentY = Math.max(0, flick.contentHeight - flick.height); e.accepted = true; }
        }
        // opened: the keyboard (or a controller) starts on the first control
        // focusFirst can scroll the first control into view and push the clock
        // header off the top; always open at the top of the panel
        Connections {
            target: Ui
            // A tile's details (Bluetooth devices, Wi-Fi networks, ...) are laid
            // out below the whole tile grid - off-screen on most displays, so
            // expanding one looked like nothing happened. Bring them into view.
            function onExpandedChanged() { if (Ui.expanded !== "") detailsScroll.restart(); }
            function onControlCenterChanged() {
                if (Ui.controlCenter) {
                    exitDelay.stop();
                    if (win.narrow) slide.forceActiveFocus();
                    else Ui.focusFirst(slide);
                    // to the top - or to the details, when a section is open
                    Qt.callLater(() => { if (Ui.controlCenter) flick.contentY = flick.originY; });
                    if (Ui.expanded !== "") detailsScroll.restart();
                } else {
                    if (Theme.animExit > 0) exitDelay.restart();
                    win.confirm = "";      // stale two-click power confirm must not survive a close
                    win.scrollPending = false;
                }
            }
        }

        MouseArea { anchors.fill: parent; objectName: "nav:pointer" }   // swallow clicks so they don't close
        // A shade exits down; a desktop sidebar exits right. Keep vertical
        // dismissal on the shade's top handle so lists retain touch scrolling.
        Rectangle {
            visible: win.narrow
            anchors.horizontalCenter: parent.horizontalCenter
            y: Theme.px(4)
            width: Theme.px(40)
            height: Theme.px(3)
            radius: height / 2
            color: Theme.dim
        }
        Item {
            visible: win.narrow
            width: parent.width
            height: Theme.px(16)
            DragHandler {
                target: null
                xAxis.enabled: false
                acceptedDevices: PointerDevice.TouchScreen
                onActiveChanged: if (!active && G.dismissed("down", translation.x, translation.y, Theme.px(80))) Ui.closeAll()
            }
        }
        DragHandler {
            enabled: !win.narrow
            target: null
            xAxis.enabled: true
            yAxis.enabled: false
            acceptedDevices: PointerDevice.TouchScreen
            onActiveChanged: if (!active && G.dismissed("right", translation.x, translation.y, Theme.px(80))) Ui.closeAll()
        }

        Flickable {
            id: flick
            anchors.fill: parent
            anchors.margins: Theme.px(16)
            contentHeight: col.implicitHeight
            onContentHeightChanged: if (win.scrollPending) win.applyScroll()
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

            ColumnLayout {
                id: col
                width: flick.width
                spacing: Theme.px(14)

                // ---- header ---------------------------------------------------
                SidebarHeader { objectName: "region:header"; Layout.fillWidth: true; sidebar: win; sidebarClock: clock }

                // ---- sliders --------------------------------------------------
                SidebarSliders { objectName: "region:sliders"; Layout.fillWidth: true; sidebar: win }

                // ---- tiles ----------------------------------------------------
                SidebarTiles { objectName: "region:tiles"; Layout.fillWidth: true; sidebar: win }

                // ---- detail lists -------------------------------------------
                SidebarDetails { id: details; objectName: "region:details"; Layout.fillWidth: true; sidebar: win; visible: Ui.expanded !== "" }

                // ---- quick notes ---------------------------------------------------
                SidebarNotes { objectName: "region:notes"; Layout.fillWidth: true }

                // a section with nothing to show takes no room (its own content's
                // condition, lifted here: QML's visible is the effective one, so a
                // section cannot ask its hidden children)
                // ---- screen time -------------------------------------------------
                SidebarScreenTime { objectName: "region:screentime"; Layout.fillWidth: true; visible: Settings.data.screenTime && ScreenTime.todayTotal >= 60 }

                // ---- shelf: the newest screenshots, recordings, downloads -------
                SidebarShelf { objectName: "region:shelf"; Layout.fillWidth: true; visible: Shelf.items.length > 0 }

                // ---- drives ------------------------------------------------------
                SidebarDrives { objectName: "region:drives"; Layout.fillWidth: true; visible: Drives.drives.length > 0 }

                // ---- calendar --------------------------------------------------
                SidebarCalendar { objectName: "region:calendar"; Layout.fillWidth: true; sidebarClock: clock }

                // ---- alarms & stopwatch ---------------------------------------
                SidebarClock { objectName: "region:clock"; Layout.fillWidth: true }

                // ---- now playing ------------------------------------------------
                SidebarNowPlaying { objectName: "region:nowplaying"; Layout.fillWidth: true; sidebar: win; visible: win.player !== null }

                // ---- notifications ------------------------------------------
                SidebarNotifications { id: notifSection; objectName: "region:notifications"; Layout.fillWidth: true }

                Item { implicitHeight: Theme.px(4) }
            }
        }
    }

    SystemClock {
        id: clock
        precision: SystemClock.Minutes
    }
}
