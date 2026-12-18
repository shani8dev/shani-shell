# sourced by dev/shell-test.sh (or alone: sh dev/check.sh shell=app-locks)
# ---- apps kept open by "Close all", as Android's lock in Recents ------------------
# Locked from the dock's app menu (or the window menu, or the overview's list),
# an app's windows survive the overview's "Close all"; the others close. The
# lock is per app, kept in Settings, and shown on its dock tile.
A11Y=${A11Y:-/testbed/lib/a11y_client.py}
wins() { niri msg -j windows | python3 -c "import json,sys; print(sum(1 for w in json.load(sys.stdin) if w['app_id'] == '$1'))"; }
if [ ! -f "$A11Y" ]; then
    result app-locks SKIP "no a11y client mounted"
else
settings '{"dockVisibility": "always", "lockedApps": []}'
foot --app-id=keep-me sh -c 'sleep 300' >/dev/null 2>&1 &
K=$!
foot --app-id=close-me sh -c 'sleep 300' >/dev/null 2>&1 &
C=$!
_n=0; until [ "$(wins keep-me)" = 1 ] && [ "$(wins close-me)" = 1 ] || [ $_n -ge 30 ]; do sleep 0.25; _n=$((_n+1)); done
sleep 0.8

# the dock's app menu: keep it
ipc dockMenu keep-me; sleep 0.8
timeout 20 python3 "$A11Y" press "menu item:^Keep open when closing all$" >/dev/null 2>&1
waitfor "'keep-me' in d['lockedApps']" 3 && result app-lock-from-dock-menu PASS || result app-lock-from-dock-menu FAIL "$(q "['lockedApps']")"
ipc dockMenu ""; sleep 0.3; ipc closeAll; sleep 0.3
grep -q '"keep-me"' "$SHANI_SHELL_SETTINGS" && result app-lock-kept-in-settings PASS || result app-lock-kept-in-settings FAIL "$(grep -o '"lockedApps":[^]]*]' "$SHANI_SHELL_SETTINGS")"
timeout 20 python3 "$A11Y" find "button:keep-me.*Kept open" >/dev/null 2>&1 && result app-lock-shown-on-dock-tile PASS || result app-lock-shown-on-dock-tile FAIL "$(timeout 20 python3 "$A11Y" find "button:keep-me" 2>&1 | head -2 | tr '\n' ';')"

# the overview's Close all: names what it keeps, closes the rest
niri msg action toggle-overview; sleep 1.2
timeout 20 python3 "$A11Y" find "button:^keep-me is kept open$" >/dev/null 2>&1 && result app-lock-listed-in-overview PASS || result app-lock-listed-in-overview FAIL "$(timeout 20 python3 "$A11Y" find "button:open$" 2>&1 | head -4 | tr '\n' ';')"
shot app-locks-overview 0.3
timeout 20 python3 "$A11Y" press "button:^Close all but the kept ones" >/dev/null 2>&1; sleep 0.4
timeout 20 python3 "$A11Y" press "button:^Close 1 windows, keep 1" >/dev/null 2>&1
_n=0; until [ "$(wins close-me)" = 0 ] || [ $_n -ge 20 ]; do sleep 0.25; _n=$((_n+1)); done
[ "$(wins close-me)" = 0 ] && [ "$(wins keep-me)" = 1 ] && result app-lock-survives-close-all PASS \
    || result app-lock-survives-close-all FAIL "close-me $(wins close-me), keep-me $(wins keep-me)"
niri msg action toggle-overview 2>/dev/null; sleep 0.6

# unlocked again (the window menu), and it is just another window
niri msg action focus-window --id "$(niri msg -j windows | python3 -c "import json,sys; print(next(w['id'] for w in json.load(sys.stdin) if w['app_id'] == 'keep-me'))")"; sleep 0.3
ipc windowMenu; sleep 0.8
timeout 20 python3 "$A11Y" press "menu item:^Let Close all close it$" >/dev/null 2>&1
waitfor "'keep-me' not in d['lockedApps']" 3 && result app-unlock PASS || result app-unlock FAIL "$(q "['lockedApps']")"
ipc closeAll
kill $K $C 2>/dev/null
settings '{}'
fi
