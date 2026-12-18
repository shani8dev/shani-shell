# sourced by dev/shell-test.sh (or alone: sh dev/check.sh shell=rail)
# ---- the left rail's workspaces look like themselves --------------------------
# Each tile shows a small picture of its workspace (Services/WorkspaceShots,
# taken after its windows change, kept when you leave it) with its app's icon;
# hovering a tile shows it bigger beside the rail, with its windows named. A
# window whose app has no icon shows its initial, never the theme's
# magenta-and-black placeholder (AppIcon checks the icon exists).
VP="python3 /work/dev/vpointer.py"
A11Y=${A11Y:-/testbed/lib/a11y_client.py}
settings '{}'
$VP move 960 540
foot --app-id=rail-one sh -c 'sleep 300' >/dev/null 2>&1 &
R1=$!
_n=0; until niri msg -j windows | grep -q '"rail-one"' || [ $_n -ge 20 ]; do sleep 0.25; _n=$((_n+1)); done
waitfor "d['workspaceShots'] >= 1" 5 && result rail-workspace-has-a-picture PASS || result rail-workspace-has-a-picture FAIL "$(q "['workspaceShots']")"
ls -la "${XDG_RUNTIME_DIR:-/tmp}/shani-shell-workspaces/" 2>&1 | tail -3 | sed 's/^/  /'
# a second workspace: the first keeps its picture once left
foot --app-id=rail-two sh -c 'sleep 300' >/dev/null 2>&1 &
R2=$!
_n=0; until niri msg -j windows | grep -q '"rail-two"' || [ $_n -ge 20 ]; do sleep 0.25; _n=$((_n+1)); done
niri msg action move-window-to-workspace-down; sleep 2
waitfor "d['workspaceShots'] >= 2" 5 && result rail-left-workspace-keeps-its-picture PASS || result rail-left-workspace-keeps-its-picture FAIL "$(q "['workspaceShots']")"
shot rail-01-pictures 0.4
# hover the first workspace's tile: the bigger look, with the window named
if [ -f "$A11Y" ]; then
    c=$(timeout 20 python3 "$A11Y" center "button:^Workspace 1" | head -1)
    x=$(echo "$c" | cut -d' ' -f1); y=$(( $(echo "$c" | cut -d' ' -f2) + 56 ))
    $VP move "$x" "$y" wait 150 move "$((x + 1))" "$y"; sleep 1.2
    timeout 20 python3 "$A11Y" find "label:^foot$|text:^foot$" >/dev/null 2>&1 || true
    shot rail-02-hover-preview 0.3
    n=$(niri msg -j layers 2>/dev/null | python3 -c "import json,sys; print(len(json.load(sys.stdin)))")
    $VP move 960 540; sleep 0.6
    n2=$(niri msg -j layers 2>/dev/null | python3 -c "import json,sys; print(len(json.load(sys.stdin)))")
    echo "  layers while hovering: $n, after: $n2"
fi
kill $R1 $R2 2>/dev/null
settings '{}'
