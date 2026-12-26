#!/bin/sh
# Fid installer for Linux and macOS.
#
#   curl -fsSL https://fid-lang.org/install.sh | sh
#
# Options (environment variables):
#   FID_VERSION       release tag to install (default: latest GitHub release)
#   FID_INSTALL_DIR   install prefix (default: ~/.local/fid, /usr/local/fid when root)
set -eu

say()  { printf '%s\n' "$*"; }
die()  { printf 'install.sh: %s\n' "$*" >&2; exit 1; }
need() { command -v "$1" >/dev/null 2>&1 || die "need '$1' on PATH"; }

REPO="pledgeandgrow/fid"
BASE="https://github.com/$REPO/releases/download"
API="https://api.github.com/repos/$REPO/releases/latest"

# --- platform -------------------------------------------------------------

os=$(uname -s)
arch=$(uname -m)
case "$os" in
  Linux)  os=linux ;;
  Darwin) os=macos ;;
  *) die "unsupported OS '$os' (Windows: use Fid-Setup-*.exe from the releases page)" ;;
esac
case "$arch" in
  x86_64|amd64) arch=x86_64 ;;
  arm64|aarch64) arch=aarch64 ;;
  *) die "unsupported architecture '$arch'" ;;
esac
TARGET="fid-${arch}-${os}"
ASSET="${TARGET}.tar.gz"

# --- version ---------------------------------------------------------------

if [ -n "${FID_VERSION:-}" ]; then
  TAG="$FID_VERSION"
  case "$TAG" in v*) ;; *) TAG="v$TAG" ;; esac
else
  need curl
  TAG=$(curl -fsSL "$API" | sed -n 's/.*"tag_name": *"\([^"]*\)".*/\1/p' | head -1)
  [ -n "$TAG" ] || die "could not resolve the latest release; set FID_VERSION"
fi
say "Fid $TAG for $TARGET"

# --- download ---------------------------------------------------------------

need curl
need tar
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

BASE_URL="$BASE/$TAG"
curl -fsSL "$BASE_URL/SHA256SUMS" -o "$TMP/SHA256SUMS" \
  || die "no SHA256SUMS at $BASE_URL (is $TAG a release with archives?)"
curl -fsSL "$BASE_URL/$ASSET" -o "$TMP/$ASSET" \
  || die "download failed: $BASE_URL/$ASSET"

# --- verify -----------------------------------------------------------------

if command -v sha256sum >/dev/null 2>&1; then
  HASHER="sha256sum"
elif command -v shasum >/dev/null 2>&1; then
  HASHER="shasum -a 256"
else
  die "need sha256sum or shasum to verify the download"
fi
(
  cd "$TMP"
  # SHA256SUMS lines look like: "<hash>  <name>"
  EXPECTED=$(awk -v a="$ASSET" '$2 == a { print $1 }' SHA256SUMS)
  [ -n "$EXPECTED" ] || die "$ASSET not listed in SHA256SUMS"
  ACTUAL=$($HASHER "$ASSET" | awk '{ print $1 }')
  [ "$EXPECTED" = "$ACTUAL" ] || die "checksum mismatch for $ASSET"
)
say "checksum ok"

# --- install -----------------------------------------------------------------

if [ "$(id -u)" = "0" ]; then
  PREFIX="${FID_INSTALL_DIR:-/usr/local/fid}"
else
  PREFIX="${FID_INSTALL_DIR:-$HOME/.local/fid}"
fi

mkdir -p "$PREFIX"
tar -xzf "$TMP/$ASSET" -C "$PREFIX"
# The archive unpacks bin/fid, stdlib/, runtime/, LICENSE.
[ -x "$PREFIX/bin/fid" ] || die "archive layout unexpected: no bin/fid under $PREFIX"

say "installed to $PREFIX"

# --- PATH --------------------------------------------------------------------

BIN_DIR="$PREFIX/bin"
case ":$PATH:" in
  *":$BIN_DIR:"*) ;;
  *)
    say ""
    say "Add $BIN_DIR to your PATH, e.g.:"
    say "  export PATH=\"$BIN_DIR:\$PATH\""
    ;;
esac

say ""
say "Try it:  fid run hello.fd    (interpret)   fid emit hello.fd -o hello  (native)"
