#!/usr/bin/env bash
# The Linux AppImage: makes dist/StashOfExile2-<version>-x86_64.AppImage and dist/SHA256SUMS-appimage.txt.
#
#   linux/build_appimage.sh               build, smoke-run the AppImage under Xvfb, checksum
#   SMOKE=0 linux/build_appimage.sh       no smoke run
#   PYTHON=python3.12 linux/build_appimage.sh
#
# The app inside is the same PyInstaller build as the tar.gz, made as a folder: PY, VER and PYI_ARGS come from
# build_linux.sh, which stops after them when sourced. appimagetool and the AppImage runtime, both MIT, come from
# tagged releases pinned below, and each file's sha256 is checked before it is used. Never the continuous builds.
# Needs: curl or wget, and for the smoke run xvfb-run or a desktop session.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
# shellcheck source=../build_linux.sh
source ./build_linux.sh

TOOL_TAG=1.9.1
TOOL_URL="https://github.com/AppImage/appimagetool/releases/download/$TOOL_TAG/appimagetool-x86_64.AppImage"
TOOL_SHA=ed4ce84f0d9caff66f50bcca6ff6f35aae54ce8135408b3fa33abfc3cb384eb0
RUNTIME_TAG=20251108
RUNTIME_URL="https://github.com/AppImage/type2-runtime/releases/download/$RUNTIME_TAG/runtime-x86_64"
RUNTIME_SHA=2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d

TOOLS=build/appimage-tools
mkdir -p "$TOOLS"

# fetch URL SHA FILE: download once into build/appimage-tools, then refuse the file unless its sha256 matches
fetch() {
  local url=$1 sum=$2 out=$3
  if [ ! -f "$out" ]; then
    if command -v curl >/dev/null; then curl -fsSL -o "$out.part" "$url"
    elif command -v wget >/dev/null; then wget -q -O "$out.part" "$url"
    else echo "Needs curl or wget to download $url"; exit 1; fi
    mv "$out.part" "$out"
  fi
  if ! echo "$sum  $out" | sha256sum -c --quiet -; then
    echo "$out doesn't match its pinned sha256: delete it and run again, or update the pin"; exit 1
  fi
}
TOOL="$TOOLS/appimagetool-$TOOL_TAG-x86_64.AppImage"
RUNTIME="$TOOLS/runtime-$RUNTIME_TAG-x86_64"
fetch "$TOOL_URL" "$TOOL_SHA" "$TOOL"
fetch "$RUNTIME_URL" "$RUNTIME_SHA" "$RUNTIME"
chmod +x "$TOOL"

"$PY" -m PyInstaller --onedir --distpath dist/onedir --workpath build/onedir "${PYI_ARGS[@]}"

AD=dist/StashOfExile2.AppDir
IMG="StashOfExile2-$VER-x86_64.AppImage"
rm -rf "$AD" "dist/$IMG" dist/SHA256SUMS-appimage.txt
mkdir -p "$AD/usr/lib" "$AD/usr/share/applications" "$AD/usr/share/icons/hicolor/256x256/apps"
cp -a dist/onedir/StashOfExile2 "$AD/usr/lib/StashOfExile2"
cp linux/appimage/AppRun "$AD/AppRun"
chmod +x "$AD/AppRun"
cp linux/appimage/stashofexile2.desktop "$AD/stashofexile2.desktop"
cp linux/appimage/stashofexile2.desktop "$AD/usr/share/applications/"
"$PY" -c "import sys; from PIL import Image; im = Image.open('stashofexile2.ico'); im.size = max(im.info.get('sizes', [im.size])); im.convert('RGBA').resize((256, 256)).save(sys.argv[1])" "$AD/stashofexile2.png"
cp "$AD/stashofexile2.png" "$AD/usr/share/icons/hicolor/256x256/apps/"
ln -sf stashofexile2.png "$AD/.DirIcon"
# The tool itself runs unpacked, so building needs no FUSE
ARCH=x86_64 "$TOOL" --appimage-extract-and-run --no-appstream --runtime-file "$RUNTIME" "$AD" "dist/$IMG"
chmod +x "dist/$IMG"

# smoke HOW...: one --selftest run of the AppImage in a throwaway home folder, its checks on the printed lines
smoke() {
  local how=$1; shift
  local home out
  home=$(mktemp -d)
  local x=()
  [ -n "${DISPLAY:-}" ] || x=(xvfb-run -a -s "-screen 0 1920x1080x24")
  echo "Smoke run, $how: $IMG ${*:+$* }--selftest"
  out=$(HOME="$home" XDG_RUNTIME_DIR="$home" timeout 120 "${x[@]}" "dist/$IMG" "$@" --selftest 2>&1) \
    || { echo "$out"; echo "AppImage smoke run failed, $how"; exit 1; }
  echo "$out" | grep -E "^selftest:" || { echo "$out"; echo "AppImage smoke run: no window, $how"; exit 1; }
  echo "$out" | grep -q "mapped=True" || { echo "AppImage smoke run: the window didn't show, $how"; exit 1; }
  echo "$out" | grep -q "update saves=True, AppImage install=True, update picks StashOfExile2-99.0.0-x86_64.AppImage" \
    || { echo "AppImage smoke run: the updater can't save next to the AppImage or picks the wrong file, $how"; exit 1; }
  rm -rf "$home"
}
if [ "${SMOKE:-1}" = "1" ]; then
  [ -n "${DISPLAY:-}" ] || command -v xvfb-run >/dev/null || { echo "No display and no xvfb-run - install xvfb or run with SMOKE=0"; exit 1; }
  if [ -e /dev/fuse ] && { command -v fusermount3 >/dev/null || command -v fusermount >/dev/null; }; then
    smoke "with FUSE"
  else
    echo "Smoke run with FUSE skipped: this machine has no /dev/fuse or fusermount"
  fi
  smoke "without FUSE" --appimage-extract-and-run
fi

(cd dist && sha256sum "$IMG" > SHA256SUMS-appimage.txt)
echo "Built dist/$IMG, $(du -h "dist/$IMG" | cut -f1)"
cat dist/SHA256SUMS-appimage.txt
