pragma Singleton
// Chronoa state for the whole shell (bar pill, cue, panel). Turn events are
// re-emitted for Modules/Chronoa, which owns the transcript.
import Quickshell
import QtQuick
import qs.Common

Singleton {
    id: root

    property bool open: false
    property bool busy: false
    property string turnId: ""
    property bool stopping: false
    property bool visible: true
    property string state: "offline"
    property string detail: ""
    property string cueText: ""
    property bool cueHold: false
    property string title: ""
    property string art: ""           // Chronoa's latest mascot frame (a PNG it rewrites)
    property int artRev: 0
    property string step: ""          // the tool step in progress
    property var approval: null       // { id, text, detail, options } awaiting an answer

    signal turn(var e)                // a dev.shani.chronoa.Agent event
    signal system(string text)        // a line for the transcript
    signal userAsked(string text)

    readonly property color color: state === "listening" || state === "idle" ? Theme.accent
        : state === "speaking" ? Theme.blue : state === "waiting" ? Theme.red
        : state === "offline" ? Theme.faint : Theme.amber
    readonly property string label: ["offline", "thinking", "listening", "speaking", "waiting"].indexOf(state) >= 0 ? state : "ready"

    property string lastAsked: ""      // what was asked last (the tests read it)
    property string lastReply: ""      // the answer to it, as it streams in
    function ask(text) {
        if (busy || !String(text || "").trim())
            return;
        lastAsked = text;
        lastReply = "";
        userAsked(text);
        // progress and approvals show in the Island; the conversation panel
        // opens when asked for (or on an error), not on every question
        busy = true;
        if (!Bridge.send({ op: "ask", text: text, enabled: Settings.loaded && Settings.data.chronoaEnabled })) {
            busy = false;
            system("Chronoa bridge is not connected — is shani-chronoa-bridge.service running?");
            open = true;
        }
    }
    function stop() {
        if (!turnId || stopping)
            return;
        stopping = Bridge.send({ op: "cancel", id: turnId });
    }

    function finishTurn(nextState) {
        if (approval)
            turn({ event: "approval_closed", id: approval.id });
        approval = null;
        turnId = "";
        stopping = false;
        busy = false;
        step = "";
        state = nextState;
    }

    function action(name) {
        Bridge.send({ op: "action", name: name });
    }
    // No direct surface-open exists in Modules/Chronoa (the panel is a
    // conversation only; the bridge only forwards "page:" actions via D-Bus),
    // so the editor and diff surfaces are opened by asking Chronoa in words.
    // When Chronoa grows a real open-editor/open-diff surface, point these
    // there instead of the ask fallback.
    function openEditor(path) {
        const p = path ? " " + path : "";
        ask("Open file" + p + " in the editor");
    }
    function openDiff() {
        ask("Open the diff surface and show what changed");
    }
    function approve(id, decision) {
        Bridge.send({ op: "approve", id: id, decision: decision });
        if (approval && approval.id === id)
            approval = null;
    }

    function handleTurn(e) {
        if (e.event === "thinking") {
            state = "thinking";
            busy = true;
        } else if (e.event === "state") {
            state = e.state || "thinking";
            busy = turnId !== "" || state !== "idle";
        } else if (e.event === "tool") {
            state = "thinking";
            busy = true;
            step = e.text || "";
        } else if (e.event === "tool_done") {
            step = "";
        } else if (e.event === "reply") {
            state = "speaking";
            lastReply += e.text || "";
            // attribute the answer to the model/provider that produced it
            if (e.provider) AIProviders.lastProvider = String(e.provider);
            if (e.model) AIProviders.lastModel = String(e.model);
        } else if (e.event === "approval") {
            state = "waiting";
            approval = { id: e.id, text: e.text || "", detail: e.detail || "",
                         options: (e.options && e.options.length) ? e.options.map(String) : ["Allow this once", "Deny"] };
        } else if (e.event === "approval_closed") {
            if (approval && approval.id === e.id)
                approval = null;
            state = busy ? "thinking" : "idle";
        } else if (e.event === "done") {
            finishTurn("idle");
        }
        turn(e);
    }

    Timer {
        id: cueTimer
        interval: root.cueHold ? 8000 : 3200
        onTriggered: root.cueText = ""
    }

    Connections {
        target: Bridge
        function onConnectedChanged() {
            if (!Bridge.connected) {
                const interrupted = root.busy;
                root.finishTurn("offline");
                if (interrupted) {
                    root.turn({ event: "done" });
                    root.system(Tr.t("Connection to Chronoa was lost. Send your message again."));
                }
            }
        }
        function onMessage(e) {
            if (e.type === "state" || e.type === "hello") {
                if (!root.approval)
                    root.state = e.state || "idle";
                root.detail = e.detail || "";
                root.title = e.title || "";
                if (e.type === "hello") {
                    root.visible = e.visible !== false;
                    if (e.art)
                        root.art = e.art;
                }
            } else if (e.type === "art") {
                root.art = e.path;
                root.artRev = e.rev || root.artRev + 1;
            } else if (e.type === "cue") {
                root.cueText = e.text;
                root.cueHold = !!e.hold;
                cueTimer.restart();
            } else if (e.type === "mascot") {
                root.visible = !!e.visible;
            } else if (e.type === "notice") {
                if (root.open)
                    root.system(e.text);
            } else if (e.type === "turn") {
                root.turnId = e.id || "";
            } else if (e.type === "interrupted" && e.id === root.turnId) {
                root.finishTurn("offline");
                root.turn({ event: "done" });
                root.system(Tr.t("The Chronoa engine stopped. Send your message again."));
            } else if (e.type === "cancel-error" && e.id === root.turnId) {
                root.stopping = false;
                root.system(e.text);
            } else if (e.type === "error") {
                root.finishTurn("idle");
                root.turn({ event: "done" });
                root.system(e.text);
                root.open = true;
            } else if (e.type === "event") {
                root.handleTurn(e);
            }
        }
    }
}
