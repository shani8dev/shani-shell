// Help: the Shani OS guide from docs.shani.dev (Services/Help) - its sections
// and pages down the side, the page itself to read, a search over all of it. A
// link to another page of the guide opens here; a web link in the browser. A
// page read before opens with no connection, said as such.
import Quickshell
import QtQuick
import QtQuick.Layouts
import qs.Common
import qs.Services

AppWindow {
    id: win
    appName: "Help"
    doc: Help.current ? Help.current.title : ""
    visible: Ui.help
    onGone: Ui.help = false
    implicitWidth: Theme.px(1080)
    implicitHeight: Theme.px(760)
    shortcutSearch: searchField.input
    sidePane: side
    onVisibleChanged: if (visible) { if (Help.pages.length === 0) Help.loadList(); else if (Help.slug === "") Help.open(Help.first()); }

    property string openSection: ""

    RowLayout {
        anchors.fill: parent
        spacing: 0

        // ---- the guide's pages, or what a search found ----
        SidePane {
            id: side
            compact: win.compact
            paneWidth: Theme.px(300)
            label: Tr.t("Pages")
            ColumnLayout {
                anchors.fill: parent
                anchors.margins: Theme.space(1)
                spacing: Theme.space(1)
                TextField {
                    id: searchField
                    Layout.fillWidth: true
                    placeholder: Tr.t("Search the guide")
                    label: Tr.t("Search the guide")
                    onTextChanged: searchTimer.restart()
                    Timer { id: searchTimer; interval: 250; onTriggered: Help.search(searchField.text) }
                }
                ListView {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    visible: Help.query !== ""
                    model: Help.results
                    delegate: ListRow {
                        required property var modelData
                        width: ListView.view.width
                        icon: "help-contents"
                        title: modelData.title
                        subtitle: modelData.section
                        selected: modelData.slug === Help.slug
                        onClicked: { Help.open(modelData.slug); if (win.compact) side.open = false; }
                    }
                }
                Text {
                    visible: Help.query.length >= 3 && Help.results.length === 0
                    text: Tr.t("Nothing in the guide says “%1”").arg(Help.query)
                    color: Theme.dim; font.family: Theme.font; font.pixelSize: Theme.type("small")
                    Layout.fillWidth: true; wrapMode: Text.Wrap
                }
                Flickable {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    visible: Help.query === ""
                    clip: true
                    contentHeight: tree.implicitHeight
                    ColumnLayout {
                        id: tree
                        width: parent.width
                        spacing: 2
                        Repeater {
                            model: Help.sections
                            ColumnLayout {
                                id: sec
                                required property string modelData
                                readonly property bool open: win.openSection === modelData || (Help.current && Help.current.section === modelData)
                                Layout.fillWidth: true
                                spacing: 0
                                ListRow {
                                    Layout.fillWidth: true
                                    icon: sec.open ? "go-down" : "go-next"
                                    title: sec.modelData
                                    onClicked: win.openSection = sec.open && win.openSection === sec.modelData ? "" : sec.modelData
                                }
                                Repeater {
                                    model: sec.open ? Help.pages.filter(p => p.section === sec.modelData) : []
                                    ListRow {
                                        required property var modelData
                                        Layout.fillWidth: true
                                        Layout.leftMargin: Theme.space(2)
                                        icon: "text-x-generic"
                                        title: modelData.title
                                        selected: modelData.slug === Help.slug
                                        onClicked: { Help.open(modelData.slug); if (win.compact) side.open = false; }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }

        // ---- the page ----
        Flickable {
            id: reader
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            contentHeight: body.implicitHeight + Theme.space(6)
            boundsBehavior: Flickable.StopAtBounds
            Connections { target: Help; function onSlugChanged() { reader.contentY = 0; } }
            EmptyState {
                anchors.centerIn: parent
                width: parent.width * 0.7
                visible: Help.pages.length === 0 && !Help.loading
                icon: "help-contents"
                title: Tr.t("The guide could not be reached")
                subtitle: Help.error !== "" ? Help.error : Tr.t("It is online at docs.shani.dev.")
            }
            ColumnLayout {
                id: body
                visible: Help.pages.length > 0
                x: Theme.space(4)
                y: Theme.space(3)
                width: Math.min(reader.width - Theme.space(8), Theme.px(820))
                spacing: Theme.space(2)
                InfoBanner {
                    Layout.fillWidth: true
                    visible: Help.offline || (Help.error !== "" && Help.pages.length > 0)
                    tone: Help.offline ? "info" : "error"
                    text: Help.offline ? Tr.t("No connection: this is the copy saved when you last read it") : Help.error
                }
                BusyNote { visible: Help.loading; note: Tr.t("Opening…") }
                Text {
                    Layout.fillWidth: true
                    visible: !!Help.current
                    text: Help.current ? Help.current.section : ""
                    color: Theme.dim; font.family: Theme.font; font.pixelSize: Theme.type("small")
                }
                TextEdit {
                    id: page
                    Layout.fillWidth: true
                    readOnly: true
                    selectByMouse: true
                    textFormat: TextEdit.MarkdownText
                    wrapMode: TextEdit.Wrap
                    text: Help.text
                    color: Theme.text
                    selectedTextColor: Theme.accentInk
                    selectionColor: Theme.accent
                    font.family: Theme.font
                    font.pixelSize: Theme.type("body")
                    onLinkActivated: link => Help.follow(link)
                    Accessible.role: Accessible.Document
                    Accessible.name: Help.current ? Help.current.title : Tr.t("Help")
                    HoverHandler { cursorShape: page.hoveredLink !== "" ? Qt.PointingHandCursor : Qt.IBeamCursor }
                }
                Button {
                    visible: !!Help.current
                    text: Tr.t("Open this page online")
                    flat: true
                    onClicked: Qt.openUrlExternally("https://docs.shani.dev/doc/" + Help.slug + "/")
                }
            }
        }
    }
}
