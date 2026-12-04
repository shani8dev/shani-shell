# sourced by dev/shell-test.sh (or alone: sh dev/check.sh shell=downloads)
# ---- Downloads, video pages in the Media Player, torrents played as they come ----
# A local web server (dev/fake-web.py: Range requests, a slow path, video
# "pages"), the yt-dlp stand-in (dev/fake-yt-dlp.py) and a real libtorrent
# seeder (dev/fake-seeder.py) on loopback. The shell's own bridges do the work:
# bridge/fetch.py (aria2c for files, yt-dlp for pages) and
# bridge/torrent_stream.py. The proof is what lands on disk and what the Media
# Player is actually playing.
W=/tmp/fake-web; rm -rf $W /tmp/fake-web.log; mkdir -p $W
ffmpeg -loglevel error -f lavfi -i testsrc=size=320x240:rate=10 -f lavfi -i sine=frequency=440 -t 6 \
    -pix_fmt yuv420p -c:v libx264 -c:a aac -movflags +faststart -y "$W/clip.mp4" 2>/dev/null
head -c 2000000 /dev/urandom > "$W/big.bin"
python3 /work/dev/fake-web.py $W --log /tmp/fake-web.log >/tmp/fake-web.out 2>&1 &
FAKE_WEB=$!
retry 20 sh -c 'grep -q port /tmp/fake-web.out'
WP=$(python3 -c 'import json; print(json.load(open("/tmp/fake-web.out"))["port"])')
WEB=http://127.0.0.1:$WP
# the seeded torrent: the same clip, rate-limited so it plays before it is all here
# (40 s at 1.2 Mbit/s: ~6 MB - the player gets it after an eighth)
mkdir -p /tmp/seed
# (noise, or the encoder squeezes a test pattern to almost nothing)
ffmpeg -loglevel error -f lavfi -i "testsrc=size=640x480:rate=25,noise=alls=30:allf=t" -f lavfi -i sine=frequency=330 -t 40 \
    -pix_fmt yuv420p -c:v libx264 -b:v 1200k -maxrate 1500k -bufsize 3000k -c:a aac -y "/tmp/seed/Torrent clip.mp4" 2>/dev/null
python3 /work/dev/fake-seeder.py "/tmp/seed/Torrent clip.mp4" --rate 600 >/tmp/fake-seeder.out 2>/tmp/fake-seeder.err &
SEEDER=$!
retry 30 sh -c 'grep -q magnet /tmp/fake-seeder.out'
SEED_PORT=$(python3 -c 'import json; print(json.load(open("/tmp/fake-seeder.out"))["port"])')
TORRENT=$(python3 -c 'import json; print(json.load(open("/tmp/fake-seeder.out"))["torrent"])')
# the bridges read the stand-ins' places when they start: restart the shell with them
qpid=$(pgrep -o -x qs)
[ -n "$qpid" ] && stopshell "$qpid"
SHANI_YTDLP="python3 /work/dev/fake-yt-dlp.py" FAKE_YTDLP_MEDIA="$WEB/clip.mp4" FAKE_YTDLP_TITLE="Test clip" \
SHANI_TORRENT_PEERS="127.0.0.1:$SEED_PORT" \
QS_ICON_THEME=$QS_ICON_THEME QT_LINUX_ACCESSIBILITY_ALWAYS_ON=1 qs -p /work/shani >>/work/out/logs/qs.log 2>&1 &
retry 30 st >/dev/null 2>&1
waitfor "d.get('settingsLoaded') == True" 15 || true
DL=/root/Downloads; rm -rf "$DL"; mkdir -p "$DL"
same() { python3 -c "import sys; sys.exit(open(sys.argv[1],'rb').read() != open(sys.argv[2],'rb').read())" "$1" "$2" 2>/dev/null; }   # (no cmp in the image)

# ---- Downloads -------------------------------------------------------------------
ipc downloadsOpen
waitfor "d['downloads'] == True" 5 && result downloads-opens PASS || result downloads-opens FAIL
ipc downloadAdd "$WEB/big.bin" false
waitfor "any(i['state'] == 'done' and i['name'] == 'big.bin' for i in d['downloadItems'])" 20 \
    && same "$W/big.bin" "$DL/big.bin" \
    && result downloads-file-arrives-whole PASS || result downloads-file-arrives-whole FAIL "$(qq "d['downloadItems'][:2]") $(ls -la $DL)"
# the same link again: never over the first one
ipc downloadAdd "$WEB/big.bin" false
waitfor "sum(1 for i in d['downloadItems'] if i['state'] == 'done') >= 2" 20 \
    && [ -f "$DL/big (2).bin" ] && same "$W/big.bin" "$DL/big.bin" \
    && result downloads-never-over-a-file PASS || result downloads-never-over-a-file FAIL "$(ls $DL)"
# a missing file: said in words, nothing left on disk
ipc downloadAdd "$WEB/missing.zip" false
waitfor "any(i['state'] == 'failed' and '404' in i['error'] for i in d['downloadItems'])" 15 \
    && [ ! -e "$DL/missing.zip" ] \
    && result downloads-missing-file-says-404 PASS || result downloads-missing-file-says-404 FAIL "$(qq "[i for i in d['downloadItems'] if i['state'] != 'done']")"
