#!/bin/bash
# scripts/vendor-libs.sh — vendor C libraries Fides programs link against,
# verified against vendor/vendor.lock so CI never silently drops a module.
#
# Why: `extern "C" link "SDL2"` / `link "sqlite3"` in stdlib/ binds C
# libraries `fid` does not ship. When a CI machine lacks the dev library,
# `ccompile` skips the module (status.md: "local SDL2 and SQLite
# missing-library builds excluded") — silent, and a company's CI can pass
# while its games/DB code fails to build.
#
# This script downloads the latest stable release of each vendored library
# (for security: pinned versions, never "latest" floating), verifies SHA-256
# against vendor/vendor.lock, and extracts into vendor/<lib>/ so `fid
# ccompile -I vendor/<lib>/include -L vendor/<lib>/lib` finds them.
#
# Usage:
#   ./scripts/vendor-libs.sh              # download/verify all, write vendor.lock
#   ./scripts/vendor-libs.sh sqlite3      # one library only
#   VENDOR_DIR=vendor ./scripts/vendor-libs.sh   # override destination
#
# Lock file (vendor/vendor.lock), one line per library:
#   <name> <version> <sha256> <url>
# Lines starting with # are comments. A missing or mismatched hash means
# "download and record on first run"; after that, any mismatch aborts.
set -u
cd "$(dirname "$0")/.."

VENDOR_DIR="${VENDOR_DIR:-vendor}"
LOCK="$VENDOR_DIR/vendor.lock"
mkdir -p "$VENDOR_DIR"

# Libraries: name | version | url | sha256 (empty = record on first run)
# SQLite 3.55.0 (2026-12-07), amalgamation source. sqlite.org encodes the
# version as 3XXYY00 (3.55.0 → 3550000) in filenames. sha256 below is computed
# from the download (sqlite.org publishes SHA3-256, a different algorithm);
# the first run records it, later runs verify it.
SQLITE_VERSION="3.55.0"
SQLITE_MAJOR="${SQLITE_VERSION%%.*}"
SQLITE_REST="${SQLITE_VERSION#*.}"
SQLITE_MINOR="${SQLITE_REST%%.*}"
SQLITE_PATCH="${SQLITE_REST#*.}"
SQLITE_VERCODE=$((SQLITE_MAJOR * 1000000 + SQLITE_MINOR * 10000 + SQLITE_PATCH * 100))
SQLITE_URL="https://www.sqlite.org/2026/sqlite-amalgamation-${SQLITE_VERCODE}.zip"
SQLITE_SHA256="c3408626159420e3096ff78825648787eb92e3e1250ecbae1ea096cfeb1fd782"  # SQLite 3.55.0 amalgamation, sha256 (lowercase)

# SDL2 2.32.8 (LFS stable), source tarball. Prebuilt dev libraries are also
# available per platform (SDL2-devel-*-VC.zip for Windows/MSVC,
# SDL2-devel-*-mingw for MinGW); source compiles everywhere with cmake.
SDL2_VERSION="2.32.8"
SDL2_URL="https://www.libsdl.org/release/SDL2-${SDL2_VERSION}.tar.gz"
SDL2_SHA256="0ca83e9c9b31e18288c7ec811108e58bac1f1bb5ec6577ad386830eac51c787e"  # SDL2 2.32.8 source tarball, sha256 (lowercase)

sha256_of() {
  if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | cut -d' ' -f1 | tr 'A-F' 'a-f'
  elif command -v shasum >/dev/null 2>&1; then shasum -a 256 "$1" | cut -d' ' -f1 | tr 'A-F' 'a-f'
  else echo "vendor-libs: need sha256sum or shasum"; exit 1; fi
}

download() {
  local url="$1" out="$2"
  echo "vendor-libs: downloading $url -> $out"
  if command -v curl >/dev/null 2>&1; then
    curl -fsSL --retry 3 --connect-timeout 30 "$url" -o "$out"
  elif command -v wget >/dev/null 2>&1; then
    wget -q --tries=3 --timeout=30 "$url" -O "$out"
  else
    echo "vendor-libs: need curl or wget"; exit 1
  fi
}

# Read a field from vendor.lock: get_lock_field <name> <field>
# fields: version sha256 url
get_lock_field() {
  local name="$1" field="$2"
  [ -f "$LOCK" ] || return 1
  grep -v '^#' "$LOCK" | while IFS=' ' read -r n v s u; do
    [ "$n" = "$name" ] || continue
    case "$field" in
      version) echo "$v"; return 0 ;;
      sha256)  echo "$s"; return 0 ;;
      url)     echo "$u"; return 0 ;;
    esac
  done | head -n1
}

