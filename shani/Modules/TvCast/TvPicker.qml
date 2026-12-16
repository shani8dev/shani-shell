// "Play on a TV": the TVs on this network, one click each (Services/TvCast).
import Quickshell
import Quickshell.Wayland
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import qs.Common
import qs.Services

PanelWindow {
    NavWindow {}     // known to the keys-and-controller reach check (Ui.navAuditAll)
    id: win
    visible: TvCast.file !== "" && !Lock.locked
    screen: Quickshell.screens.find(s => s.name === Niri.focusedOutput) || Quickshell.screens[0]
    anchors { top: true; bottom: true; left: true; right: true }
    color: Theme.scrim
    exclusionMode: ExclusionMode.Ignore
    WlrLayershell.namespace: "shani-tv-picker"
    BackgroundEffect.blurRegion: Settings.blurWanted && visible ? blurArea : null
    Region { id: blurArea; item: card; radius: card.radius }
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.keyboardFocus: visible && !Osk.remote ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None

    // nothing preselected: a stray Enter must not start a film on someone's TV
    property int sel: -1
    onVisibleChanged: sel = -1
    MouseArea { objectName: "nav:pointer"; anchors.fill: parent; onClicked: TvCast.close() }
    Item {
        anchors.fill: parent
        focus: win.visible
        Accessible.name: Tr.t("Play %1 on a TV").arg(TvCast.fileName)
        Keys.onEscapePressed: TvCast.close()
        Keys.onDownPressed: win.sel = Math.min(win.sel + 1, TvCast.renderers.length - 1)
        Keys.onUpPressed: win.sel = Math.max(win.sel - 1, 0)
        Keys.onReturnPressed: if (win.sel >= 0) TvCast.playOn(TvCast.renderers[win.sel].id)
        Keys.onEnterPressed: if (win.sel >= 0) TvCast.playOn(TvCast.renderers[win.sel].id)
        Keys.onPressed: e => {
            if (e.key === Qt.Key_F5) { TvCast.scan(); e.accepted = true; }
        }
    }
    Glass {
        id: card
        anchors.centerIn: parent
        width: Math.min(Theme.px(380), parent.width - Theme.px(32))
        implicitHeight: Math.min(col.implicitHeight + Theme.px(32), parent.height - Theme.px(80))
        strong: true
        radius: Theme.radiusLarge
        MouseArea { anchors.fill: parent }       // clicks inside do not close it
        IconButton {
            anchors { top: parent.top; right: parent.right; margins: Theme.px(10) }
            icon: "window-close"
            size: Theme.px(22)
            tip: Tr.t("Cancel")
            Accessible.name: Tr.t("Cancel")
            onClicked: TvCast.close()
        }
        ColumnLayout {
            id: col
            x: Theme.px(16)
            y: Theme.px(16)
            width: parent.width - Theme.px(32)
            spacing: Theme.px(4)
            Text {
                Layout.fillWidth: true
                Layout.rightMargin: Theme.px(28)
                text: Tr.t("Play on a TV")
                Accessible.name: text
                color: Theme.text
                font.family: Theme.font
                font.pixelSize: Theme.type("heading")
                font.weight: Font.DemiBold
            }
            Text {
                Layout.fillWidth: true
                text: TvCast.fileName
                elide: Text.ElideMiddle
                color: Theme.dim
                font.family: Theme.font
                font.pixelSize: Theme.type("small")
            }
            Item { implicitHeight: Theme.px(4) }
            // many TVs must not push the card past the screen: the list scrolls
            Flickable {
                Layout.fillWidth: true
                implicitHeight: Math.min(devicesCol.implicitHeight, Theme.px(320))
                contentHeight: devicesCol.implicitHeight
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
                ColumnLayout {
                    id: devicesCol
                    width: parent.width
                    spacing: Theme.px(4)
                    Repeater {
                        model: TvCast.renderers
                        ListRow {
                            required property var modelData
                            required property int index
                            Layout.fillWidth: true
                            icon: "video-display"
                            title: modelData.name
                            subtitle: modelData.model || Tr.t("TV on this network")
                            Accessible.name: Tr.t("Play on %1").arg(modelData.name)
                            selected: index === win.sel
                            onClicked: TvCast.playOn(modelData.id)
                        }
                    }
                }
            }
            RowLayout {
                visible: TvCast.scanning
                Layout.fillWidth: true
                spacing: Theme.px(8)
                Spinner { size: Theme.px(16) }
                Text {
                    text: Tr.t("Looking for TVs on this network…")
                    color: Theme.dim; font.family: Theme.font; font.pixelSize: Theme.type("body")
                }
            }
            EmptyState {
                Layout.fillWidth: true
                visible: !TvCast.scanning && TvCast.searched && TvCast.renderers.length === 0
                icon: "video-display"
                title: Tr.t("No TVs found")
                subtitle: Tr.t("Turn the TV on and join it to this Wi-Fi. TVs that take videos from phones show up here.")
            }
            InfoBanner {
                Layout.fillWidth: true
                visible: TvCast.error !== ""
                tone: "error"
                text: TvCast.error
            }
            RowLayout {
                Layout.fillWidth: true
                Layout.topMargin: Theme.px(6)
                Item { Layout.fillWidth: true }
                Button { text: Tr.t("Search again"); enabled: !TvCast.scanning; onClicked: TvCast.scan() }
            }
        }
    }
}
