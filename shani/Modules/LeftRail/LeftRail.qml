// The left rail: this screen's workspaces down the left edge (the top bar, the
// right sidebar and the bottom dock own the other three). niri's columns flow
// left to right, so the left edge is the natural "start of the row" place for
// them. On by default; the dock shows them instead when it is off.
//
// Each workspace shows the apps open on it (up to four, then +N), or its
// number when empty; the one in use is marked, and a click on it opens the
// Overview. "+" goes to the empty workspace niri keeps at the end. A wheel over
// the rail steps through them. It keeps its own strip of the screen, so a
// window is never tiled under it. A phone has no room for it, and a TV or a
// handheld is driven from across the room (FormFactor.hasRail).
// Super+Up/Down and the Overview keep working unchanged.
//
// Or, with railContent "apps", a launcher down the left as Unity's: the apps
// button at the top, then your pinned and running apps (Services/Taskbar).
import Quickshell
import Quickshell.Wayland
import QtQuick
import QtQuick.Layouts
import qs.Common
import qs.Services

Scope {
    Variants {
        model: Quickshell.screens
        PanelWindow {
            id: rail
            required property var modelData
            screen: modelData
            anchors { top: true; bottom: true; left: true }
            implicitWidth: Theme.px(56)
            color: "transparent"
            WlrLayershell.namespace: "shani-left-rail"
            WlrLayershell.layer: WlrLayer.Top
            exclusionMode: ExclusionMode.Normal
            // It keeps its strip, so a tiled or maximized window never reaches it
            // and is no reason to go (it once vanished for every maximized window).
            // Smart as the dock is (Services/Hiding): it slides aside only while
            // a floating window is over its card, and the pointer resting at the
            // left edge brings it back.
            // a window maximized to the edges reaches the left edge: the rail gives
            // it that edge (and comes back over the window when the pointer asks)
            exclusiveZone: filled ? 0 : implicitWidth
            WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
            visible: Settings.data.leftRail && !Lock.locked && FormFactor.hasRail(modelData.name)
            // in the screen's coordinates: the rail's strip plus a hair, and its card's
            // span (the surface sits between the bar's and the dock's space, centred
            // near enough for "is that window beside the card")
            readonly property real offsetY: ((modelData ? modelData.height : height) - height) / 2
            readonly property bool covered: Hiding.coveredLeft(modelData.name, implicitWidth + Theme.px(4), offsetY + card.y, offsetY + card.y + card.height)
            property bool revealed: false
            readonly property bool shown: !(covered || filled) || Hiding.urgent || Niri.overviewOpen || (revealed && hover.hovered)
            onShownChanged: Hiding.setRailShown(modelData.name, shown)
            Component.onCompleted: { Hiding.setRailShown(modelData.name, shown); Hiding.setRailWidth(modelData.name, visible ? implicitWidth : 0); }
            onVisibleChanged: Hiding.setRailWidth(modelData.name, visible ? implicitWidth : 0)
            onImplicitWidthChanged: Hiding.setRailWidth(modelData.name, visible ? implicitWidth : 0)
            // the strip it reserves when shown is what filled() measures against, so
            // hiding (its zone going to 0) does not change the answer and bring it back
            readonly property bool filled: Hiding.filled(modelData.name)
            HoverHandler { id: hover; onHoveredChanged: if (!hovered) rail.revealed = false }
            // hidden, only the edge strip takes input: any hover then is the pointer at the edge
            Timer { interval: 150; running: hover.hovered && !rail.shown && !rail.revealed; onTriggered: rail.revealed = true }
            Item {
                id: edge
                x: 0; y: card.y; width: Theme.px(4); height: card.height
            }
            // only the card takes the pointer; the strip around it is wallpaper
            mask: Region { item: rail.shown ? card : edge }

            readonly property var workspaces: Niri.workspacesOn(modelData.name)
            readonly property var spaces: workspaces.filter(w => w.is_active || w.is_focused || Niri.windowsOn(w).length > 0)
            readonly property var entryOf: Taskbar.entryOf
            readonly property bool apps: Settings.data.railContent === "apps"

            Rectangle {
                id: card
                anchors { left: parent.left; leftMargin: rail.shown ? Theme.px(6) : -width - Theme.px(6); verticalCenter: parent.verticalCenter }
                Behavior on anchors.leftMargin { NumberAnimation { duration: Theme.mot(180); easing.type: Easing.OutCubic } }
                width: parent.width - Theme.px(12)
                height: Math.min(column.implicitHeight + Theme.px(12), rail.height - Theme.px(24))
                radius: Theme.radiusLarge
                color: Settings.blurWanted ? Theme.alpha(Theme.bg, 0.82) : Theme.bg
                border.width: 1
                border.color: Theme.stroke
                clip: true
                Accessible.role: Accessible.Pane
                Accessible.name: Tr.t("Workspaces")
                MouseArea {
                    anchors.fill: parent
                    onWheel: w => {
                        const list = rail.spaces;
                        if (!list.length) return;
                        const at = list.findIndex(x => x.is_active || x.is_focused);
                        const next = at < 0 ? 0 : (at + (w.angleDelta.y < 0 ? 1 : -1) + list.length) % list.length;
                        Niri.focusWorkspace(list[next]);
                    }
                }
                ColumnLayout {
                    id: column
                    anchors { top: parent.top; left: parent.left; right: parent.right; margins: Theme.px(6) }
                    spacing: Theme.px(6)
                    // ---- as a launcher (railContent "apps") ----
                    Item {
                        visible: rail.apps
                        Layout.fillWidth: true
                        Layout.preferredHeight: width
                        Rectangle { anchors.fill: parent; radius: Theme.radiusSmall; color: Ui.launcher ? Theme.accentSoft : (dashArea.containsMouse ? Theme.hover : "transparent") }
                        Icon { anchors.centerIn: parent; name: "view-app-grid"; size: parent.width * 0.5; color: Theme.accent }
                        MouseArea { id: dashArea; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: Ui.toggleLauncher() }
                        KeyFocus { name: Tr.t("Apps"); onActivated: Ui.toggleLauncher() }
                        Accessible.role: Accessible.Button
                        Accessible.name: Tr.t("Apps")
                        Accessible.onPressAction: Ui.toggleLauncher()
                    }
                    Repeater {
                        model: rail.apps ? Taskbar.items : []
                        Item {
                            id: appCell
                            required property var modelData
                            readonly property bool open: modelData.windows.length > 0
                            readonly property bool front: modelData.windows.some(w => w.id === Niri.focusedWindowId)
                            readonly property string label: modelData.entry ? modelData.entry.name : modelData.id
                            Layout.fillWidth: true
                            Layout.preferredHeight: width
                            Rectangle { anchors.fill: parent; radius: Theme.radiusSmall; color: appCell.front ? Theme.accentSoft : (appArea.containsMouse ? Theme.hover : "transparent") }
                            Rectangle {
                                visible: appCell.open
                                anchors { left: parent.left; leftMargin: -Theme.px(5); verticalCenter: parent.verticalCenter }
                                width: Theme.px(3); height: appCell.front ? parent.height * 0.5 : Theme.px(6); radius: width / 2
                                color: appCell.front ? Theme.accent : Theme.dim
                            }
                            AppIcon { anchors.centerIn: parent; implicitSize: parent.width * 0.7; icon: appCell.modelData.entry ? appCell.modelData.entry.icon : appCell.modelData.id; name: appCell.label }
                            MouseArea { id: appArea; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: Taskbar.activate(appCell.modelData) }
                            KeyFocus { name: appCell.label; onActivated: Taskbar.activate(appCell.modelData) }
                            Accessible.role: Accessible.Button
                            Accessible.name: appCell.label + (appCell.open ? ", " + Tr.t("open") : "")
                            Accessible.onPressAction: Taskbar.activate(appCell.modelData)
                        }
                    }
                    // ---- as the workspaces ----
                    Repeater {
                        model: rail.apps ? [] : rail.spaces.concat([null])
                        Item {
                            id: cell
                            required property var modelData
                            required property int index
                            readonly property var ws: modelData
                            readonly property bool plus: ws === null
                            readonly property bool active: !plus && (ws.is_active || ws.is_focused)
                            readonly property var wins: plus ? [] : Niri.windowsOn(ws)
                            Layout.fillWidth: true
                            Layout.preferredHeight: width
                            function activate() {
                                if (cell.plus) Niri.newWorkspaceOn(rail.modelData.name);
                                else if (cell.active) Niri.action("toggle-overview");
                                else Niri.focusWorkspace(ws);
                            }
                            Rectangle {
                                anchors.fill: parent
                                radius: Theme.radiusSmall
                                color: cell.active ? Theme.accentSoft : (area.containsMouse ? Theme.hover : "transparent")
                            }
                            // the one in use: a mark on the edge, as the dock marks running apps
                            Rectangle {
                                visible: cell.active
                                anchors { left: parent.left; leftMargin: -Theme.px(5); verticalCenter: parent.verticalCenter }
                                width: Theme.px(3)
                                height: parent.height * 0.5
                                radius: width / 2
                                color: Theme.accent
                            }
                            Icon {
                                visible: cell.plus
                                anchors.centerIn: parent
                                name: "list-add"
                                size: parent.width * 0.42
                                color: Theme.dim
                            }
                            // nothing open there: its number
                            Text {
                                visible: !cell.plus && cell.wins.length === 0
                                anchors.centerIn: parent
                                text: cell.ws && cell.ws.name !== "" && cell.ws.name !== null && isNaN(Number(cell.ws.name))
                                    ? String(cell.ws.name).substring(0, 1).toUpperCase() : String(cell.index + 1)
                                color: cell.active ? Theme.accent : Theme.text
                                font.family: Theme.font
                                font.pixelSize: Theme.type("body")
                                font.weight: cell.active ? Font.DemiBold : Font.Normal
                            }
                            // what the workspace looks like (Services/WorkspaceShots): its last
                            // picture, with its first app's icon on it; the icons alone until
                            // a picture exists
                            readonly property string shot: cell.plus || cell.wins.length === 0 ? "" : WorkspaceShots.shotOf(cell.ws)
                            Rectangle {
                                id: thumb
                                visible: cell.shot !== ""
                                anchors.centerIn: parent
                                width: parent.width
                                height: Math.round(width * 9 / 16)
                                radius: Theme.px(3)
                                color: Theme.bg
                                border.width: cell.active ? 2 : 1
                                border.color: cell.active ? Theme.accent : Theme.stroke
                                clip: true
                                Image {
                                    anchors { fill: parent; margins: parent.border.width }
                                    source: cell.shot
                                    fillMode: Image.PreserveAspectCrop
                                    cache: false
                                    asynchronous: true
                                    smooth: true
                                    sourceSize: Qt.size(96, 54)
                                }
                            }
                            AppIcon {
                                visible: cell.shot !== ""
                                readonly property var first: cell.wins.length ? cell.wins[0] : null
                                readonly property var entry: first ? rail.entryOf(first.app_id || "") : null
                                anchors { right: parent.right; bottom: parent.bottom; rightMargin: -Theme.px(3); bottomMargin: -Theme.px(1) }
                                implicitSize: Math.round(cell.width * 0.42)
                                icon: entry ? entry.icon : (first ? first.app_id || "" : "")
                                name: entry ? entry.name : (first ? first.app_id || "" : "")
                            }
                            // a bigger look on hover, beside the rail, with the windows named
                            Timer { id: peekWait; interval: 450; running: area.containsMouse && !cell.plus && cell.wins.length > 0 }
                            LazyLoader {
                                active: area.containsMouse && !peekWait.running && !cell.plus && cell.wins.length > 0
                                PopupWindow {
                                    visible: true
                                    anchor.item: cell
                                    anchor.rect.x: cell.width + Theme.px(14)
                                    anchor.rect.y: cell.height / 2
                                    anchor.edges: Edges.Left
                                    anchor.gravity: Edges.Right
                                    implicitWidth: peek.implicitWidth + Theme.px(16)
                                    implicitHeight: peek.implicitHeight + Theme.px(16)
                                    color: "transparent"
                                    Glass {
                                        anchors.fill: parent
                                        strong: true
                                        ColumnLayout {
                                            id: peek
                                            anchors { fill: parent; margins: Theme.px(8) }
                                            spacing: Theme.px(6)
                                            Image {
                                                visible: cell.shot !== ""
                                                Layout.preferredWidth: Theme.px(256)
                                                Layout.preferredHeight: Theme.px(144)
                                                source: cell.shot
                                                fillMode: Image.PreserveAspectFit
                                                cache: false
                                                sourceSize: Qt.size(384, 216)
                                            }
                                            Repeater {
                                                model: cell.wins.slice(0, 6)
                                                RowLayout {
                                                    required property var modelData
                                                    readonly property var entry: rail.entryOf(modelData.app_id || "")
                                                    Layout.maximumWidth: Theme.px(256)
                                                    spacing: Theme.px(6)
                                                    AppIcon {
                                                        implicitSize: Theme.px(18)
                                                        icon: parent.entry ? parent.entry.icon : (parent.modelData.app_id || "")
                                                        name: parent.entry ? parent.entry.name : (parent.modelData.app_id || "")
                                                    }
                                                    Text {
                                                        Layout.fillWidth: true
                                                        text: parent.modelData.title || (parent.entry ? parent.entry.name : parent.modelData.app_id) || ""
                                                        elide: Text.ElideRight
                                                        color: Theme.text
                                                        font.family: Theme.font
                                                        font.pixelSize: Theme.type("small")
                                                    }
                                                }
                                            }
                                            Text {
                                                visible: cell.wins.length > 6
                                                text: Tr.t("and %1 more", cell.wins.length - 6)
                                                color: Theme.dim
                                                font.family: Theme.font
                                                font.pixelSize: Theme.type("small")
                                            }
                                        }
                                    }
                                }
                            }
                            Grid {
                                visible: !cell.plus && cell.wins.length > 0 && cell.shot === ""
                                anchors.centerIn: parent
                                columns: cell.wins.length === 1 ? 1 : 2
                                spacing: Theme.px(2)
                                Repeater {
                                    model: cell.wins.slice(0, 4)
                                    AppIcon {
                                        required property var modelData
                                        readonly property var entry: rail.entryOf(modelData.app_id || "")
                                        implicitSize: cell.wins.length === 1 ? cell.width * 0.6 : cell.width * 0.36
                                        icon: entry ? entry.icon : (modelData.app_id || "")
                                        name: entry ? entry.name : (modelData.app_id || "")
                                    }
                                }
                            }
                            // a floating workspace (Super+Shift+Space): marked as the bar marked it
                            Text {
                                visible: !cell.plus && WorkspaceLayout.isFloating(cell.ws)
                                anchors { right: parent.right; top: parent.top; margins: Theme.px(1) }
                                text: "◇"
                                color: cell.active ? Theme.accent : Theme.dim
                                font.family: Theme.font
                                font.pixelSize: Math.max(7, cell.width * 0.22)
                            }
                            // more than the four shown: never hide windows silently
                            Text {
                                visible: cell.wins.length > 4
                                anchors { right: parent.right; bottom: parent.bottom; margins: Theme.px(1) }
                                text: "+" + (cell.wins.length - 4)
                                color: Theme.text
                                font.family: Theme.font
                                font.pixelSize: Math.max(7, cell.width * 0.2)
                                font.weight: Font.DemiBold
                            }
                            Accessible.role: Accessible.Button
                            Accessible.name: cell.plus ? Tr.t("New workspace")
                                : Tr.t("Workspace %1", cell.ws.name || String(cell.index + 1)) + ", "
                                  + (cell.wins.length === 1 ? Tr.t("1 window") : Tr.t("%1 windows", cell.wins.length))
                            Accessible.selected: cell.active
                            Accessible.onPressAction: cell.activate()   // a screen reader's press, as a click
                            MouseArea {
                                id: area
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: cell.activate()
                            }
                            KeyFocus { onActivated: cell.activate() }
                        }
                    }
                }
            }
        }
    }
}
