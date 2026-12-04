# sourced by dev/shell-test.sh (or alone: sh dev/check.sh shell=tv-cast)
# ---- Play on a TV, and phones playing here --------------------------------------
# Sending: dev/fake-dlna-tv.py is a DLNA TV and dev/fake-chromecast.py a
# Chromecast (mDNS + CASTV2 over TLS), both on loopback that refuses what a real
# renderer refuses and fetches the file it is given; the shell's bridge
# (bridge/tvcast.py) finds it by SSDP and drives it, and while it plays the TV
# is an MPRIS player the media card shows. Receiving: the shell's own receiver
# (bridge/tvreceive.py) is driven by tvcast.py run from outside the shell, as a
# phone's cast button would; what it sends opens in the Media Player once asked.
TVLOG=/tmp/fake-tv.log; rm -f $TVLOG /tmp/firewall-log
python3 /work/dev/fake-dlna-tv.py --ssdp-port 53390 --name "Living room TV" --log $TVLOG >/tmp/fake-tv.out 2>&1 &
FAKE_TV=$!
CASTLOG=/tmp/fake-cast.log; rm -f $CASTLOG
python3 /work/dev/fake-chromecast.py --mdns-port 53392 --name "Bedroom TV" --log $CASTLOG >/tmp/fake-cast.out 2>&1 &
FAKE_CAST=$!
mkdir -p /root/Videos
head -c 300000 /dev/urandom > "/root/Videos/Holiday clip.mp4"
# the bridges read their ports and the stand-in's address when they start:
# restart the shell with them (as bluetooth-menu does for BlueZ)
qpid=$(pgrep -o -x qs)
[ -n "$qpid" ] && stopshell "$qpid"
SHANI_TVCAST_SSDP=127.0.0.1:53390 SHANI_TVCAST_MDNS=127.0.0.1:53392 SHANI_TVRECEIVE_SSDP=127.0.0.1:53391 \
QS_ICON_THEME=$QS_ICON_THEME QT_LINUX_ACCESSIBILITY_ALWAYS_ON=1 qs -p /work/shani >>/work/out/logs/qs.log 2>&1 &
retry 30 st >/dev/null 2>&1
waitfor "d.get('settingsLoaded') == True" 15 || true

# ---- sending -------------------------------------------------------------------
# Share offers Play on a TV for a video, not for a text file
ipc share "/root/Videos/Holiday clip.mp4"
waitfor "'Play on a TV' in d['shareTargets']" 5 \
    && result tv-share-offers-video PASS || result tv-share-offers-video FAIL "$(qq "d['shareTargets']")"
ipc dismissAll
ipc share /etc/hostname
waitfor "len(d['shareTargets']) > 0 and 'Play on a TV' not in d['shareTargets']" 5 \
    && result tv-share-not-for-text PASS || result tv-share-not-for-text FAIL "$(qq "d['shareTargets']")"
ipc dismissAll
ipc tvPick "/root/Videos/Holiday clip.mp4"
waitfor "'Living room TV' in d['tvRenderers'] and 'Bedroom TV' in d['tvRenderers']" 12 \
    && result tv-picker-finds-dlna-and-chromecast PASS || result tv-picker-finds-dlna-and-chromecast FAIL "$(qq "d['tvRenderers'], d['tvError'], d['tvScanning']")"
grep -q -- '--add-port=53319/tcp --add-port=53319/udp' /tmp/firewall-log \
    && result tv-port-opened-while-casting PASS || result tv-port-opened-while-casting FAIL "$(cat /tmp/firewall-log 2>/dev/null | tail -3)"
sleep 0.5; shot tv-picker 0.3
ipc tvPlayOn "Living room TV"
waitfor "d['tvNow']['status'] == 'playing' and d['tvNow']['title'] == 'Holiday clip'" 12 \
    && result tv-plays-the-file PASS || result tv-plays-the-file FAIL "$(qq "d['tvNow'], d['tvError']") $(tail -2 $TVLOG)"
# the TV fetched the file itself: its first bytes, by range
python3 - "/root/Videos/Holiday clip.mp4" $TVLOG <<'PY' && result tv-fetched-the-real-bytes PASS || result tv-fetched-the-real-bytes FAIL "$(grep SetAV $TVLOG | head -1)"
import json, sys
clip, log = sys.argv[1], sys.argv[2]
a = next(json.loads(l) for l in open(log) if '"SetAVTransportURI"' in l)
sys.exit(0 if bytes.fromhex(a["head"]) == open(clip, "rb").read(64) and a["mime"] == "video/mp4" else 1)
PY
# the TV is an MPRIS player: the media card and media keys reach it
waitfor "d['mediaPlayer'].startswith('TV')" 8 \
    && result tv-is-a-media-player PASS || result tv-is-a-media-player FAIL "$(qq "d['mediaPlayer'], d['players']")"
ipc media play-pause
waitfor "d['tvNow']['status'] == 'paused'" 8 \
    && result tv-media-key-pauses PASS || result tv-media-key-pauses FAIL "$(qq "d['tvNow']['status']") $(tail -2 $TVLOG)"
ipc tvControl seek 42
waitfor "d['tvNow']['position'] == 42" 8 \
    && result tv-seek PASS || result tv-seek FAIL "$(qq "d['tvNow']")"
ipc tvControl volume 55
waitfor "d['tvNow']['volume'] == 55" 8 \
    && result tv-volume PASS || result tv-volume FAIL "$(qq "d['tvNow']")"
