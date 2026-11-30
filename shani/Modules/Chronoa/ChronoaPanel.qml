// The Chronoa surface: one conversation, tool activity inline, approvals in place.
// Talks to the shell through `model` + signals; the shell owns the bridge socket.
import Quickshell
import Quickshell.Wayland
import QtQuick
import QtQuick.Layouts
import QtQuick.Effects
import qs.Common
import qs.Services

PanelWindow {
    NavWindow {}     // known to the keys-and-controller reach check (Ui.navAuditAll)
    id: panel

    property var model
    // the last assistant turn ended in a question: offer the obvious follow-up
    // as a chip instead of making the person type "yes"
    readonly property bool lastAsks: {
        if (!model || !model.count) return false;
        for (let i = model.count - 1; i >= 0; --i) {
            const it = model.get(i);
            if (it.kind === "assistant") return /\?\s*$/.test(String(it.text || "").trim());
        }
        return false;
    }
    property bool open: false
    property bool busy: false
    property string state: "idle"
    property string detail: ""
    property string modelLabel: {
        if (AIProviders.lastProvider && AIProviders.lastProvider !== "local") {
            const p = AIProviders.providers.find(p => p.id === AIProviders.lastProvider);
            return (p ? p.name : AIProviders.lastProvider) + " · " + (AIProviders.lastModel || "");
        }
        // local model: try to get the actual model name from Models.installed
        const local = Models.installed.find(m => m.name === Settings.data.chronoaPreferredModel);
        if (local) return "local · " + local.name;
        return "local · llama.cpp · 8B";
    }
    property color accent: Theme.accent
    property color amber: Theme.amber
    property color textColor: Theme.text
    property color dimColor: Theme.dim
    property int streamIndex: -1
    readonly property bool shortWindow: height < Theme.px(520)
    readonly property bool compact: shortWindow || card.width < Theme.px(560)

    readonly property bool blurEnabled: Settings.blurWanted && Quickshell.env("SHANI_BLUR") !== "0"

    property bool canStop: false
    property bool stopping: false
    signal stop()
    signal ask(string text)
    signal action(string name)
    signal approve(string turnId, string decision)
    signal dismiss()

    function stateColor() {
        if (state === "listening" || state === "idle")
            return accent;
        if (state === "speaking")
            return Theme.blue;
        if (state === "waiting")
            return Theme.red;
        if (state === "thinking")
            return Theme.amber;
        return amber;
    }

    function stateIcon() {
        if (state === "listening")
            return "audio-input-microphone";
        if (state === "speaking")
            return "audio-speakers";
        if (state === "thinking")
            return "system-search";
        if (state === "waiting")
            return "dialog-warning";
        if (state === "offline")
            return "network-offline";
        return "face-smile-big";
    }

    function stateLabel() {
        if (state === "listening")
            return "listening";
        if (state === "thinking")
            return "thinking";
        if (state === "speaking")
            return "speaking";
        if (state === "waiting")
            return "waiting for you";
        if (state === "offline")
            return "offline";
        return "ready";
    }

    function scroll() {
        // The transcript is a Column inside a Flickable, so its height is the
        // content height; the end is one subtraction. (A ListView needed a
        // second layout pass here, and its recycled last delegate stayed
        // unpainted.)
        Qt.callLater(function () {
            list.contentY = Math.max(0, list.contentHeight - list.height);
        });
    }

    function blank(kind) {
        return {
            kind: kind, text: "", title: "", detail: "",
            turnId: "", decided: false, decision: "", optionsJson: "[]"
        };
    }

    function push(kind, text) {
        const row = blank(kind);
        row.text = text;
        model.append(row);
        scroll();
    }

    function addUser(text) {
        streamIndex = -1;
        push("user", text);
    }

    function addTool(text) {
        streamIndex = -1;
        push("tool", text);
    }

    function finishTool(ok) {
        for (let i = model.count - 1; i >= 0; i--) {
            if (model.get(i).kind === "tool") {
                model.setProperty(i, "text",
                                  model.get(i).text + (ok ? "  ✓" : "  ✗"));
                return;
            }
        }
    }

    function addSystem(text) {
        streamIndex = -1;
        push("system", text);
    }

    function addApproval(id, text, detail, options) {
        streamIndex = -1;
        const row = blank("approval");
        row.turnId = id;
        row.title = text;
        row.detail = detail;
        // One button per option the agent offered, so "Allow for this session"
        // reaches permissions.parse_reply as that string rather than as "once".
        // The fallback is for an old producer that sent no options at all.
        // Stored as JSON because a ListModel role holding a bare list is drawn
        // as the model item itself - measured: every button read
        // "QQmlDMAbstractItemModelData".
        row.optionsJson = JSON.stringify((options && options.length)
                ? options.map(o => String(o))
                : ["Allow this once", "Deny"]);
        model.append(row);
        scroll();
    }

    function closeApproval(turnId) {
        for (let i = model.count - 1; i >= 0; i--) {
            const row = model.get(i);
            if (row.kind === "approval" && row.turnId === turnId && !row.decided) {
                model.setProperty(i, "decided", true);
                model.setProperty(i, "decision", "no answer — closed");
                return true;
            }
        }
        return false;
    }

    function appendReply(chunk) {
        if (streamIndex < 0) {
            const row = blank("assistant");
            row.text = chunk;
            streamIndex = model.count;
            model.append(row);
        } else {
            model.setProperty(streamIndex, "text", (model.get(streamIndex).text || "") + chunk);
        }
        scroll();
    }

    function endReply() {
        streamIndex = -1;
        // The last chunk can grow its row after the view has already moved.
        scroll();
    }

    function decide(index, turnId, label) {
        model.setProperty(index, "decided", true);
        model.setProperty(index, "decision", label);
        panel.approve(turnId, label);
    }

    // Classify an option label by meaning. Deny words win: "Never allow" must
    // not be read as an allowance just because it contains "allow".
    function optionKind(label) {
        const s = String(label).toLowerCase();
        if (/\b(deny|reject|cancel|refuse|never|no|don't|dont|block)\b/.test(s)) return "deny";
        if (/\b(always|session|permanent|forever)\b/.test(s)) return "always";
        if (/\b(once|allow|approve|yes)\b/.test(s)) return "once";
        return "";
    }

    // The option an IpcHandler decision code means, for the row that is open.
    // Clicks and the Agent contract pass the exact label, which wins. The
    // scriptable path passes a code: match it by meaning and NEVER fall back to
    // options[0], or `approve deny` would grant "Allow this once".
    function optionFor(row, decision) {
        const options = JSON.parse(row.optionsJson || "[]");
        if (options.indexOf(decision) >= 0)
            return decision;
        const code = String(decision || "").toLowerCase().trim();
        const kind =
              /^(deny|reject|cancel|refuse|no|never)$/.test(code) ? "deny"
            : /^(always|allow always|allow forever|permanent)$/.test(code) ? "always"
            : /^(once|allow|allow once|yes|approve)$/.test(code) ? "once"
            : "deny";                       // unknown: fail closed, never grant
        const chosen = options.find(o => optionKind(o) === kind);
        if (chosen !== undefined)
            return chosen;
        // No option of that kind: deny rather than send the backend something
        // it could read as an allowance.
        const deny = options.find(o => optionKind(o) === "deny");
        return deny !== undefined ? deny : "deny";
    }

    // The panel is scriptable (and a future "press A to allow" binding): the
    // newest approval that has not been answered yet.
    function approveLast(decision) {
        for (let i = model.count - 1; i >= 0; i--) {
            const row = model.get(i);
            if (row.kind === "approval" && !row.decided) {
                decide(i, row.turnId, optionFor(row, decision));
                return true;
            }
        }
        return false;
    }

    function submit() {
        const t = input.text.trim();
        if (t === "" || busy)
            return;
        input.text = "";
        ask(t);
    }

    visible: open
    screen: Ui.screen

    anchors {
        top: true
        bottom: true
        left: true
        right: true
    }
    color: "transparent"
    exclusionMode: ExclusionMode.Ignore

    WlrLayershell.namespace: "shani-chronoa"
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.keyboardFocus: (open) && !Osk.remote ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None

    BackgroundEffect.blurRegion: blurEnabled ? panelRegion : null
    Region {
        id: panelRegion
        item: card
        radius: Theme.px(22)
    }

    Rectangle {
        anchors.fill: parent
        color: Theme.scrim

        MouseArea {
            anchors.fill: parent
            onClicked: panel.dismiss()
        }
    }

    Rectangle {
        id: card
        width: Math.max(0, Math.min(Theme.px(880), parent.width - Theme.px(parent.width < Theme.px(650) ? 24 : 96)))
        height: Math.max(0, Math.min(Theme.px(panel.compact ? 740 : 620),
            parent.height - Theme.px(panel.shortWindow ? 74 : panel.compact ? 96 : 120)))
        anchors.centerIn: parent
        clip: true
        radius: Theme.px(22)
        color: Theme.glassStrong
        border.width: 1
        border.color: Theme.alpha(Theme.text, 0.12)

        // NOTE: no decorative glow here — a flat translucent circle reads as a
        // hard-edged blob at 0.07 alpha, and a real radial gradient would need
        // Qt5Compat. The border and the wallpaper's own colour are enough.

        // slide up + fade in when the panel opens
        Behavior on opacity { NumberAnimation { duration: Theme.animEnter; easing.type: Easing.OutCubic } }
        transform: Translate {
            y: open ? 0 : 24
            Behavior on y { NumberAnimation { duration: Theme.animEnter; easing.type: Easing.OutCubic } }
        }

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: Theme.px(panel.compact ? 12 : 20)
            spacing: Theme.px(panel.compact ? 8 : 12)

            // ---- header -------------------------------------------------
            RowLayout {
                Layout.fillWidth: true
                spacing: Theme.px(10)

                Item {
                    Layout.preferredWidth: Theme.px(20)
                    Layout.preferredHeight: Theme.px(20)

                    Rectangle {
                        anchors.centerIn: parent
                        width: Theme.px(16)
                        height: Theme.px(16)
                        radius: Theme.px(8)
                        color: Theme.alpha(panel.stateColor(), 0.15)
                    }
                    Icon {
                        anchors.centerIn: parent
                        name: panel.stateIcon()
                        size: Theme.px(12)
                        color: panel.stateColor()
                    }
                    Rectangle {
                        id: halo
                        anchors.centerIn: parent
                        width: Theme.px(20)
                        height: Theme.px(20)
                        radius: Theme.px(10)
                        color: "transparent"
                        border.width: 1.5
                        border.color: panel.stateColor()
                        opacity: 0
                    }
                }

                Text {
                    text: Tr.t("Chronoa")
                    color: panel.textColor
                    font.family: Theme.font
                    font.pixelSize: Theme.type("heading")
                    font.weight: Font.DemiBold
                }

                Text {
                    Layout.fillWidth: panel.compact
                    Layout.minimumWidth: 0
                    text: panel.stateLabel()
                    elide: Text.ElideRight
                    color: panel.stateColor()
                    font.family: Theme.font
                    font.pixelSize: Theme.type("body")
                }

                Text {
                    visible: !panel.compact && panel.detail !== ""
                    Layout.minimumWidth: 0
                    text: "· " + panel.detail
                    color: panel.dimColor
                    font.family: Theme.font
                    font.pixelSize: Theme.type("small")
                    elide: Text.ElideRight
                    Layout.maximumWidth: Theme.px(280)
                }

                Item { Layout.fillWidth: true; visible: !panel.compact }

                Rectangle {
                    visible: !panel.compact
                    Layout.preferredWidth: modelChip.implicitWidth + 16
                    Layout.preferredHeight: Theme.px(22)
                    radius: Theme.px(11)
                    color: Theme.alpha(Theme.text, 0.05)
                    border.width: 1
                    border.color: Theme.alpha(Theme.text, 0.08)

                    Text {
                        id: modelChip
                        anchors.centerIn: parent
                        text: panel.modelLabel
                        color: panel.dimColor
                        font.family: Theme.mono
                        font.pixelSize: Theme.type("caption")
                    }
                }

                IconButton {
                    icon: "window-close-symbolic"
                    tip: Tr.t("Close")
                    onClicked: panel.dismiss()
                }
            }

            Text {
                visible: panel.compact && panel.state !== "waiting" && panel.detail !== ""
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                text: panel.detail
                elide: Text.ElideRight
                color: panel.dimColor
                font.family: Theme.font
                font.pixelSize: Theme.type("small")
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 1
                color: Theme.alpha(Theme.text, 0.07)
            }

            // ---- empty state ----------------------------------------------
            ColumnLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                visible: panel.model.count === 0
                spacing: Theme.px(16)

                Item { Layout.fillHeight: true }   // vertical centre, the layout way

                // a soft orb like the Island's companion, so the empty state
                // feels like the same companion waiting, not an empty box
                Rectangle {
                    id: idleOrb
                    Layout.preferredWidth: Theme.px(64); Layout.preferredHeight: Theme.px(64)
                    radius: Theme.px(32)
                    gradient: Gradient {
                        GradientStop { position: 0.0; color: Theme.alpha(Theme.accent, 0.18) }
                        GradientStop { position: 1.0; color: Theme.alpha(Theme.accent, 0.05) }
                    }
                    layer.enabled: true
                    layer.effect: MultiEffect {
                        shadowEnabled: true
                        shadowColor: Theme.alpha(Theme.accent, 0.30)
                        shadowBlur: 16
                        shadowVerticalOffset: 0
                        shadowHorizontalOffset: 0
                        autoPaddingEnabled: true
                    }
                    SequentialAnimation {
                        running: idleOrb.visible && !Settings.data.reduceMotion
                        loops: Animation.Infinite
                        NumberAnimation { target: idleOrb; property: "opacity"; from: 0.55; to: 0.95; duration: Theme.mot(2200); easing.type: Easing.InOutSine }
                        NumberAnimation { target: idleOrb; property: "opacity"; from: 0.95; to: 0.55; duration: Theme.mot(2200); easing.type: Easing.InOutSine }
                    }
                    Layout.alignment: Qt.AlignHCenter
                }

                Text {
                    text: Tr.t("Ask for a job.")
                    color: Theme.text
                    font.family: Theme.font
                    font.pixelSize: Theme.type("subtitle")
                    font.weight: Font.DemiBold
                    Layout.alignment: Qt.AlignHCenter
                    horizontalAlignment: Text.AlignHCenter
                }
                Text {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    wrapMode: Text.Wrap
                    text: Tr.t("Chronoa runs it on this machine and asks before anything changes.")
                    color: Theme.alpha(Theme.dim, 0.7)
                    font.family: Theme.font
                    font.pixelSize: Theme.type("body")
                    lineHeight: 1.5
                    Layout.alignment: Qt.AlignHCenter
                    horizontalAlignment: Text.AlignHCenter
                }
                Item { Layout.fillHeight: true }
            }

            // A plain Column, not a ListView: the conversation is short and
            // delegate recycling left the newest row laid out (it had a height
            // and a position) but unpainted until another row arrived.
            Flickable {
                id: list
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumHeight: 0
                visible: panel.model.count > 0
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                contentWidth: width
                contentHeight: rows.implicitHeight

                onContentHeightChanged: scroll()

                Column {
                    id: rows
                    width: list.width
                    spacing: Theme.px(6)

                    Repeater {
                        model: panel.model

                        delegate: Item {
                            id: row
                            required property int index
                            required property string kind
                            required property string text
                            required property string title
                            required property string detail
                            required property string turnId
                            required property bool decided
                            required property string decision
                            required property string optionsJson

                            readonly property var optionLabels: JSON.parse(optionsJson || "[]")

                            width: rows.width
                            height: {
                                if (kind === "user")
                                return userBubble.height + 14;
                                if (kind === "assistant")
                                return asstText.height + 14;
                                if (kind === "tool")
                                return Theme.px(32);
                                if (kind === "approval")
                                return approvalCard.height + 14;
                                return systemText.implicitHeight + Theme.px(6);
                            }

                            // user: right-aligned bubble with accent tint
                            Rectangle {
                                id: userBubble
                                visible: row.kind === "user"
                                anchors.right: parent.right
                                anchors.top: parent.top
                                width: Math.min(row.width * 0.72, userText.implicitWidth + 28)
                                height: userText.implicitHeight + 18
                                radius: Theme.px(12)
                                color: Theme.alpha(Theme.accent, 0.16)
                                border.width: 1
                                border.color: Theme.alpha(Theme.accent, 0.28)
                                layer.enabled: true
                                layer.effect: MultiEffect {
                                    shadowEnabled: true
                                    shadowColor: Theme.shadowSoft
                                    shadowBlur: 4
                                    shadowVerticalOffset: 2
                                    shadowHorizontalOffset: 0
                                    autoPaddingEnabled: true
                                }

                                Text {
                                    id: userText
                                    anchors.fill: parent
                                    anchors.margins: Theme.px(9)
                                    text: row.text
                                    color: panel.textColor
                                    font.family: Theme.font
                                    font.pixelSize: Theme.type("body")
                                    wrapMode: Text.Wrap
                                }
                            }

                            // assistant: full-width prose with a subtle accent leader
                            Rectangle {
                                visible: row.kind === "assistant"
                                anchors.left: parent.left
                                anchors.right: parent.right
                                anchors.top: parent.top
                                color: "transparent"
                                Rectangle {
                                    width: Theme.px(3)
                                    radius: 2
                                    color: panel.accent
                                    anchors.left: parent.left
                                    anchors.verticalCenter: parent.verticalCenter
                                    anchors.leftMargin: -3
                                    height: Math.min(24, asstText.implicitHeight)
                                    Behavior on height { NumberAnimation { duration: Theme.anim } }
                                }
                                Text {
                                    id: asstText
                                    textFormat: Text.PlainText
                                    anchors.left: parent.left
                                    anchors.right: parent.right
                                    anchors.top: parent.top
                                    anchors.leftMargin: Theme.px(8)
                                    text: row.text
                                    color: panel.textColor
                                    font.family: Theme.font
                                    font.pixelSize: Theme.type("body")
                                    lineHeight: 1.35
                                    wrapMode: Text.Wrap
                                }
                            }

                            // tool activity: a pill, not a message
                            Rectangle {
                                visible: row.kind === "tool"
                                anchors.left: parent.left
                                anchors.top: parent.top
                                width: Math.min(row.width, toolText.implicitWidth + Theme.px(36))
                                height: Theme.px(28)
                                radius: Theme.px(8)
                                color: Theme.alpha(Theme.amber, 0.10)
                                border.width: 1
                                border.color: Theme.alpha(Theme.amber, 0.25)

                                RowLayout {
                                    anchors.fill: parent
                                    anchors.leftMargin: Theme.px(11)
                                    anchors.rightMargin: Theme.px(11)
                                    spacing: Theme.px(7)

                                    Rectangle {
                                        Layout.preferredWidth: Theme.px(5)
                                        Layout.preferredHeight: Theme.px(5)
                                        radius: Theme.px(3)
                                        color: panel.amber
                                    }
                                    Text {
                                        id: toolText
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0
                                        elide: Text.ElideRight
                                        text: row.text
                                        color: Theme.amber
                                        font.family: Theme.mono
                                        font.pixelSize: Theme.type("caption")
                                    }
                                }
                            }

                            // approval: inline, not a notification you might miss
                            Glass {
                                id: approvalCard
                                visible: row.kind === "approval"
                                strong: true
                                elevation: "card"
                                anchors.left: parent.left
                                anchors.right: parent.right
                                anchors.top: parent.top
                                width: parent.width
                                height: approvalCol.implicitHeight + 24
                                radius: Theme.px(12)
                                color: Theme.alpha(Theme.amber, 0.06)
                                border.width: 1
                                border.color: Theme.alpha(Theme.amber, 0.25)
                                layer.enabled: true
                                layer.effect: MultiEffect {
                                    shadowEnabled: true
                                    shadowColor: Theme.shadowCard
                                    shadowBlur: 8
                                    shadowVerticalOffset: 2
                                    shadowHorizontalOffset: 0
                                    autoPaddingEnabled: true
                                }

                                Rectangle {
                                    width: Theme.px(3)
                                    radius: 2
                                    color: panel.amber
                                    anchors.left: parent.left
                                    anchors.verticalCenter: parent.verticalCenter
                                    anchors.leftMargin: -3
                                    height: Math.min(32, approvalCol.implicitHeight)
                                    Behavior on height { NumberAnimation { duration: Theme.anim } }
                                }

                                Column {
                                    id: approvalCol
                                    anchors.left: parent.left
                                    anchors.right: parent.right
                                    anchors.top: parent.top
                                    anchors.margins: Theme.px(12)
                                    anchors.leftMargin: Theme.px(20)
                                    spacing: Theme.px(6)

                                    Text {
                                        width: parent.width
                                        wrapMode: Text.Wrap
                                        text: row.title
                                        color: panel.textColor
                                        font.family: Theme.font
                                        font.pixelSize: Theme.type("body")
                                        font.weight: Font.DemiBold
                                    }
                                    Text {
                                        width: parent.width
                                        text: row.detail
                                        color: panel.dimColor
                                        font.family: Theme.font
                                        font.pixelSize: Theme.type("small")
                                        wrapMode: Text.Wrap
                                    }

                                    Flow {
                                        width: parent.width
                                        spacing: Theme.px(8)
                                        visible: !row.decided

                                        Repeater {
                                            model: row.optionLabels

                                            Rectangle {
                                                required property string modelData
                                                required property int index
                                                width: Math.min(parent.width, Math.max(btnLabel.implicitWidth + Theme.px(22), Theme.touchTarget))
                                                height: Math.max(Theme.px(28), Theme.touchTarget)
                                                Accessible.role: Accessible.Button
                                                Accessible.name: modelData
                                                Accessible.onPressAction: choose()
                                                function choose() { panel.decide(row.index, row.turnId, modelData); }
                                                radius: Theme.px(8)
                                                color: index === 0
                                                ? Theme.alpha(Theme.accent, 0.22)
                                                : Theme.alpha(Theme.text, 0.06)
                                                border.width: 1
                                                border.color: index === 0
                                                ? Theme.alpha(Theme.accent, 0.55)
                                                : Theme.alpha(Theme.text, 0.10)

                                                Text {
                                                    id: btnLabel
                                                    anchors.centerIn: parent
                                                    width: parent.width - Theme.px(22)
                                                    horizontalAlignment: Text.AlignHCenter
                                                    text: modelData
                                                    elide: Text.ElideRight
                                                    color: panel.textColor
                                                    font.family: Theme.font
                                                    font.pixelSize: Theme.type("small")
                                                }
                                                KeyFocus { onActivated: parent.choose() }
                                                MouseArea {
                                                    anchors.fill: parent
                                                    cursorShape: Qt.PointingHandCursor
                                                    onClicked: parent.choose()
                                                }
                                            }
                                        }
                                    }

                                    Text {
                                        visible: row.decided
                                        // A closed card is not an answer; do not put a
                                        // tick beside words the person never chose.
                                        text: (row.decision.indexOf("no answer") === 0 ? "· " : "✓ ")
                                        + row.decision
                                        color: panel.accent
                                        font.family: Theme.font
                                        font.pixelSize: Theme.type("small")
                                    }
                                }
                            }

                            // system line
                            Text {
                                id: systemText
                                visible: row.kind === "system"
                                anchors.left: parent.left
                                anchors.right: parent.right
                                anchors.top: parent.top
                                text: row.text
                                color: panel.dimColor
                                font.family: Theme.mono
                                font.pixelSize: Theme.type("caption")
                                wrapMode: Text.Wrap
                            }
                        }
                    }
                }
            }

            // ---- quick skills -------------------------------------------
            Flow {
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                spacing: Theme.px(6)
                visible: !panel.busy

                Repeater {
                    model: (panel.lastAsks ? [{ label: Tr.t("Yes, set it up"), prompt: "Yes, set that up as a rule" }] : []).concat([
                        { label: Tr.t("Battery"), prompt: "What's eating my battery?" },
                        { label: Tr.t("Summarise screen"), prompt: "Summarise what's on my screen." },
                        { label: Tr.t("Tidy desktop"), prompt: "Tidy my desktop." },
                        { label: Tr.t("Dictate"), prompt: "", action: "dictate" }
                    ])

                    Rectangle {
                        required property var modelData
                        width: Math.min(parent.width, chipLabel.implicitWidth + Theme.px(20))
                        height: Math.max(Theme.px(26), Theme.touchTarget)
                        Accessible.role: Accessible.Button
                        Accessible.name: modelData.label
                        Accessible.onPressAction: activate()
                        function activate() {
                            if (modelData.action)
                                panel.action(modelData.action);
                            else
                                panel.ask(modelData.prompt);
                        }
                        radius: Theme.px(13)
                        color: chipArea.containsMouse ? Theme.alpha(Theme.accent, 0.16) : Theme.alpha(Theme.text, 0.04)
                        border.width: 1
                        border.color: Theme.alpha(Theme.text, 0.08)

                        Text {
                            id: chipLabel
                            anchors.centerIn: parent
                            width: parent.width - Theme.px(20)
                            horizontalAlignment: Text.AlignHCenter
                            elide: Text.ElideRight
                            text: modelData.label
                            color: panel.dimColor
                            font.family: Theme.font
                            font.pixelSize: Theme.type("small")
                        }
                        KeyFocus { onActivated: parent.activate() }
                        MouseArea {
                            id: chipArea
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: parent.activate()
                        }
                    }
                }
            }

            // ---- composer ------------------------------------------------
            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: Math.max(Theme.px(48), Theme.touchTarget + Theme.px(4))
                Layout.minimumWidth: 0
                radius: Theme.px(14)
                color: Theme.alpha(Theme.text, 0.05)
                border.width: 1
                border.color: input.activeFocus ? Theme.alpha(Theme.accent, 0.55) : Theme.alpha(Theme.text, 0.10)

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: Theme.px(14)
                    anchors.rightMargin: Theme.px(8)
                    spacing: Theme.px(8)

                    TextInput {
                        id: input
                        Accessible.role: Accessible.EditableText
                        Accessible.name: Tr.t("Ask Chronoa")
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0
                        color: panel.textColor
                        font.family: Theme.font
                        font.pixelSize: Theme.type(panel.compact ? "body" : "heading")
                        selectionColor: Theme.alpha(Theme.accent, 0.35)
                        clip: true

                        Keys.onEscapePressed: panel.dismiss()
                        Keys.onReturnPressed: panel.submit()
                        Keys.onEnterPressed: panel.submit()

                        // inside the field: a sibling in the RowLayout would take a column of its own
                        Text {
                            visible: input.text === ""
                            width: input.width
                            elide: Text.ElideRight
                            text: panel.compact ? Tr.t("Ask Chronoa") : Tr.t("Ask Chronoa, or describe a task…")
                            color: Theme.alpha(Theme.dim, 0.75)
                            font.family: Theme.font
                            font.pixelSize: input.font.pixelSize
                            anchors.left: parent.left
                            anchors.verticalCenter: parent.verticalCenter
                        }
                    }

                    IconButton {
                        icon: panel.state === "listening" ? "media-playback-stop-symbolic" : "audio-input-microphone-symbolic"
                        tip: panel.state === "listening" ? Tr.t("Stop listening") : Tr.t("Start listening")
                        on: panel.state === "listening"
                        onClicked: panel.action("toggle-listening")
                    }

                    IconButton {
                        icon: panel.canStop ? "media-playback-stop-symbolic" : "mail-send-symbolic"
                        tip: panel.canStop
                            ? (panel.stopping ? Tr.t("Stopping Chronoa…") : Tr.t("Stop Chronoa"))
                            : Tr.t("Send message")
                        enabled: panel.canStop ? !panel.stopping : !panel.busy && input.text.trim() !== ""
                        onClicked: {
                            if (panel.canStop)
                                panel.stop();
                            else
                                panel.submit();
                        }
                    }
                }
            }

            Text {
                visible: !panel.compact
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                elide: Text.ElideRight
                text: Tr.t("↵ send    esc close    ·    tools ask before they change anything")
                color: Theme.dim
                font.family: Theme.font
                font.pixelSize: Theme.type("body")
            }
        }
    }

    // pulsing halo while Chronoa is working
    SequentialAnimation {
        running: (panel.state === "listening" || panel.state === "thinking" || panel.state === "speaking") && !Settings.data.reduceMotion
        loops: Animation.Infinite
        NumberAnimation { target: halo; property: "opacity"; from: 0.0; to: 0.9; duration: Theme.mot(520) }
        NumberAnimation { target: halo; property: "opacity"; from: 0.9; to: 0.0; duration: Theme.mot(520) }
    }

    onOpenChanged: {
        if (open) {
            Qt.callLater(function () { input.forceActiveFocus(); });
        } else {
            input.focus = false;
        }
    }
}
