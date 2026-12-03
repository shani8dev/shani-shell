"""The Kundali window: what it sends the engine (jyotish-engine).

The engine and its own tests live in the jyotish-engine repo; this file keeps
the checks that read the shell's QML.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_the_window_reads_the_birth_time_as_local_time():
    """The window appended "Z" to the typed time: an Indian birth at 10:00
    was computed as 10:00 UTC (15:30 IST) - the rising sign about three signs
    off. A searched place sends its clock time with its zone ("@Asia/Kolkata",
    converted by the bridge with that day's rules); this computer's place
    sends the local Date's UTC instant. The zone is shown."""
    qml = (ROOT / "shani/Modules/Kundali/KundaliPanel.qml").read_text()
    fn = qml[qml.index("function birthArg()"):]
    fn = fn[:fn.index("\n    }")]
    assert '"@" + win.place.timezone' in fn
    assert 'new Date(win.dateInput + "T" + time + ":00")' in fn and "toISOString()" in fn
    assert qml.count("win.birthArg()") >= 4 and '":00Z"' not in qml.replace('time + ":00Z"', "")
    assert 'Tr.t("Local time, %1"' in qml


