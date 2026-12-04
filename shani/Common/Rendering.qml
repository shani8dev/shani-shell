pragma Singleton
// Is this session drawn by the CPU? (bridge/render.py asks Mesa once at start.)
// With no GPU driver - most virtual machines, a driver that failed to load -
// every animation, blur and shadow costs CPU time and the desktop feels slow,
// so for that session they are turned down (Settings.lessMotion, blurWanted,
// Glass shadows). "Effects without a graphics driver" (Settings > Look) turns
// them back on, and is remembered.
import Quickshell
import Quickshell.Io
import QtQuick
import "ToolPath.js" as ToolPath

Singleton {
    id: root
    property string renderer: ""
    property bool software: false
    // the person asked for the effects anyway
    readonly property bool lite: software && !Settings.data.effectsWithoutGpu

    Process {
        running: true
        command: ["python3", ToolPath.of(Quickshell.env("SHANI_RENDER_TOOL"), "render.py")]
        stdout: StdioCollector {
            onStreamFinished: {
                let r = {};
                try { r = JSON.parse(text); } catch (e) { return; }
                root.renderer = r.renderer || "";
                root.software = r.software === true;
            }
        }
    }
}
