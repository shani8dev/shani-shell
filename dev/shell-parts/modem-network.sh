# sourced by dev/shell-test.sh (or alone: sh dev/check.sh shell=modem-network)
# ---- the SIM modem's network: generation (2G/3G/4G/5G), network type, PUK, ----
# USSD. dev/fake-modem.py stands in for bridge/modem.py: lines written to
# /tmp/modem-ask reach the shell as the bridge's reports, and what the shell
# asks lands in /tmp/modem-answers. (bridge/modem.py itself is tested against a
# fake ModemManager in tests/test_modem.py.) An nmcli stand-in reports one
# modem, so Settings shows its Mobile data section.
mkdir -p /tmp/fake-bin
cat > /tmp/fake-bin/nmcli <<'NM'
#!/bin/sh
case "$*" in
  *"TYPE,STATE device"*) echo "gsm:connected" ;;
  *"radio wwan"*) echo "enabled" ;;
  *) exit 0 ;;
esac
NM
chmod +x /tmp/fake-bin/nmcli
qpid=$(pgrep -o -x qs)
[ -n "$qpid" ] && stopshell "$qpid"
PATH=/tmp/fake-bin:$PATH QS_ICON_THEME=$QS_ICON_THEME QT_LINUX_ACCESSIBILITY_ALWAYS_ON=1 qs -p /work/shani >>/work/out/logs/qs.log 2>&1 &
retry 30 st >/dev/null 2>&1
waitfor "d.get('settingsLoaded') == True" 15 || true
rm -f /tmp/modem-answers
asked() { grep -qF "$1" /tmp/modem-answers 2>/dev/null; }   # the shell writes compact JSON
MODES='"modes": [{"allowed": 30, "preferred": 16, "label": "5G, 4G, 3G, 2G - prefers 5G"}, {"allowed": 14, "preferred": 8, "label": "4G, 3G, 2G - prefers 4G"}, {"allowed": 8, "preferred": 0, "label": "4G only"}]'
# a PUK-blocked SIM on a 5G network
echo "{\"modem\": {\"path\": \"/m/0\", \"state\": \"locked\", \"locked\": \"sim-puk\", \"operator\": \"Jio\", \"signal\": 63, \"number\": \"\", \"voice\": true, \"messaging\": true, \"tech\": \"5G\", \"generation\": \"5G\", $MODES, \"mode\": {\"allowed\": 30, \"preferred\": 16, \"label\": \"5G, 4G, 3G, 2G - prefers 5G\"}, \"ussd\": true}}" > /tmp/modem-ask
waitfor "d['modemDialog'] == 'pin'" 8 && result modem-puk-asks PASS || result modem-puk-asks FAIL "$(q "d['modemDialog'], d['modem']")"
sleep 0.8; shot modem-puk-dialog 0.3
ipc modemPuk 12345678 4321
retry 5 asked '{"puk":{"puk":"12345678","pin":"4321"}}' && result modem-puk-sent PASS || result modem-puk-sent FAIL "$(cat /tmp/modem-answers 2>/dev/null)"
# unlocked: the card closes, the summary carries the generation
echo "{\"modem\": {\"path\": \"/m/0\", \"state\": \"registered\", \"locked\": \"\", \"operator\": \"Jio\", \"signal\": 63, \"number\": \"\", \"voice\": true, \"messaging\": true, \"tech\": \"5G\", \"generation\": \"5G\", $MODES, \"mode\": {\"allowed\": 30, \"preferred\": 16, \"label\": \"5G, 4G, 3G, 2G - prefers 5G\"}, \"ussd\": true}}" > /tmp/modem-ask
waitfor "d['modemDialog'] == '' and d['modemSummary'] == 'Jio · 5G · 63%'" 8 \
    && result modem-generation-shown PASS || result modem-generation-shown FAIL "$(q "d['modemDialog'], d['modemSummary']")"
# network type: 4G only
ipc modemModes 8 0
retry 5 asked '{"modes":{"allowed":8,"preferred":0}}' && result modem-network-type-sent PASS || result modem-network-type-sent FAIL "$(tail -2 /tmp/modem-answers)"
# USSD: a balance code, the operator's menu, an answer
ipc ussd '*123#'
retry 5 asked '{"ussd":"*123#"}' && result modem-ussd-sent PASS || result modem-ussd-sent FAIL "$(tail -2 /tmp/modem-answers)"
echo '{"ussd": {"state": "user-response", "text": "Balance Rs 42.50. 1 Recharge 2 Offers"}}' > /tmp/modem-ask
waitfor "d['ussdState'] == 'user-response' and d['ussdText'].startswith('Balance')" 8 \
    && result modem-ussd-reply-shown PASS || result modem-ussd-reply-shown FAIL "$(q "d['ussdState'], d['ussdText']")"
ipc settingsAt network "Mobile data"; sleep 1.5; shot modem-settings 0.3
ipc ussdReply 2
retry 5 asked '{"ussd_reply":"2"}' && result modem-ussd-answer-sent PASS || result modem-ussd-answer-sent FAIL "$(tail -2 /tmp/modem-answers)"
ipc closeAll
# leave the session as it was found: the usual nmcli, and a shell without this
# part's PATH - Settings > Network read its lists through the modem stand-in and
# keeps them, so network-zone found no saved network to mark as home
rm -f /tmp/fake-bin/nmcli
qpid=$(pgrep -o -x qs)
[ -n "$qpid" ] && stopshell "$qpid"
QS_ICON_THEME=$QS_ICON_THEME QT_LINUX_ACCESSIBILITY_ALWAYS_ON=1 qs -p /work/shani >>/work/out/logs/qs.log 2>&1 &
retry 30 st >/dev/null 2>&1
waitfor "d.get('settingsLoaded') == True" 15 || true
