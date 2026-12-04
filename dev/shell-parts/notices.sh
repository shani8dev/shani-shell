# sourced by dev/shell-test.sh (or alone: sh dev/check.sh shell=notices)
# ---- small notices: secrets kept out of the clipboard history, a code copied
#      from its message, a crash said by name, sound started again ----
A11Y=${A11Y:-/testbed/lib/a11y_client.py}

# a copy marked secret (a password manager's hint): never in the history
printf 'plain-note-%s' "$$" | wl-copy; sleep 0.8
printf 'hunter2-secret-%s' "$$" | wl-copy --sensitive; sleep 0.8
hist=$(cliphist list 2>/dev/null)
printf '%s' "$hist" | grep -q "plain-note-$$" && ! printf '%s' "$hist" | grep -q "hunter2-secret-$$" \
    && result clipboard-skips-marked-secrets PASS \
    || result clipboard-skips-marked-secrets FAIL "$(printf '%s' "$hist" | head -3 | tr '\n' ' ')"

# a texted one-time code: its card offers to copy it, and the copy is the code
notify-send -a "Messages" "Bank" "Your verification code is 482913. Do not share it."
waitfor "d['popups'] >= 1" 4
press() { timeout 20 python3 "$A11Y" press "$1" >/dev/null 2>&1; }
i=0; until press "button:^Copy the code 482913$" || [ $i -ge 8 ]; do sleep 0.5; i=$((i+1)); done
waitfor "d['notifCodeCopied'] == '482913'" 4 && [ "$(wl-paste --no-newline 2>/dev/null)" = 482913 ] \
    && result notification-copies-its-code PASS \
    || result notification-copies-its-code FAIL "copied '$(q "['notifCodeCopied']")', clipboard '$(wl-paste --no-newline 2>/dev/null)'"
# ...marked sensitive, so the history does not keep it
cliphist list 2>/dev/null | grep -q 482913 && result notification-code-not-kept FAIL "it is in the history" \
    || result notification-code-not-kept PASS
# a message without a code gets no such button
notify-send -a "Messages" "Asha" "Lunch at 1? Call me on 9844444444"
sleep 1.5
press "button:^Copy the code" && result notification-no-code-no-button FAIL "a Copy button on a plain message" \
    || result notification-no-code-no-button PASS
ipc dismissAll 2>/dev/null; ipc closeAll

# a crash of one of this person's apps: told by its name, once
crash() { printf '{"MESSAGE_ID":"fc2e22bc6ee647b6b90729ab34a250b1","COREDUMP_COMM":"%s","COREDUMP_EXE":"/usr/bin/%s","COREDUMP_SIGNAL_NAME":"SIGSEGV","COREDUMP_UID":"%s"}\n' "$1" "$1" "$(id -u)" >> /tmp/fake-coredumps.jsonl; }
n0=$(q "['notifications']")
crash foot
waitfor "d['crashLast'] != ''" 5 && q "['notificationSummaries']" | grep -q "stopped unexpectedly" \
    && result crash-told-by-name PASS "$(q "['crashLast']")" \
    || result crash-told-by-name FAIL "last '$(q "['crashLast']")', $(q "['notificationSummaries']" | head -c 200)"
n1=$(q "['notifications']")
crash foot; crash foot; sleep 2
[ "$(q "['notifications']")" = "$n1" ] && result crash-loop-told-once PASS \
    || result crash-loop-told-once FAIL "$n1 -> $(q "['notifications']") notifications"

# "Fix sound": the sound services started again, and the result said
ipc audioRepair
waitfor "d['audioRepair'] in ('done', 'failed')" 60 && result audio-repair-finishes PASS "$(q "['audioRepair']")" \
    || result audio-repair-finishes FAIL "$(q "['audioRepair']")"