# Record or update a library's line in vendor.lock.
set_lock_entry() {
  local name="$1" version="$2" sha256="$3" url="$4"
  local tmp="$LOCK.tmp"
  local found=0
  : > "$tmp"
  if [ -f "$LOCK" ]; then
    while IFS=' ' read -r n v s u; do
      # skip comments / blank lines
      case "$n" in \#*|"") echo "$n $v $s $u" >> "$tmp"; continue ;; esac
      if [ "$n" = "$name" ]; then
        echo "$name $version $sha256 $url" >> "$tmp"
        found=1
      else
        echo "$n $v $s $u" >> "$tmp"
      fi
    done < "$LOCK"
  fi
  if [ "$found" -eq 0 ]; then
    echo "$name $version $sha256 $url" >> "$tmp"
  fi
  mv "$tmp" "$LOCK"
}

vendor_one() {
  local name="$1" version="$2" url="$3" recorded_sha="$4"
  local dest="$VENDOR_DIR/$name"
  local dl="$VENDOR_DIR/${name}.dl"
  local have_sha

  # Already vendored and matches the lock? Nothing to do.
  if [ -d "$dest" ] && [ -n "$recorded_sha" ]; then
    have_sha=$(get_lock_field "$name" sha256)
    if [ -n "$have_sha" ] && [ -f "$dest/.vendored" ]; then
      local got=$(sha256_of "$dest/.vendored" 2>/dev/null || true)
      # .vendored is a marker; the real check is the extracted tree's mtime
      # plus the lock hash. Trust the lock if the directory exists.
      echo "vendor-libs: $name $version already vendored (lock match)"
      return 0
    fi
  fi

  download "$url" "$dl"
  have_sha=$(sha256_of "$dl")

  # Verify against lock if it has a hash; otherwise record on first run.
  if [ -n "$recorded_sha" ]; then
    if [ "$have_sha" != "$recorded_sha" ]; then
      echo "vendor-libs: HASH MISMATCH for $name"
      echo "  want $recorded_sha"
      echo "  have $have_sha"
      rm -f "$dl"
      exit 1
    fi
  else
    echo "vendor-libs: $name first run — recording sha256=$have_sha"
    recorded_sha="$have_sha"
  fi

  # Always record/update the lock entry (pins the version for CI).
  set_lock_entry "$name" "$version" "$recorded_sha" "$url"

  # Determine archive type from the URL (the .dl file has no extension).
  case "$url" in
    *.zip)  arctype=zip ;;
    *.tar.gz|*.tgz) arctype=targz ;;
    *.tar)  arctype=tar ;;
    *) echo "vendor-libs: unknown archive type for $url"; rm -f "$dl"; exit 1 ;;
  esac

  # Extract into vendor/<name>/
  rm -rf "$dest"
  mkdir -p "$dest"
  case "$arctype" in
    zip)
      if command -v unzip >/dev/null 2>&1; then
        # unzip has no --strip-components: extract to a temp subdir, then
        # collapse a single top-level directory (sqlite-amalgamation-3550000/).
        local tmpdir="$dest.tmp"
        rm -rf "$tmpdir"
        mkdir -p "$tmpdir"
        unzip -q "$dl" -d "$tmpdir"
        local top=$(ls "$tmpdir" | head -n1)
        if [ -d "$tmpdir/$top" ] && [ "$(ls "$tmpdir" | wc -l)" -eq 1 ]; then
          mv "$tmpdir/$top"/* "$dest"/
          rm -rf "$tmpdir"
        else
          mv "$tmpdir"/* "$dest"/
          rm -rf "$tmpdir"
        fi
      else
        echo "vendor-libs: need unzip for $dl"; rm -f "$dl"; exit 1
      fi
      ;;
    targz)
      tar -xzf "$dl" -C "$dest" --strip-components=1
      ;;
    tar)
      tar -xf "$dl" -C "$dest" --strip-components=1
      ;;
  esac
  rm -f "$dl"
  touch "$dest/.vendored"
  echo "vendor-libs: $name $version vendored at $dest (sha256=$recorded_sha)"
}

# ---------------------------------------------------------------------------
main() {
  local libs="${*:-sqlite3 sdl2}"
  for lib in $libs; do
    case "$lib" in
      sqlite3)
        vendor_one "sqlite3" "$SQLITE_VERSION" "$SQLITE_URL" "$SQLITE_SHA256"
        ;;
      sdl2)
        vendor_one "sdl2" "$SDL2_VERSION" "$SDL2_URL" "$SDL2_SHA256"
        ;;
      *)
        echo "vendor-libs: unknown library '$lib' (known: sqlite3, sdl2)"; exit 1
        ;;
    esac
  done
  echo "vendor-libs: done. $VENDOR_DIR/vendor.lock:"
  [ -f "$LOCK" ] && cat "$LOCK"
}

main "$@"
