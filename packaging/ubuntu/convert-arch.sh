#!/bin/bash
# Convert one built Arch package (.pkg.tar.zst) to a Debian package by
# reusing its payload verbatim. Only Arch's manifest files are dropped.
# Usage: convert-arch.sh TARBALL NAME VERSION OUT [DEPENDS] [SUGGESTS] [PROVIDES] [DESCRIPTION]
set -euo pipefail

TARBALL=$1 NAME=$2 VERSION=$3 OUT=$4
DEPENDS=${5:-} SUGGESTS=${6:-} PROVIDES=${7:-}
DESCRIPTION=${8:-$NAME}

PKGS=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd -P)/../shani-pkgbuilds
STAGE=$(mktemp -d /tmp/opencode/shani-deb.XXXXXX)
trap 'rm -rf -- "$STAGE"' EXIT

tar --zstd -xf "$PKGS/$TARBALL" -C "$STAGE"
rm -f "$STAGE"/.PKGINFO "$STAGE"/.MTREE "$STAGE"/.BUILDINFO \
      "$STAGE"/.INSTALL "$STAGE"/.CHANGELOG

install -d "$STAGE/DEBIAN"
{
    printf 'Package: %s\nVersion: %s\nSection: utils\nPriority: optional\n' "$NAME" "$VERSION"
    printf 'Architecture: all\n'
    [ -z "$DEPENDS" ] || printf 'Depends: %s\n' "$DEPENDS"
    [ -z "$SUGGESTS" ] || printf 'Suggests: %s\n' "$SUGGESTS"
    [ -z "$PROVIDES" ] || printf 'Provides: %s\n' "$PROVIDES"
    printf 'Maintainer: Shrinivas Vishnu Kumbhar <shrinivas.v.kumbhar@gmail.com>\n'
    printf 'Description: %s\n' "$DESCRIPTION"
} > "$STAGE/DEBIAN/control"

mkdir -p "$OUT"
DEB="$OUT/${NAME}_${VERSION}_all.deb"
dpkg-deb --build --root-owner-group "$STAGE" "$DEB"
echo "built: $DEB"
