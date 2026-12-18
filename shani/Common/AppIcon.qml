// An app's icon, or - for an app the icon theme does not know (a terminal app
// with its own app id, an Electron app whose id does not match its desktop
// file) - a tile with its initial, instead of the theme's generic executable.
import Quickshell
import Quickshell.Widgets
import QtQuick
import qs.Common

Item {
    id: root
    // Icon resolution lives in AppIconPath singleton (one place for all sites).
    property string icon                 // an icon name or a path
    property string name                 // for the initial
    property real implicitSize: 32
    implicitWidth: implicitSize
    implicitHeight: implicitSize
    // check (true): "" for an icon the theme does not know, so the initial tile
    // below renders. With false the path was image://icon/<id> for any id, and an
    // app without an icon showed the theme's magenta-and-black placeholder (the
    // rail and dock, measured with a window whose app id has no icon).
    readonly property string path: AppIconPath.pathFor(icon, true)

    IconImage {
        anchors.fill: parent
        visible: root.path !== ""
        source: root.path
        implicitSize: root.implicitSize
    }
    Rectangle {
        visible: root.path === ""
        anchors.fill: parent
        anchors.margins: parent.width * 0.06
        radius: width * 0.24
        color: Theme.accentSoft
        border.width: 1
        border.color: Theme.accentLine
        Text {
            anchors.centerIn: parent
            text: (root.name || root.icon || "?").replace(/^.*[./]/, "").charAt(0).toUpperCase()
            color: Theme.accent
            font.family: Theme.font
            font.pixelSize: parent.height * 0.5
            font.weight: Font.DemiBold
        }
    }
}
