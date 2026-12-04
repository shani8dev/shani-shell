# sourced by dev/shell-test.sh (or alone: sh dev/check.sh shell=bluetooth-menu)
# ---- the sidebar's Bluetooth device menu: rename, trust, block, wake; this ----
# computer's Bluetooth name. chrono-services' fake BlueZ (tests/fake_bluez.py)
# serves the real org.bluez API on the session's system bus, so every change
# goes shell -> BlueZ -> PropertiesChanged -> shell, as on a machine.
HEADSET=AA:00:00:00:00:02; KEYBOARD=AA:00:00:00:00:03
python3 /chrono-services/tests/fake_bluez.py --bus=unix:path=/run/dbus/system_bus_socket \
    --paired="WH-1000XM5,K380 Keyboard" >/tmp/fake-bluez.log 2>&1 &
FAKE_BLUEZ=$!
retry 10 sh -c 'busctl --system status org.bluez >/dev/null 2>&1'
# Quickshell finds BlueZ when it starts, not later: restart the shell now the
# fake owns org.bluez (as contacts-parity does for its bridge)
qpid=$(pgrep -o -x qs)
[ -n "$qpid" ] && stopshell "$qpid"
QS_ICON_THEME=$QS_ICON_THEME QT_LINUX_ACCESSIBILITY_ALWAYS_ON=1 qs -p /work/shani >>/work/out/logs/qs.log 2>&1 &
retry 30 st >/dev/null 2>&1
waitfor "d.get('settingsLoaded') == True" 15 || true
dev() { qq "next((x for x in d['btDevices'] if x.startswith('$1|')), '')"; }
waitfor "any(x.startswith('$HEADSET|WH-1000XM5|PT') for x in d['btDevices'])" 15 \
    && result bt-menu-paired-devices-listed PASS || result bt-menu-paired-devices-listed FAIL "$(qq "d['btDevices']") $(tail -2 /tmp/fake-bluez.log)"
ipc btMenu "$HEADSET"
waitfor "d['btMenuFor'] == '$HEADSET' and d['expanded'] == 'bluetooth'" 5 \
    && result bt-menu-opens PASS || result bt-menu-opens FAIL "$(qq "d['btMenuFor'], d['expanded']")"
sleep 1; shot bt-device-menu 0.3
# rename: the alias BlueZ stores, read back through Quickshell
ipc btDeviceSet "$HEADSET" name "Living room"
waitfor "any(x.startswith('$HEADSET|Living room|') for x in d['btDevices'])" 5 \
    && result bt-menu-rename-device PASS || result bt-menu-rename-device FAIL "$(dev $HEADSET)"
# untrust, then block (blocked drops the connection, as BlueZ does)
ipc btDeviceSet "$HEADSET" trusted false
waitfor "'T' not in next(x for x in d['btDevices'] if x.startswith('$HEADSET|')).split('|')[2]" 5 \
    && result bt-menu-untrust PASS || result bt-menu-untrust FAIL "$(dev $HEADSET)"
ipc btDeviceSet "$HEADSET" blocked true
waitfor "'B' in next(x for x in d['btDevices'] if x.startswith('$HEADSET|')).split('|')[2]" 5 \
    && result bt-menu-block PASS || result bt-menu-block FAIL "$(dev $HEADSET)"
sleep 0.6; shot bt-device-menu-blocked 0.3
ipc btDeviceSet "$HEADSET" blocked false
waitfor "'B' not in next(x for x in d['btDevices'] if x.startswith('$HEADSET|')).split('|')[2]" 5 \
    && result bt-menu-unblock PASS || result bt-menu-unblock FAIL "$(dev $HEADSET)"
# a keyboard may wake the computer
ipc btDeviceSet "$KEYBOARD" wakeAllowed true
waitfor "'W' in next(x for x in d['btDevices'] if x.startswith('$KEYBOARD|')).split('|')[2]" 5 \
    && result bt-menu-keyboard-wake PASS || result bt-menu-keyboard-wake FAIL "$(dev $KEYBOARD)"
# this computer's name: BlueZ's own Alias is the ground truth
ipc btRename "Shani test"
retry 5 sh -c 'busctl --system get-property org.bluez /org/bluez/hci0 org.bluez.Adapter1 Alias | grep -q "\"Shani test\""' \
    && result bt-rename-computer PASS || result bt-rename-computer FAIL "$(busctl --system get-property org.bluez /org/bluez/hci0 org.bluez.Adapter1 Alias 2>&1) $(qq "d['btAdapterError']")"
ipc closeAll
kill $FAKE_BLUEZ 2>/dev/null; wait $FAKE_BLUEZ 2>/dev/null
