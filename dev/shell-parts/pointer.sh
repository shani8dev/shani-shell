# sourced by dev/shell-test.sh (or alone: sh dev/check.sh shell=pointer)
# ---- what a real mouse does: clicks, double-clicks, other buttons, the wheel ----
# Through dev/vpointer.py (niri's wlr-virtual-pointer), not IPC: a handler that
# never sees the click is exactly what IPC-only tests miss. AT-SPI gives each
# control's place inside its own layer surface; the surfaces' offsets here are
# the layout's (bar 10 px in from the left, dock at the bottom, rail below the
# bar). A touchpad and a touch screen cannot be made in this session (niri has
# no virtual touch or gesture device): their settings are checked by
# input-include-valid and tests/test_input_config_fixes.py, their gesture
# arithmetic by tests/test_gestures.py.
VP="python3 /work/dev/vpointer.py"
A11Y=${A11Y:-/testbed/lib/a11y_client.py}
sh_=$(niri msg -j outputs | python3 -c "import json,sys; print(next(iter(json.load(sys.stdin).values()))['logical']['height'])")
# at SURFACE QUERY: the control's centre on the screen
at() {
    c=$(timeout 20 python3 "$A11Y" center "$2" 2>/dev/null | head -1) || return 1
    set -- "$1" $c
    case "$1" in
        bar)  echo "$(( $2 + 10 )) $3" ;;
        dock) echo "$2 $(( $3 + sh_ - 122 ))" ;;
        rail) echo "$2 $(( $3 + 56 ))" ;;
    esac
}
wins() { niri msg -j windows | python3 -c "import json,sys; print(sum(1 for w in json.load(sys.stdin) if w['app_id'] == '$1'))"; }

if [ ! -f "$A11Y" ]; then
    result pointer-a11y SKIP "no a11y client mounted"
else
settings '{"dockVisibility": "always"}'
$VP move 960 400
foot --app-id=ptr-test sh -c 'sleep 300' >/dev/null 2>&1 &
PPID_=$!
_n=0; until [ "$(wins ptr-test)" = 1 ] || [ $_n -ge 20 ]; do sleep 0.25; _n=$((_n+1)); done
sleep 1

# the bar's title: a double-click maximizes (to the edges) and gives the size back;
# a single click opens the window's menu - and a double-click never flashes it
title() { at bar "button:^Maximise$" | { read -r x y; echo "$(( x - 60 )) $y"; }; }    # the title text, left of its buttons
t=$(title)
$VP move $t double; sleep 0.8
waitfor "d['edgesAttached']" 3 && [ "$(q "['windowMenu']")" = False ] && result pointer-title-double-click-maximizes PASS \
    || result pointer-title-double-click-maximizes FAIL "attached $(q "['edgesAttached']") menu $(q "['windowMenu']") at $t"
t=$(title)      # the bar laid itself out again, attached
$VP move $t double; sleep 0.8
waitfor "not d['edgesAttached']" 3 && result pointer-title-double-click-restores PASS || result pointer-title-double-click-restores FAIL "$(q "['edgesAttached']")"
t=$(title)
$VP move $t click
waitfor "d['windowMenu']" 3 && result pointer-title-click-opens-menu PASS || result pointer-title-click-opens-menu FAIL "$(q "['windowMenu']") at $t"
wtype -k Escape; ipc closeAll; sleep 0.5

# the bar's own maximize button: to the edges, no gaps
p=$(at bar "button:^Maximise$"); $VP move $p click
waitfor "d['edgesAttached']" 3 && result pointer-maximize-button-fills PASS || result pointer-maximize-button-fills FAIL "$(q "['edgesAttached']") at $p"
p=$(at bar "button:^Maximise$"); $VP move $p click
waitfor "not d['edgesAttached']" 3

# the dock: a click on a running app's tile focuses it, a middle-click opens another
# window of a pinned app, a right-click opens the tile's menu
p=$(at dock "button:^ptr-test")
$VP move $p click
waitfor "d['focusedTitle'] is not None" 3 && [ "$(niri msg -j focused-window | python3 -c "import json,sys; print((json.load(sys.stdin) or {}).get('app_id'))")" = ptr-test ] \
    && result pointer-dock-click-focuses PASS || result pointer-dock-click-focuses FAIL "at $p: $(niri msg -j focused-window | head -c 200)"
before=$(wins foot)
p=$(at dock "button:^Foot")
$VP move $p click middle
_n=0; until [ "$(wins foot)" -gt "$before" ] || [ $_n -ge 24 ]; do sleep 0.25; _n=$((_n+1)); done
[ "$(wins foot)" -gt "$before" ] && result pointer-dock-middle-click-new-window PASS || result pointer-dock-middle-click-new-window FAIL "at $p: foot $before -> $(wins foot)"
p=$(at dock "button:^ptr-test")
$VP move $p click right; sleep 0.8
timeout 20 python3 "$A11Y" find "menu item:" >/dev/null 2>&1 && result pointer-dock-right-click-menu PASS || result pointer-dock-right-click-menu FAIL "at $p"
$VP move 960 400 click; sleep 0.5

# the rail: the wheel steps through the workspaces in use - so a second one gets a window
foot --app-id=ptr-two sh -c 'sleep 300' >/dev/null 2>&1 &
TPID_=$!
_n=0; until [ "$(wins ptr-two)" = 1 ] || [ $_n -ge 20 ]; do sleep 0.25; _n=$((_n+1)); done
niri msg action move-window-to-workspace-down; sleep 0.3; niri msg action focus-workspace-up; sleep 0.8
ws0=$(q "['focusedWorkspace']")
p=$(at rail "button:^Workspace 1")
$VP move $p wheel 1; sleep 0.6
waitfor "d['focusedWorkspace'] != $ws0" 3 && result pointer-rail-wheel-switches PASS "$(q "['focusedWorkspace']")" || result pointer-rail-wheel-switches FAIL "at $p: still $ws0"
$VP move $p wheel -1; sleep 0.6
waitfor "d['focusedWorkspace'] == $ws0" 3 && result pointer-rail-wheel-back PASS || result pointer-rail-wheel-back FAIL "$(q "['focusedWorkspace']")"

kill $PPID_ $TPID_ 2>/dev/null
niri msg -j windows | python3 -c "import json,sys; [print(w['id']) for w in json.load(sys.stdin) if w['app_id'] == 'foot']" | while read -r id; do niri msg action close-window --id "$id"; done
$VP move 960 540
settings '{}'
fi
