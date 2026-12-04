# sourced by dev/shell-test.sh (or alone: sh dev/check.sh shell=webapps)
# ---- web apps: a site as an app, its own icon, opened by the person's browser ----
# a small site of its own: a page naming its home-screen icon, and that icon
W=/tmp/webapp-site; rm -rf $W; mkdir -p $W
printf '<html><head><link rel="mask-icon" href="/mask.svg"><link rel="apple-touch-icon" sizes="180x180" href="/touch.png"></head><body>site</body></html>' > $W/index.html
python3 -c "import zlib,struct; raw=b''.join(b'\x00'+b'\xff\x80\x00'*8 for _ in range(8)); ch=lambda t,d: struct.pack('>I',len(d))+t+d+struct.pack('>I',zlib.crc32(t+d)&0xffffffff); open('$W/touch.png','wb').write(b'\x89PNG\r\n\x1a\n'+ch(b'IHDR',struct.pack('>IIBBBBB',8,8,8,2,0,0,0))+ch(b'IDAT',zlib.compress(raw))+ch(b'IEND',b''))"
printf '<svg xmlns="http://www.w3.org/2000/svg"/>' > $W/mask.svg
(cd $W && python3 -m http.server 53399 --bind 127.0.0.1 >/dev/null 2>&1 &)
sleep 1
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
settings '{"webApps": [{"name": "Site Test", "title": "Site Test", "url": "http://127.0.0.1:53399/?q=a b&x=%41", "icon": ""}]}'
D="$APPS/shani-webapp-Site_Test.desktop"
i=0; until [ -s "$D" ] || [ $i -ge 40 ]; do sleep 0.25; i=$((i+1)); done
# launched as the launcher and the dock launch it (gio), dry: the argv webapp.py would run
out=$(SHANI_WEBAPP_DRY=1 timeout 10 gio launch "$D" 2>&1)
echo "  launched: $out"
echo "$out" | grep -q '"--app=http://127.0.0.1:53399/?q=a b&x=%41"\|"xdg-open", "http://127.0.0.1:53399/?q=a b&x=%41"' \
    && result webapp-entry-opens-the-address PASS || result webapp-entry-opens-the-address FAIL "$out"
icon=$(sed -n 's/^Icon=//p' "$D")
case "$icon" in */webapps/icons/Site_Test.png) result webapp-uses-the-site-icon PASS ;; *) result webapp-uses-the-site-icon FAIL "Icon=$icon" ;; esac
# the browser it would open: the dev box has none, so the address goes to xdg-open
SHANI_WEBAPP_DRY=1 python3 /work/bridge/webapp.py launch "http://127.0.0.1:53399/" c | grep -q '"argv"' \
    && result webapp-launcher-answers PASS || result webapp-launcher-answers FAIL
# removed: its entry goes too
settings '{"webApps": []}'
i=0; while [ -e "$D" ] && [ $i -lt 40 ]; do sleep 0.25; i=$((i+1)); done
[ ! -e "$D" ] && result webapp-removed-entry-goes PASS || result webapp-removed-entry-goes FAIL
