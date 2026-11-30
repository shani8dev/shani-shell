# Verify cancellation through the conversation panel's accessible control.
ipc openChronoa
ipc ask "Tidy my desktop"
waitfor "d['chronoaOpen'] and d['approval'] is not None" 8 \
    && result chronoa-panel-approval PASS || result chronoa-panel-approval FAIL "$(q "['approval']")"
shot "chronoa-panel-stop-${SHANI_FORM_FACTOR:-desktop}" 0.2
a11y=${A11Y:-/testbed/lib/a11y_client.py}
if [ "${SHANI_FORM_FACTOR:-}" = phone ]; then
    stopBounds=$(timeout 10 python3 "$a11y" find 'button:^Stop Chronoa$' 2>&1)
    printf '%s\n' "$stopBounds" | python3 -c '
import re, sys
width, height = map(int, sys.argv[1:])
bounds = re.findall(r"@(-?\d+),(-?\d+) (\d+)x(\d+)", sys.stdin.read())
assert any(
    0 <= x and x + w <= width and 0 <= y and y + h <= height and min(w, h) >= 44
    for x, y, w, h in (map(int, box) for box in bounds)
)
' "$SHANI_WIDTH" "$SHANI_SCREEN" && result chronoa-panel-stop-fits-phone PASS \
        || result chronoa-panel-stop-fits-phone FAIL "$stopBounds"
fi
pressed=$(timeout 10 python3 "$a11y" press 'button:^Stop Chronoa$' 2>&1) \
    && result chronoa-panel-stop-accessible PASS || result chronoa-panel-stop-accessible FAIL "$pressed"
waitfor "d['approval'] is None and 'nothing was moved' in d['chronoaReply'] and d['chronoa'] == 'idle'" 8 \
    && result chronoa-panel-clears-approval PASS || result chronoa-panel-clears-approval FAIL "$(q "['chronoa'], d['approval'], d['chronoaReply']")"
ipc closeChronoa
