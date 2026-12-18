"""Apps kept open by "Close all" (Android's lock in Recents): Services/AppLocks."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def read(p):
    return (ROOT / p).read_text()


def test_locks_are_a_setting_kept_across_sign_ins():
    assert "property var lockedApps: []" in read("shani/Common/Settings.qml")
    s = read("shani/Services/AppLocks.qml")
    assert "Settings.data.lockedApps = list" in s
    # by app id, case folded the way Taskbar groups windows
    assert "toLowerCase()" in s and "function isLocked(w)" in s


def test_only_close_all_respects_the_lock():
    ov = read("shani/Modules/Overview/OverviewStats.qml")
    assert "AppLocks.closable(windows)" in ov
    assert "for (const w of win.closing)" in ov
    # closing the app itself still closes it (a swipe on a locked card does too)
    for f in ("shani/Modules/Dock/Dock.qml", "shani/Modules/Switcher/Switcher.qml", "shani/Modules/WindowMenu/WindowMenu.qml"):
        assert "AppLocks.closable" not in read(f), f


def test_lock_can_be_set_from_dock_window_menu_and_overview():
    assert "AppLocks.toggle(cell.modelData.windows[0].app_id)" in read("shani/Modules/Dock/Dock.qml")
    assert "AppLocks.toggle(target.app_id)" in read("shani/Modules/WindowMenu/WindowMenu.qml")
    assert "AppLocks.toggle(appRow.modelData.key)" in read("shani/Modules/Overview/OverviewStats.qml")


def test_dock_menu_entries_survive_rebuilding_the_menu():
    # toggling the lock relabels the entry, which rebuilds the menu under the press
    d = read("shani/Modules/Dock/Dock.qml")
    assert "const d = win, f = tileFocus, e = modelData; e.run();" in d
    assert "const d = win, f = tileFocus, e = parent.modelData; e.run();" in d