# not a web link: refused before anything runs
ipc downloadAdd "file:///etc/passwd" false
waitfor "'Only web links' in d['downloadError']" 4 && result downloads-only-web-links PASS || result downloads-only-web-links FAIL "$(qq "d['downloadError']")"
# pause mid-way, carry on: the file is whole and the second request started past 0
ipc downloadAdd "$WEB/slow/big.bin" false
waitfor "any(i['state'] == 'running' and i['done'] > 0 for i in d['downloadItems'])" 15
SID=$(qq "next(i['id'] for i in d['downloadItems'] if i['state'] == 'running')")
ipc downloadControl "$SID" pause
waitfor "next(i['state'] for i in d['downloadItems'] if i['id'] == '$SID') == 'paused'" 8 \
    && result downloads-pause PASS || result downloads-pause FAIL "$(qq "[i for i in d['downloadItems'] if i['id'] == '$SID']")"
: > /tmp/fake-web.log
ipc downloadControl "$SID" resume
waitfor "next(i['state'] for i in d['downloadItems'] if i['id'] == '$SID') == 'done'" 40 \
    && same "$W/big.bin" "$(qq "next(i['path'] for i in d['downloadItems'] if i['id'] == '$SID')")" \
    && python3 -c "import json,sys; r=[json.loads(l)['range'] for l in open('/tmp/fake-web.log') if '/slow/' in l]; d=[x for x in r if x and x != 'bytes=0-0']; sys.exit(0 if d and all(not x.startswith('bytes=0-') for x in d) else 1)" \
    && result downloads-carries-on-after-pause PASS || result downloads-carries-on-after-pause FAIL "$(cat /tmp/fake-web.log | head -3)"
# a video page: the video (through yt-dlp), and only its sound
ipc downloadAdd "$WEB/watch?v=abc" false
waitfor "any(i['state'] == 'done' and i['path'].endswith('Test clip.mp4') for i in d['downloadItems'])" 20 \
    && same "$W/clip.mp4" "$DL/Test clip.mp4" \
    && result downloads-video-from-a-page PASS || result downloads-video-from-a-page FAIL "$(qq "d['downloadItems'][:1]")"
ipc downloadAdd "$WEB/watch?v=abc" true
waitfor "any(i['state'] == 'done' and i['path'].endswith('Test clip.mp3') for i in d['downloadItems'])" 20 \
    && result downloads-sound-only PASS || result downloads-sound-only FAIL "$(qq "d['downloadItems'][:1]")"
sleep 0.5; shot downloads-list 0.3
ipc dismissAll; ipc downloadsClose

# ---- links in the Media Player -----------------------------------------------------
# a video page plays its stream (yt-dlp reads the page)
ipc mediaOpenLink "$WEB/watch?v=abc"
waitfor "d['mediaFile'] == '$WEB/clip.mp4' and d['mediaPlayerPlaying']" 15 \
    && result media-plays-a-video-page PASS || result media-plays-a-video-page FAIL "$(qq "d['mediaFile'], d['mediaError'], d['mediaResolving']")"
# a page with nothing on it: an error in words, nothing playing from it
ipc mediaOpenLink "$WEB/unsupported/page"
waitfor "d['mediaError'] != '' and not d['mediaResolving']" 15 \
    && result media-page-with-nothing-says-so PASS || result media-page-with-nothing-says-so FAIL "$(qq "d['mediaError']")"
ipc media stop

# ---- a torrent, played while it downloads --------------------------------------------
ipc torrentStream "$TORRENT"
# handed to the player before it is all here, with the peer it comes from shown
waitfor "d['torrentPhase'] == 'playing'" 60
at=$(qq "d['torrentBuffered'], d['torrentPeers'], d['torrentComplete']")
# buffered%, peers, complete - space-separated (no `set --`: this part is sourced)
tb=${at%% *}; tc=${at##* }; tp=${at#* }; tp=${tp%% *}
[ "$tb" -lt 100 ] && [ "$tc" = False ] \
    && result torrent-handed-over-before-it-is-all-here PASS "$at" || result torrent-handed-over-before-it-is-all-here FAIL "$at"
[ "$tp" -ge 1 ] \
    && result torrent-peer-shown PASS || result torrent-peer-shown FAIL "$at"
waitfor "d['mediaFile'].startswith('http://127.0.0.1') and d['mediaPlayerPlaying']" 30 \
    && result torrent-plays-while-downloading PASS "$(qq "d['torrentBuffered']")%" \
    || result torrent-plays-while-downloading FAIL "$(qq "d['torrentPhase'], d['torrentError'], d['mediaFile'], d['mediaError']")"
sleep 1; shot media-torrent 0.3        # the player, with the torrent's line above the seek bar
ipc torrentKeep true
waitfor "d['torrentComplete']" 120 && result torrent-arrives-whole PASS || result torrent-arrives-whole FAIL "$(qq "d['torrentBuffered']")"
ipc torrentStop
waitfor "d['torrentPhase'] == 'idle' and d['torrentKept'] != ''" 20 \
    && same "/tmp/seed/Torrent clip.mp4" "$(qq "d['torrentKept']")" \
    && result torrent-kept-in-videos PASS || result torrent-kept-in-videos FAIL "$(qq "d['torrentPhase'], d['torrentKept']")"
ls -d /root/.cache/shani-torrent-* >/dev/null 2>&1 \
    && result torrent-leaves-no-cache FAIL "$(ls -d /root/.cache/shani-torrent-*)" || result torrent-leaves-no-cache PASS
ipc media stop; ipc dismissAll
kill $FAKE_WEB $SEEDER 2>/dev/null; wait $FAKE_WEB $SEEDER 2>/dev/null
