// Services: the person's own units, timers and scheduled jobs — start, stop,
// enable, disable; add and remove cron entries. `systemctl --user` and crontab
// only, so no root and no assistant tool is needed. bridge/services.py owns the
// commands; this window is the view.
import QtQuick
import QtQuick.Layouts
import "../../Common/CronText.js" as CronText
import qs.Common
import qs.Services

AppWindow {
    id: win
    // a cron schedule in words (Common/CronText), or "" when it is not a common one
    function cronWords(expr) {
        const d = CronText.describe(expr);
        if (d.key === "") return "";
        return d.args.length === 2 ? Tr.t(d.key, d.args[0], d.args[1]) : d.args.length === 1 ? Tr.t(d.key, d.args[0]) : Tr.t(d.key);
    }
    appName: "Services"
    visible: Ui.servicesApp
    onGone: Ui.servicesApp = false
    implicitWidth: Theme.px(860)
    implicitHeight: Theme.px(640)

    // The service only writes these two strings on success; everything else
    // it puts in note is a failure. One flag keeps the banner honest.
    readonly property bool noteOk: SysServices.note === Tr.t("Saved") || SysServices.note === Tr.t("Job removed")

    tools: [
        IconButton { icon: "view-refresh"; tip: Tr.t("Refresh"); size: Theme.px(26); on: SysServices.busy; onClicked: SysServices.refresh() }
    ]

    onVisibleChanged: if (visible) SysServices.refresh()

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Theme.px(12)
        spacing: Theme.px(10)

        RowLayout {
            Layout.fillWidth: true
            Repeater {
                model: ["services", "timers", "cron"]
                Choice {
                    required property string modelData
                    text: modelData === "services" ? Tr.t("Services") : modelData === "timers" ? Tr.t("Timers") : Tr.t("Scheduled jobs")
                    selected: SysServices.tab === modelData
                    onClicked: SysServices.setTab(modelData)
                }
            }
            Item { Layout.fillWidth: true }
        }

        InfoBanner {
            Layout.fillWidth: true
            visible: SysServices.note !== ""
            tone: win.noteOk ? "ok" : "error"
            iconName: win.noteOk ? "dialog-ok" : "dialog-error"
            text: SysServices.note
        }

        // ---- services -------------------------------------------------------
        ListView {
            id: serviceList
            Layout.fillWidth: true
            Layout.fillHeight: true
            visible: SysServices.tab === "services"
            clip: true
            spacing: Theme.px(2)
            model: SysServices.services
            delegate: ListRow {
                required property var modelData
                width: ListView.view.width
                interactive: false
                icon: modelData.active === "active" ? "dialog-ok" : "dialog-information"
                title: modelData.unit
                subtitle: [modelData.active, modelData.enabled, modelData.description].filter(x => x).join("  ·  ")
                extra: RowLayout {
                    spacing: Theme.px(4)
                    Button {
                        text: modelData.active === "active" ? Tr.t("Stop") : Tr.t("Start")
                        flat: true
                        enabled: !SysServices.busy
                        Accessible.name: (modelData.active === "active" ? Tr.t("Stop") : Tr.t("Start")) + " " + modelData.unit
                        onClicked: SysServices.unit(modelData.unit, modelData.active === "active" ? "stop" : "start")
                    }
                    Button {
                        text: modelData.enabled === "enabled" ? Tr.t("Disable") : Tr.t("Enable")
                        flat: true
                        enabled: !SysServices.busy
                        Accessible.name: (modelData.enabled === "enabled" ? Tr.t("Disable") : Tr.t("Enable")) + " " + modelData.unit
                        onClicked: SysServices.unit(modelData.unit, modelData.enabled === "enabled" ? "disable" : "enable")
                    }
                }
            }
            EmptyState {
                anchors.centerIn: parent
                visible: serviceList.count === 0 && !SysServices.busy
                icon: "dialog-information"
                title: Tr.t("No services")
                subtitle: Tr.t("No user services were found on this system")
            }
        }

        // ---- timers ---------------------------------------------------------
        ListView {
            id: timerList
            Layout.fillWidth: true
            Layout.fillHeight: true
            visible: SysServices.tab === "timers"
            clip: true
            spacing: Theme.px(2)
            model: SysServices.timers
            delegate: ListRow {
                required property var modelData
                width: ListView.view.width
                interactive: false
                icon: "preferences-system-time"
                title: modelData.unit
                subtitle: [modelData.next, modelData.left, modelData.description].filter(x => x).join("  ·  ")
                extra: RowLayout {
                    spacing: Theme.px(4)
                    Button {
                        text: Tr.t("Stop")
                        flat: true
                        enabled: !SysServices.busy
                        Accessible.name: Tr.t("Stop") + " " + modelData.unit
                        onClicked: SysServices.unit(modelData.unit, "stop")
                    }
                    Button {
                        text: Tr.t("Disable")
                        flat: true
                        enabled: !SysServices.busy
                        Accessible.name: Tr.t("Disable") + " " + modelData.unit
                        onClicked: SysServices.unit(modelData.unit, "disable")
                    }
                }
            }
            EmptyState {
                anchors.centerIn: parent
                visible: timerList.count === 0 && !SysServices.busy
                icon: "preferences-system-time"
                title: Tr.t("No timers")
                subtitle: Tr.t("No user timers are scheduled")
            }
        }

        // ---- cron: the C and D of CRUD -------------------------------------
        ListView {
            id: cronList
            Layout.fillWidth: true
            Layout.fillHeight: true
            visible: SysServices.tab === "cron"
            clip: true
            spacing: Theme.px(2)
            model: SysServices.cron
            delegate: ListRow {
                required property var modelData
                width: ListView.view.width
                interactive: false
                icon: "preferences-system-time"
                // the schedule in words when it is a common one ("Weekdays at 09:00 · backup.sh")
                readonly property var parts: String(modelData.line).trim().split(/\s+/)
                readonly property bool special: parts.length > 0 && parts[0].startsWith("@")
                readonly property var said: win.cronWords(special ? parts[0] : parts.slice(0, 5).join(" "))
                title: said !== "" ? said : modelData.line
                subtitle: said !== "" ? (special ? parts.slice(1) : parts.slice(5)).join(" ") : Tr.t("Entry %1", modelData.index + 1)
                extra: ConfirmButton {
                    id: cronRemoveConfirm
                    // cron entries are keyed by their position; the action keeps
                    // using that index, and the key travels with the signal
                    value: String(modelData.index)
                    implicitWidth: Math.max(Theme.touchTarget, armedText.length * 8 + 28)
                    implicitHeight: Math.max(Theme.px(36), Theme.touchTarget)
                    text: Tr.t("Remove")
                    armedText: Tr.t("Tap again to remove")
                    kind: "danger"
                    interval: 4000
                    enabled: !SysServices.busy
                    Accessible.name: text + " " + modelData.line
                    onConfirmed: SysServices.cronRemove(modelData.index)
                }
            }
            EmptyState {
                anchors.centerIn: parent
                visible: cronList.count === 0 && !SysServices.busy
                icon: "preferences-system-time"
                title: Tr.t("No scheduled jobs")
                subtitle: Tr.t("Add a cron job below to run a command on a schedule")
            }
        }

        // when: the common schedules by click (typing a cron line stays possible);
        // what the chosen schedule means is said under them
        Flow {
            Layout.fillWidth: true
            visible: SysServices.tab === "cron"
            spacing: Theme.px(6)
            Repeater {
                model: CronText.CHOICES
                Choice {
                    required property var modelData
                    text: Tr.t(modelData[0])
                    selected: sched.text.trim() === modelData[1]
                    onClicked: sched.text = modelData[1]
                }
            }
        }
        Text {
            Layout.fillWidth: true
            visible: SysServices.tab === "cron" && sched.text.trim() !== ""
            text: win.cronWords(sched.text) !== "" ? win.cronWords(sched.text) : Tr.t("A custom schedule (minute, hour, day, month, weekday)")
            color: Theme.dim
            font.family: Theme.font
            font.pixelSize: Theme.type("small")
        }
        RowLayout {
            Layout.fillWidth: true
            visible: SysServices.tab === "cron"
            spacing: Theme.px(6)
            TextField { id: sched; Layout.fillWidth: true; text: "0 9 * * *"; placeholder: Tr.t("Or a cron schedule of your own"); label: Tr.t("When") }
            TextField { id: cmd; Layout.fillWidth: true; placeholder: Tr.t("The command to run"); label: Tr.t("What") }
            Button {
                text: Tr.t("Add")
                kind: "primary"
                enabled: sched.text.trim() !== "" && cmd.text.trim() !== "" && !SysServices.busy
                onClicked: {
                    SysServices.cronAdd(sched.text.trim(), cmd.text.trim());
                    cmd.text = "";
                }
            }
        }
    }
}
