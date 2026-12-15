#!/bin/bash
# Build the shani companion packages for Ubuntu from the Arch artifacts that
# are already built in ../shani-pkgbuilds. No source code is reimplemented.
set -euo pipefail

HERE=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
CONVERT="$HERE/convert-arch.sh"
OUT=$(cd "$HERE/../.." && pwd -P)/dist

# name|artifact|version|depends|suggests|provides|description
SPECS=(
'jyotish-engine|jyotish-engine/jyotish-engine-0.1.0-1-any.pkg.tar.zst|0.1.0-1|python3||jyotish-engine|Vedic astrology engine: kundali and panchang JSON tools'
'chrono-services|chrono-services/chrono-services-0.1.0-1-any.pkg.tar.zst|0.1.0-1|python3, python3-gi, libglib2.0-bin, pipewire, wireplumber, bluez||chrono-services|Desktop phone, pairing and watch services'
'shani-chronoa-tui|shani-chronoa/shani-chronoa-tui-0.1.0-84-any.pkg.tar.zst|0.1.0-84|python3, python3-gi, libglib2.0-bin|||Chronoa terminal client and shared settings table'
'shani-chronoa-engine|shani-chronoa/shani-chronoa-engine-0.1.0-84-any.pkg.tar.zst|0.1.0-84|shani-chronoa-tui, python3, python3-gi, xdg-utils, libglib2.0-bin, python3-httpx, bc, pipewire, wireplumber, libnotify-bin, upower, bubblewrap, tesseract-ocr, tesseract-ocr-eng, whisper.cpp|python3-symengine, shani-piper-tts, shani-piper-voice||Chronoa local-first assistant engine'
'shani-chronoa-gtk|shani-chronoa/shani-chronoa-gtk-0.1.0-84-any.pkg.tar.zst|0.1.0-84|shani-chronoa-engine, libgtk-4-1, libadwaita-1-0, libgtk4-layer-shell0, python3-gi||shani-chronoa|Chronoa GTK app and overlay'
'shani-link|shani-link/shani-link-0.1.0-13-any.pkg.tar.zst|0.1.0-13|chrono-services, python3, python3-gi, libgtk-4-1, libadwaita-1-0|||Shani phone line, phone and watch client'
'shani-backup|shani-backup/shani-backup-0.0.1-11-x86_64.pkg.tar.zst|0.0.1-11|btrfs-progs, acl, restic, libsecret-1-0, libgtk-4-1, libadwaita-1-0, python3, python3-gi|||Backup utility with Btrfs snapshots and restic'
)

for spec in "${SPECS[@]}"; do
    IFS='|' read -r name artifact version depends suggests provides description <<< "$spec"
    "$CONVERT" "$artifact" "$name" "$version" "$OUT" \
        "$depends" "$suggests" "$provides" "$description"
done

echo "=== packages ==="
ls -lh "$OUT"/*.deb
