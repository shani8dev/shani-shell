// The SIM's PIN, or a text to send (Modem) — a small card under the bar.
import Quickshell
import Quickshell.Wayland
import QtQuick
import QtQuick.Layouts
import qs.Common
import qs.Services

PanelWindow {
    id: win
    readonly property string mode: Ui.modemDialog       // "pin" | "sms" | ""
    visible: mode !== "" && !Lock.locked
    screen: Quickshell.screens.find(s => s.name === Niri.focusedOutput) || Quickshell.screens[0]
    anchors.top: true
    margins.top: 80
    implicitWidth: Theme.px(400)
    implicitHeight: card.implicitHeight
    color: "transparent"
    exclusionMode: ExclusionMode.Ignore
    WlrLayershell.namespace: "shani-modem"
    // blur behind the card, as on every shell surface (ext-background-effect)
    BackgroundEffect.blurRegion: Settings.blurWanted && visible ? blurArea : null
    Region { id: blurArea; item: card; radius: card.radius }
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.keyboardFocus: (visible) && !Osk.remote ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None

    function close() { Ui.modemDialog = ""; Modem.error = ""; }
    Glass {
        id: card
        width: parent.width
        implicitHeight: col.implicitHeight + 36
        strong: true
        radius: Theme.radiusLarge
        Keys.onEscapePressed: win.close()
        ColumnLayout {
            id: col
            x: 18
            y: 18
            width: parent.width - 36
            spacing: Theme.px(10)
            // three wrong PINs block the SIM: then it wants the PUK (from the
            // SIM's card or the operator) and a new PIN
            readonly property bool puk: win.mode === "pin" && Modem.modem !== null && Modem.modem.locked === "sim-puk"
            RowLayout {
                spacing: Theme.px(10)
                Icon { name: win.mode === "pin" ? "network-cellular-offline" : "mail-send"; size: Theme.px(22); color: Theme.accent }
                Text {
                    Layout.fillWidth: true
                    text: col.puk ? Tr.t("The SIM is blocked") : win.mode === "pin" ? "Unlock the SIM card" : "New text message"
                    color: Theme.text
                    font.family: Theme.font
                    font.pixelSize: Theme.type("heading")
                    font.weight: Font.DemiBold
                }
            }
            Text {
                Layout.fillWidth: true
                visible: col.puk
                text: Tr.t("Three wrong PINs blocked it. Type the PUK printed on the SIM's card (or ask the operator), then a new PIN.")
                color: Theme.dim
                wrapMode: Text.Wrap
                font.family: Theme.font
                font.pixelSize: Theme.type("small")
            }
            TextField {
                id: puk
                Layout.fillWidth: true
                visible: col.puk
                placeholder: Tr.t("PUK (8 digits)")
                secret: true
                mode: "digits"
                onVisibleChanged: if (visible) { text = ""; input.forceActiveFocus(); }
                onAccepted: pin.input.forceActiveFocus()
            }
            TextField {
                id: pin
                Layout.fillWidth: true
                visible: win.mode === "pin"
                placeholder: col.puk ? Tr.t("New PIN") : Tr.t("PIN")
                secret: true
                mode: "digits"   // numeric OSK keypad; a PIN has no letters to predict
                onVisibleChanged: if (visible) { text = ""; if (!col.puk) input.forceActiveFocus(); }
                onAccepted: send.clicked()
            }
            TextField {
                id: to
                Layout.fillWidth: true
                visible: win.mode === "sms"
                placeholder: Tr.t("To — +91 98…")
                onVisibleChanged: if (visible) { text = Ui.smsTo; (text ? body : to).input.forceActiveFocus(); }
                onAccepted: body.input.forceActiveFocus()
                // asked to text someone else while it is open (a text came in, then
                // "Send a message" to another number): the new address, not the old one
                Connections {
                    target: Ui
                    function onSmsToChanged() {
                        if (!to.visible) return;
                        to.text = Ui.smsTo;
                        body.text = "";
                        (to.text ? body : to).input.forceActiveFocus();
                    }
                }
            }
            TextField {
                id: body
                Layout.fillWidth: true
                visible: win.mode === "sms"
                placeholder: Tr.t("Message")
                onVisibleChanged: if (visible) text = ""
                onAccepted: send.clicked()
            }
            Text {
                Layout.fillWidth: true
                visible: text !== ""
                text: Modem.error
                color: Theme.danger
                wrapMode: Text.Wrap
                font.family: Theme.font
                font.pixelSize: Theme.type("small")
            }
            Text {
                Layout.fillWidth: true
                visible: win.mode === "sms" && !Modem.canText
                text: Tr.t("Unlock the SIM and wait for network service before sending texts")
                color: Theme.amber
                wrapMode: Text.Wrap
                font.family: Theme.font
                font.pixelSize: Theme.type("small")
            }
            RowLayout {
                Layout.alignment: Qt.AlignRight
                spacing: Theme.px(8)
                Button { text: Tr.t("Cancel"); onClicked: win.close() }
                Button {
                    id: send
                    kind: "primary"
                    text: win.mode === "pin" ? "Unlock" : "Send"
                    enabled: col.puk ? (puk.text.trim() !== "" && pin.text.trim() !== "")
                           : win.mode === "pin" ? pin.text.trim() !== ""
                                                : (Modem.canText && to.text.trim() !== "" && body.text.trim() !== "")
                    onClicked: {
                        if (col.puk) {
                            if (puk.text.trim() === "" || pin.text.trim() === "") return;
                            Modem.unlockPuk(puk.text.trim(), pin.text.trim());
                            puk.text = "";
                            pin.text = "";
                        } else if (win.mode === "pin") {
                            if (pin.text.trim() === "") return;
                            Modem.unlock(pin.text);
                            pin.text = "";
                        } else if (Modem.canText && to.text.trim() && body.text.trim()) {
                            Modem.text(to.text.trim(), body.text.trim());
                            win.close();
                        }
                    }
                }
            }
        }
    }
    // a PIN that worked closes the card
    Connections {
        target: Modem
        function onModemChanged() { if (win.mode === "pin" && Modem.modem && Modem.modem.locked === "") win.close(); }
    }
}
