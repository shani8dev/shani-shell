# sourced by dev/shell-test.sh (or alone: sh dev/check.sh shell=dock)
# ---- the dock, the top bar and the left rail, as a person meets them ------------
# The bar stays. The dock and the left rail stay unless a window really touches
# them, and the pointer resting at their edge brings them back (a real pointer:
# dev/vpointer.py, niri's wlr-virtual-pointer). A maximized window is no reason
# to go: niri keeps it out of the dock's space, and a dock that vanished for it
# looked like a dock that was gone. Beside the state's dockShown (what the dock
# meant to do), niri's own layer list says the surface is there, and each
# situation is photographed.
VP="python3 /work/dev/vpointer.py"
dock_layer() { niri msg -j layers 2>/dev/null | python3 -c "import json,sys
print(sum(1 for l in json.load(sys.stdin) if l.get('namespace') == 'shani-dock'))"; }
sw=$(niri msg -j outputs | python3 -c "import json,sys; print(next(iter(json.load(sys.stdin).values()))['logical']['width'])")
sh_=$(niri msg -j outputs | python3 -c "import json,sys; print(next(iter(json.load(sys.stdin).values()))['logical']['height'])")
$VP move $((sw / 2)) $((sh_ / 2)) 2>/dev/null     # away from the edges: no hover yet

settings '{}'
waitfor "d['dockOn'] and d['dockMode'] == 'smart' and d['barMode'] == 'always'" 5 \
    && result dock-bar-defaults PASS || result dock-bar-defaults FAIL "$(q "['dockOn'], d['dockMode'], d['barMode']")"
[ "$(dock_layer)" -ge 1 ] && result dock-layer-exists PASS || result dock-layer-exists FAIL "$(niri msg layers 2>&1 | head -20 | tr '\n' ';')"
waitfor "d['dockShown'] and d['barShown']" 3 && result dock-shown-on-empty-desktop PASS || result dock-shown-on-empty-desktop FAIL "$(q "['dockShown'], d['barShown']")"
shot dock-01-empty-desktop 0.6

# one ordinary app window, tiled: the dock and bar stay
foot --app-id=dock-test sh -c 'sleep 300' >/dev/null 2>&1 &
DPID=$!
_n=0; until niri msg -j windows | grep -q '"dock-test"' || [ $_n -ge 20 ]; do sleep 0.25; _n=$((_n+1)); done
did=$(niri msg -j windows | python3 -c "import json,sys; print(next(w['id'] for w in json.load(sys.stdin) if w['app_id'] == 'dock-test'))")
sleep 0.8
waitfor "d['dockShown'] and d['barShown']" 3 && result dock-stays-beside-a-window PASS || result dock-stays-beside-a-window FAIL "$(q "['dockShown'], d['barShown']")"
shot dock-02-one-window 0.6

# maximized (to the edges, as the bar's button, a title double-click, the Ring and
# Super+F do): the window reaches the screen's left, right and bottom edges; the
# bar attaches to the top; the rail and dock wait at their edges, and the pointer
# brings them back over the window - which is not pushed about meanwhile
niri msg action focus-window --id "$did"; niri msg action maximize-window-to-edges; sleep 1.5
waitfor "d['edgesAttached'] and d['barShown'] and not d['dockShown'] and not d['railShown']" 4 && result maximized-rail-dock-wait-at-edges PASS \
    || result maximized-rail-dock-wait-at-edges FAIL "$(q "['edgesAttached'], d['barShown'], d['dockShown'], d['railShown']")"
sleep 0.6
tile() { niri msg -j windows | python3 -c "import json,sys
w = next(w for w in json.load(sys.stdin) if w['id'] == $did)['layout']['tile_size']; print(int(w[0]), int(w[1]))"; }
t=$(tile); room="$sw $((sh_ - 48))"     # the whole screen below the attached bar
[ "$t" = "$room" ] && result maximized-reaches-the-edges PASS "$t" || result maximized-reaches-the-edges FAIL "window $t, screen below the bar $room"
shot dock-03-maximized 0.6
$VP move $((sw / 2)) $((sh_ - 1)) wait 200 move $((sw / 2 + 2)) $((sh_ - 1))
waitfor "d['dockShown']" 3 && [ "$(tile)" = "$room" ] && result maximized-dock-comes-over-the-window PASS \
    || result maximized-dock-comes-over-the-window FAIL "$(q "['dockShown']") window $(tile)"
shot dock-03b-maximized-dock-revealed 0.4
$VP move 0 $((sh_ / 2)) wait 200 move 0 $((sh_ / 2 + 2))
waitfor "d['railShown']" 3 && [ "$(tile)" = "$room" ] && result maximized-rail-comes-over-the-window PASS \
    || result maximized-rail-comes-over-the-window FAIL "$(q "['railShown']") window $(tile)"
shot dock-03c-maximized-rail-revealed 0.4
$VP move $((sw / 2)) $((sh_ / 2))
waitfor "not d['railShown'] and not d['dockShown']" 3 && result maximized-both-go-again PASS || result maximized-both-go-again FAIL "$(q "['railShown'], d['dockShown']")"
niri msg action maximize-window-to-edges; sleep 0.8
waitfor "not d['edgesAttached'] and d['dockShown'] and d['railShown']" 3 && result unmaximized-all-back PASS || result unmaximized-all-back FAIL "$(q "['edgesAttached'], d['dockShown'], d['railShown']")"

# a window moved over the dock: it steps aside, the bar does not
niri msg action toggle-window-floating --id "$did"; sleep 0.3
niri msg action move-floating-window --id "$did" -y +3000; sleep 0.5
waitfor "not d['dockShown'] and d['barShown']" 3 && result dock-steps-aside-for-a-window-over-it PASS \
    || result dock-steps-aside-for-a-window-over-it FAIL "$(q "['dockShown'], d['barShown']")"
shot dock-04-window-over-it 0.6

# the pointer at the bottom edge brings it back, over that window; leaving lets it go
$VP move $((sw / 2)) $((sh_ - 1)) && sleep 0.2 && $VP move $((sw / 2 + 2)) $((sh_ - 1))
waitfor "d['dockShown']" 3 && result dock-pointer-at-edge-reveals PASS || result dock-pointer-at-edge-reveals FAIL "$(q "['dockShown']")"
shot dock-05-revealed 0.4
$VP move $((sw / 2)) $((sh_ / 3))
waitfor "not d['dockShown']" 3 && result dock-pointer-away-hides-again PASS || result dock-pointer-away-hides-again FAIL "$(q "['dockShown']")"
# passing along the edge far from the dock is not asking for it
$VP move 5 $((sh_ - 1)); sleep 0.6
[ "$(q "['dockShown']")" = False ] && result dock-edge-far-side-ignored PASS || result dock-edge-far-side-ignored FAIL "shown for a pointer in the corner"
$VP move $((sw / 2)) $((sh_ / 2))

# the left rail: the same window pushed against it, then the pointer at the left edge
waitfor "d['railShown']" 2 && result rail-stays-beside-a-window PASS || result rail-stays-beside-a-window FAIL "$(q "['railShown']")"
niri msg action move-floating-window --id "$did" -x 0 -y 0; sleep 0.5     # its left edge against the rail, across the rail's middle
waitfor "not d['railShown'] and d['barShown']" 3 && result rail-steps-aside-for-a-window-over-it PASS \
    || result rail-steps-aside-for-a-window-over-it FAIL "$(q "['railShown']") $(niri msg -j windows | python3 -c "import json,sys; print([w['layout'] for w in json.load(sys.stdin) if w['app_id'] == 'dock-test'])")"
shot dock-06-rail-aside 0.5
$VP move 0 $((sh_ / 2)) && sleep 0.2 && $VP move 0 $((sh_ / 2 + 2))
waitfor "d['railShown']" 3 && result rail-pointer-at-edge-reveals PASS || result rail-pointer-at-edge-reveals FAIL "$(q "['railShown']")"
shot dock-07-rail-revealed 0.4
$VP move $((sw / 2)) $((sh_ / 2))
waitfor "not d['railShown']" 3 && result rail-pointer-away-hides-again PASS || result rail-pointer-away-hides-again FAIL "$(q "['railShown']")"

kill $DPID 2>/dev/null
waitfor "d['dockShown'] and d['railShown']" 3 && result dock-rail-back-when-window-closes PASS || result dock-rail-back-when-window-closes FAIL "$(q "['dockShown'], d['railShown']")"

# too many apps for the screen: every icon shrinks evenly until the dock fits (as
# macOS does); past the smallest size the apps scroll - the wheel and the arrow
# tiles move along them - and nothing is ever cut off
# (the image has 25 apps: the rest are throwaway entries in this session's own data dir)
apps_dir="${XDG_DATA_HOME:-$HOME/.local/share}/applications"; mkdir -p "$apps_dir"
for n in $(seq 1 70); do printf '[Desktop Entry]\nType=Application\nName=Crowd %s\nExec=true\nIcon=application-x-executable\n' "$n" > "$apps_dir/dock-crowd-$n.desktop"; done
sleep 2
seq 1 70 | sed 's/^/dock-crowd-/' > /tmp/dock-many
pins() { python3 -c "import json,sys; print(json.dumps(open('/tmp/dock-many').read().split()[:int(sys.argv[1])]))" "$1"; }
settings "{\"dockVisibility\": \"always\", \"dockPinned\": $(pins 40)}"
waitfor "d['dockFits'] and d['dockInfo'].get('base', 99) < d['dockInfo'].get('wanted', 0) and not d['dockInfo'].get('overflow')" 6 \
    && result dock-crowded-shrinks-to-fit PASS "$(q "['dockInfo']")" || result dock-crowded-shrinks-to-fit FAIL "$(q "['dockFits'], d['dockInfo']")"
shot dock-08-crowded-shrunk 0.5
settings "{\"dockVisibility\": \"always\", \"dockPinned\": $(pins 70)}"
waitfor "d['dockFits'] and d['dockInfo'].get('overflow') and d['dockInfo'].get('first') == 0" 6 \
    && result dock-overflow-scrolls-not-cut PASS "$(q "['dockInfo']")" || result dock-overflow-scrolls-not-cut FAIL "$(q "['dockFits'], d['dockInfo']")"
shot dock-09-overflow 0.5
$VP move $((sw / 2)) $((sh_ - 40)) wait 200 wheel 1 wait 300 wheel 1
waitfor "d['dockInfo'].get('first', 0) == 2" 3 && result dock-wheel-moves-along-the-apps PASS || result dock-wheel-moves-along-the-apps FAIL "$(q "['dockInfo']")"
$VP wheel -1 wait 300 wheel -1 wait 300 wheel -1
waitfor "d['dockInfo'].get('first', 9) == 0" 3 && result dock-wheel-stops-at-the-start PASS || result dock-wheel-stops-at-the-start FAIL "$(q "['dockInfo']")"
shot dock-10-overflow-hovered 0.3
$VP move $((sw / 2)) $((sh_ / 2))
settings '{}'
waitfor "not d['dockInfo'].get('overflow') and d['dockInfo'].get('base') == 48" 6 && result dock-roomy-again PASS || result dock-roomy-again FAIL "$(q "['dockInfo']")"
rm -f "$apps_dir"/dock-crowd-*.desktop

# a bar left on the old "smart" default comes back to stay at sign-in; one chosen
# smart after that (the file has the revision) is the person's and is kept
restart_qs() {    # restart_qs SETTINGS_JSON: written while no shell runs to save over it
    stopshell "$(pgrep -o -x qs)"
    settings "$1"
    QS_ICON_THEME=$QS_ICON_THEME QT_LINUX_ACCESSIBILITY_ALWAYS_ON=1 qs -p /work/shani >>/work/out/logs/qs.log 2>&1 &
    _n=0; until st >/dev/null 2>&1 || [ $_n -ge 300 ]; do sleep 0.05; _n=$((_n+1)); done
}
restart_qs '{"barVisibility": "smart"}'
waitfor "d['barMode'] == 'always'" 10 && result bar-old-smart-default-migrated PASS || result bar-old-smart-default-migrated FAIL "$(q "['barMode']")"
restart_qs '{"barVisibility": "smart", "defaultsRevision": 1}'
sleep 2; [ "$(q "['barMode']")" = smart ] && result bar-chosen-smart-kept PASS || result bar-chosen-smart-kept FAIL "$(q "['barMode']")"
settings '{}'