ipc toggleControlCenter; sleep 1; shot tv-media-card 0.3; ipc dismissAll
ipc tvControl stop 0
waitfor "d['tvNow']['renderer'] == ''" 8 \
    && result tv-stop PASS || result tv-stop FAIL "$(qq "d['tvNow']")"
# the same file on the Chromecast
ipc tvPick "/root/Videos/Holiday clip.mp4"
waitfor "'Bedroom TV' in d['tvRenderers']" 12 >/dev/null
ipc tvPlayOn "Bedroom TV"
waitfor "d['tvNow']['status'] == 'playing' and d['tvNow']['kind'] == 'chromecast'" 15 \
    && result tv-chromecast-plays PASS || result tv-chromecast-plays FAIL "$(qq "d['tvNow'], d['tvError']") $(tail -2 $CASTLOG)"
ipc media play-pause
waitfor "d['tvNow']['status'] == 'paused'" 8 \
    && result tv-chromecast-media-key PASS || result tv-chromecast-media-key FAIL "$(qq "d['tvNow']['status']") $(tail -2 $CASTLOG)"
ipc tvControl stop 0
waitfor "d['tvNow']['renderer'] == ''" 8 \
    && result tv-chromecast-stop PASS || result tv-chromecast-stop FAIL "$(qq "d['tvNow']")"
# TVs that are gone: an error in words, not a hang (the stand-ins stopped)
kill $FAKE_TV $FAKE_CAST 2>/dev/null; wait $FAKE_TV $FAKE_CAST 2>/dev/null
ipc tvPick "/root/Videos/Holiday clip.mp4"
waitfor "d['tvScanning'] == False and d['tvRenderers'] == []" 12 \
    && result tv-none-found-says-so PASS || result tv-none-found-says-so FAIL "$(qq "d['tvRenderers'], d['tvScanning']")"
sleep 0.4; shot tv-picker-none 0.3
ipc dismissAll

# ---- receiving -----------------------------------------------------------------
ipc tvReceive true
waitfor "d['tvReceiveOn'] == True" 10 \
    && result tv-receive-turns-on PASS || result tv-receive-turns-on FAIL "$(qq "d['tvReceiveNote']") $(tail -3 /tmp/firewall-log)"
grep -q -- '--add-port=53320/tcp --add-port=1900/udp' /tmp/firewall-log \
    && result tv-receive-port-opened PASS || result tv-receive-port-opened FAIL "$(tail -3 /tmp/firewall-log)"
# a "phone": tvcast.py from outside the shell, casting a file it serves itself
head -c 200000 /dev/urandom > /tmp/phone-clip.mp4
rm -f /tmp/phone-in /tmp/phone-out; mkfifo /tmp/phone-in
SHANI_TVCAST_SSDP=127.0.0.1:53391 SHANI_TVCAST_PORT=0 SHANI_TVCAST_MPRIS=0 \
    python3 /work/bridge/tvcast.py serve </tmp/phone-in >/tmp/phone-out 2>&1 &
PHONE=$!
exec 7>/tmp/phone-in
echo '{"op":"discover"}' >&7
retry 10 sh -c 'grep -q "\"renderers\": \[{" /tmp/phone-out'
RID=$(python3 -c 'import json;print(next(json.loads(l) for l in open("/tmp/phone-out") if "renderers" in l)["renderers"][0]["id"])' 2>/dev/null)
echo "{\"op\":\"play\",\"id\":\"$RID\",\"path\":\"/tmp/phone-clip.mp4\"}" >&7
waitfor "d['tvReceivePending'] != '' and 'Play on this computer' in d['notifApps']" 10 \
    && result tv-receive-asks-first PASS || result tv-receive-asks-first FAIL "$(qq "d['tvReceivePending'], d['tvReceiveOn']") $(tail -3 /tmp/phone-out)"
qq "d['playerCurrent']" | grep -q 'phone-clip' \
    && result tv-receive-nothing-before-yes FAIL "it played before the yes" || result tv-receive-nothing-before-yes PASS
ipc tvReceiveAllow true
waitfor "'phone-clip' in d['playerCurrent']" 10 \
    && result tv-receive-plays-in-media-player PASS || result tv-receive-plays-in-media-player FAIL "$(qq "d['playerCurrent'], d['tvReceiveUri']")"
sleep 1.5; shot tv-received 0.3
waitfor "'Play on this computer' not in d['notifApps']" 5 \
    && result tv-receive-ask-dismissed-once-answered PASS || result tv-receive-ask-dismissed-once-answered FAIL "$(qq "d['notifApps']")"
# the phone's pause reaches the player
echo '{"op":"pause"}' >&7
# the phone sees where the player is (the receiver's state, read back by tvcast)
retry 10 sh -c 'grep -q "\"status\": \"\(playing\|paused\)\"" /tmp/phone-out' \
    && result tv-receive-phone-sees-state PASS || result tv-receive-phone-sees-state FAIL "$(tail -2 /tmp/phone-out)"
exec 7>&-
kill $PHONE 2>/dev/null; wait $PHONE 2>/dev/null; rm -f /tmp/phone-in
ipc tvReceive false
waitfor "d['tvReceiveOn'] == False" 8 \
    && result tv-receive-turns-off PASS || result tv-receive-turns-off FAIL "$(qq "d['tvReceiveOn']")"
grep -q -- '--remove-port=53320/tcp --remove-port=1900/udp' /tmp/firewall-log \
    && result tv-receive-port-closed PASS || result tv-receive-port-closed FAIL "$(tail -3 /tmp/firewall-log)"
ipc media stop; ipc dismissAll
