pragma Singleton
// Apps kept open by "Close all", as Android's lock in Recents: lock your music
// player or your chat, and clearing everything else leaves them running. A
// lock is per app (every window of it), kept across sign-ins, and only bulk
// closing respects it - closing the app itself (its window's close button, the
// dock's "Close", the switcher) still closes it, as a swipe on a locked card does.
//
//   AppLocks.isLocked(window)        AppLocks.isLockedId(appId)
//   AppLocks.toggle(appId)           AppLocks.closable(windows)  the ones Close all may close
import Quickshell
import QtQuick
import qs.Common

Singleton {
    id: root
    readonly property var ids: Array.from(Settings.data.lockedApps || []).map(x => String(x).toLowerCase())
    function keyOf(appId) { return String(appId || "").toLowerCase(); }
    function isLockedId(appId) { const k = keyOf(appId); return k !== "" && root.ids.indexOf(k) >= 0; }
    function isLocked(w) { return !!w && isLockedId(w.app_id); }
    function toggle(appId) {
        const k = keyOf(appId);
        if (k === "")
            return;
        const list = root.ids.filter(x => x !== k);
        if (list.length === root.ids.length)
            list.push(k);
        Settings.data.lockedApps = list;
    }
    function closable(windows) { return Array.from(windows || []).filter(w => !root.isLocked(w)); }
}
