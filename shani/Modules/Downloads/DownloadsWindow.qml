// Downloads: paste or drop a link and it comes into Downloads - a file, or the
// video (or only its sound) from a page such as YouTube. Every download the
// shell makes is listed here, newest first: progress, pause, carry on, try
// again, cancel; a finished one opens or shows its folder. Services/Downloads
// does the work.
import Quickshell
import QtQuick
import QtQuick.Layouts
import qs.Common
import qs.Services
import "../../Common/Format.js" as Format

AppWindow {
    id: win
    appName: "Downloads"
    visible: Ui.downloads
    onGone: Ui.downloads = false
    implicitWidth: Theme.px(640)
    implicitHeight: Theme.px(560)
    shortcutSearch: link.input

    property bool soundOnly: false
    function go() {
        const id = Downloads.add(link.text, { audio: win.soundOnly });
        if (id !== "") link.text = "";
    }
    function speed(b) { return b > 0 ? Format.humanSize(b) + "/s" : ""; }
    function left(s) {
        if (s < 0) return "";
        if (s < 60) return Tr.t("%1 s left").arg(s);
        if (s < 3600) return Tr.t("%1 min left").arg(Math.round(s / 60));
        return Tr.t("%1 h %2 min left").arg(Math.floor(s / 3600)).arg(Math.round(s % 3600 / 60));
    }
    function line(d) {
        const size = d.total > 0 ? Format.humanSize(d.done) + " / " + Format.humanSize(d.total)
                                 : (d.done > 0 ? Format.humanSize(d.done) : "");
        if (d.state === "running") return [size, win.speed(d.speed), win.left(d.eta)].filter(x => x).join(" · ") || Tr.t("Starting…");
        if (d.state === "queued") return Tr.t("Waiting its turn");
        if (d.state === "paused") return [Tr.t("Paused"), size].filter(x => x).join(" · ");
        if (d.state === "failed") return d.error;
        return [Format.humanSize(d.total || d.done), d.path.replace(/\/[^\/]*$/, "")].filter(x => x).join(" · ");
    }

    DropArea {
        anchors.fill: parent
        keys: ["text/uri-list", "text/plain"]
        onDropped: d => {
            const t = d.hasUrls && d.urls.length ? String(d.urls[0]) : d.text;
            if (Downloads.isLink(t)) { Downloads.add(t, { audio: win.soundOnly }); d.acceptProposedAction(); }
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Theme.space(3)
        spacing: Theme.space(2)

        RowLayout {
            Layout.fillWidth: true
            spacing: Theme.space(1)
            TextField {
                id: link
                Layout.fillWidth: true
                placeholder: Tr.t("Paste a link to a file or a video page")
                label: Tr.t("Link to download")
                onAccepted: win.go()
            }
            Button {
                text: Tr.t("Paste")
                onClicked: { link.text = String(Quickshell.clipboardText || "").trim(); link.input.forceActiveFocus(); }
            }
            Button {
                text: Tr.t("Download")
                kind: "primary"
                enabled: link.text.trim() !== ""
                onClicked: win.go()
            }
        }
        RowLayout {
            Layout.fillWidth: true
            spacing: Theme.space(1)
            Choice { text: Tr.t("Video or file"); selected: !win.soundOnly; onClicked: win.soundOnly = false }
            Choice { text: Tr.t("Sound only"); selected: win.soundOnly; onClicked: win.soundOnly = true }
            Item { Layout.fillWidth: true }
            Text {
                text: Tr.t("Into %1").arg(Downloads.folder.split("/").pop())
                color: Theme.dim; font.family: Theme.font; font.pixelSize: Theme.type("small")
            }
        }
        InfoBanner {
            Layout.fillWidth: true
            visible: Downloads.lastError !== ""
            tone: "error"
            text: Downloads.lastError
        }

        EmptyState {
            Layout.fillWidth: true
            Layout.fillHeight: true
            visible: Downloads.items.length === 0
            icon: "folder-download"
            title: Tr.t("Nothing downloaded yet")
            subtitle: Tr.t("Paste a link above, or drop one here. A video page gives you the video; choose Sound only for its sound.")
        }

        ListView {
            id: list
            Layout.fillWidth: true
            Layout.fillHeight: true
            visible: Downloads.items.length > 0
            clip: true
            spacing: Theme.space(1)
            model: Downloads.items
            delegate: ColumnLayout {
                id: row
                required property var modelData
                width: ListView.view.width
                spacing: 2
                ListRow {
                    Layout.fillWidth: true
                    icon: row.modelData.state === "failed" ? "dialog-error"
                        : row.modelData.state === "done" ? (row.modelData.audio ? "audio-x-generic" : "emblem-ok-symbolic")
                        : "folder-download"
                    title: row.modelData.name || row.modelData.url
                    subtitle: win.line(row.modelData)
                    interactive: row.modelData.state === "done"
                    onClicked: Downloads.open(row.modelData.id)
                    IconButton {
                        visible: row.modelData.state === "running" || row.modelData.state === "queued"
                        icon: "media-playback-pause"; tip: Tr.t("Pause"); accessibleName: Tr.t("Pause %1").arg(row.modelData.name || row.modelData.url)
                        onClicked: Downloads.pause(row.modelData.id)
                    }
                    IconButton {
                        visible: row.modelData.state === "paused"
                        icon: "media-playback-start"; tip: Tr.t("Carry on"); accessibleName: Tr.t("Carry on with %1").arg(row.modelData.name || row.modelData.url)
                        onClicked: Downloads.resume(row.modelData.id)
                    }
                    IconButton {
                        visible: row.modelData.state === "failed"
                        icon: "view-refresh"; tip: Tr.t("Try again"); accessibleName: Tr.t("Try %1 again").arg(row.modelData.name || row.modelData.url)
                        onClicked: Downloads.retry(row.modelData.id)
                    }
                    IconButton {
                        visible: row.modelData.state === "done"
                        icon: "folder-open"; tip: Tr.t("Show in folder"); accessibleName: Tr.t("Show %1 in its folder").arg(row.modelData.name)
                        onClicked: Downloads.showInFolder(row.modelData.id)
                    }
                    IconButton {
                        icon: row.modelData.state === "done" ? "edit-clear" : "process-stop"
                        tip: row.modelData.state === "done" ? Tr.t("Remove from the list (the file stays)") : Tr.t("Cancel")
                        accessibleName: (row.modelData.state === "done" ? Tr.t("Remove %1 from the list") : Tr.t("Cancel %1")).arg(row.modelData.name || row.modelData.url)
                        onClicked: Downloads.remove(row.modelData.id)
                    }
                }
                Rectangle {
                    visible: row.modelData.state === "running" || row.modelData.state === "paused"
                    Layout.fillWidth: true
                    Layout.leftMargin: Theme.space(2)
                    Layout.rightMargin: Theme.space(2)
                    Layout.preferredHeight: Theme.px(4)
                    radius: Theme.px(2)
                    color: Theme.alpha(Theme.text, 0.15)
                    Accessible.role: Accessible.ProgressBar
                    Accessible.name: Tr.t("Download progress")
                    Rectangle {
                        width: parent.width * (row.modelData.total > 0 ? Math.min(1, row.modelData.done / row.modelData.total) : 0)
                        height: parent.height; radius: parent.radius; color: Theme.accent
                    }
                }
            }
        }
        RowLayout {
            Layout.fillWidth: true
            visible: Downloads.items.some(i => i.state === "done")
            Item { Layout.fillWidth: true }
            Button { text: Tr.t("Open the Downloads folder"); flat: true; onClicked: Files.show(Downloads.folder) }
            Button { text: Tr.t("Clear finished"); flat: true; onClicked: Downloads.clearFinished() }
        }
    }
}
