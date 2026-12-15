#!/bin/bash
# Build shani-shell as an architecture-independent .deb, mirroring the
# package() step of shani-pkgbuilds/shani-shell/PKGBUILD exactly.
set -euo pipefail

ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd -P)
OUT=${1:-$ROOT/dist}
VER=0.1.0-66
STAGE=$(mktemp -d /tmp/opencode/shani-shell-deb.XXXXXX)
trap 'rm -rf -- "$STAGE"' EXIT

install -d "$STAGE/DEBIAN" "$STAGE/etc/xdg/quickshell"
cp "$ROOT/packaging/ubuntu/control" "$STAGE/DEBIAN/control"
cat > "$STAGE/DEBIAN/conffiles" <<'EOF'
/etc/pam.d/shani-lock
/etc/pam.d/shani-lock-biometric
EOF

# Quickshell searches every XDG config dir; ~/.config still overrides /etc/xdg.
cp -r "$ROOT/shani" "$STAGE/etc/xdg/quickshell/shani"
# greeter/setup symlink Common into shani/; copy the link target so neither
# config depends on the shell's directory layout (as the PKGBUILD does).
cp -rL "$ROOT/greeter" "$STAGE/etc/xdg/quickshell/shani-greeter"
cp -rL "$ROOT/setup" "$STAGE/etc/xdg/quickshell/shani-setup"
find "$STAGE/etc/xdg/quickshell" -type d -exec chmod 755 {} +
find "$STAGE/etc/xdg/quickshell" -type f -exec chmod 644 {} +

install -Dm644 "$ROOT/data/pam.d/shani-lock" "$STAGE/etc/pam.d/shani-lock"
install -Dm644 "$ROOT/data/pam.d/shani-lock-biometric" "$STAGE/etc/pam.d/shani-lock-biometric"
for art in dark night light; do
    install -Dm644 "$ROOT/assets/shani-$art.jpg" \
        "$STAGE/usr/share/backgrounds/shani/shani-$art.jpg"
done

install -d "$STAGE/usr/lib/shani-shell"
install -m755 -t "$STAGE/usr/lib/shani-shell" "$ROOT"/bridge/*.py
install -Dm644 "$ROOT/data/chrono-phone/50-shell.conf" \
    "$STAGE/usr/lib/chrono-services/phone.conf.d/50-shell.conf"
ln -s ../chrono-services/phone "$STAGE/usr/lib/shani-shell/phone"

install -Dm644 "$ROOT/data/whats-new.md" "$STAGE/usr/share/shani/whats-new.md"
install -Dm644 "$ROOT/data/portal/shani.portal" \
    "$STAGE/usr/share/xdg-desktop-portal/portals/shani.portal"
install -Dm644 "$ROOT/data/portal/org.freedesktop.impl.portal.desktop.shani.service" \
    "$STAGE/usr/share/dbus-1/services/org.freedesktop.impl.portal.desktop.shani.service"

# Renamed launcher avoids a conflict with shani-chronoa's bridge binary.
install -d "$STAGE/usr/lib/systemd/user"
sed 's/shani-chronoa-bridge/shani-shell-chronoa-bridge/g' \
    "$ROOT/data/systemd/shani-chronoa-bridge.service" \
    > "$STAGE/usr/lib/systemd/user/shani-chronoa-bridge.service"
chmod 644 "$STAGE/usr/lib/systemd/user/shani-chronoa-bridge.service"
install -Dm755 /dev/stdin "$STAGE/usr/bin/shani-shell-chronoa-bridge" <<'SH'
#!/bin/sh
exec /usr/bin/python3 /usr/lib/shani-shell/chronoa-bridge.py "$@"
SH

install -Dm755 "$ROOT/bin/shani-doctor.py" "$STAGE/usr/bin/shani-doctor"
install -Dm755 "$ROOT/bin/shani" "$STAGE/usr/bin/shani"
python3 "$ROOT/bin/shani" app --write-desktop "$STAGE/usr/share/applications"

install -Dm644 -t "$STAGE/usr/lib/systemd/user" \
    "$ROOT/data/systemd/shani-shell.service"
install -Dm755 "$ROOT/bridge/appmenu-registrar.py" \
    "$STAGE/usr/lib/shani-shell/appmenu-registrar.py"
cat > "$STAGE/usr/lib/systemd/user/shani-appmenu-registrar.service" <<'UNIT'
[Unit]
Description=Shani app menu registrar (global menu over D-Bus)
After=dbus.socket

[Service]
Type=simple
ExecStart=/usr/bin/python3 /usr/lib/shani-shell/appmenu-registrar.py
Restart=on-failure
RestartSec=2

[Install]
WantedBy=graphical-session.target
UNIT
chmod 644 "$STAGE/usr/lib/systemd/user/shani-appmenu-registrar.service"

mkdir -p "$OUT"
DEB="$OUT/shani-shell_${VER}_all.deb"
dpkg-deb --build --root-owner-group "$STAGE" "$DEB"
dpkg-deb --field "$DEB" Package Version Architecture
echo "built: $DEB"
