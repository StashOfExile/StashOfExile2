#!/usr/bin/env bash
# The Linux build (preview) - see linux/README.md. Makes dist/StashOfExile2-<version>-linux.tar.gz + dist/SHA256SUMS.
#
#   ./build_linux.sh              build, smoke-run the binary (Xvfb if there's no display), package
#   SMOKE=0 ./build_linux.sh      no smoke run
#   PYTHON=python3.12 ./build_linux.sh
#   APPIMAGE=1 APPIMAGETOOL=/path/to/appimagetool ./build_linux.sh   also dist/StashOfExile2-<version>-x86_64.AppImage
#                                                                    + dist/SHA256SUMS-appimage.txt
#
# Tested setup: Arch + Hyprland (a player builds every release with this script). Run time (not bundled):
#   sudo pacman -S tesseract tesseract-data-eng grim socat xdotool
# Needs: python3 (3.11+) with Tk built with Xft (Debian / Ubuntu: python3-tk). The build tools come from
# linux/requirements-linux.txt: when that Python can't import PyInstaller, the script makes its own .venv-build
# and installs them there, since Arch and other PEP 668 systems refuse pip into the system Python.
# for the smoke run xvfb-run (Debian / Ubuntu: xvfb) or a desktop session. The data files are the same as the Windows
# build's --add-data list (build_uioverhaul.bat / release.yml) plus crafthelper.json.
set -euo pipefail
cd "$(dirname "$0")"
PY=${PYTHON:-python3}
if ! "$PY" -c "import PyInstaller" >/dev/null 2>&1; then
  echo "PyInstaller isn't in $PY: making .venv-build, with the system's Tk"
  "$PY" -m venv --system-site-packages .venv-build
  .venv-build/bin/python -m pip install --quiet -r linux/requirements-linux.txt
  PY=.venv-build/bin/python
fi
VER=$("$PY" -c "import re; print(re.search(r'^APP_VERSION = \"([^\"]+)\"', open('stashofexile2.py').read(), re.M).group(1))")
echo "StashOfExile2 $VER - Linux build with $("$PY" --version)"

"$PY" - <<'EOF'
import sys, tkinter, _tkinter
if tkinter.TkVersion < 8.6:
    sys.exit(f"Tk {tkinter.TkVersion} is too old (8.6 is needed)")
print("Tk", tkinter.TkVersion, "-", _tkinter.__file__)
EOF

for t in tesseract grim socat xdotool; do command -v "$t" >/dev/null || echo "note: $t not found - needed at run time on Hyprland (linux/README.md)"; done

PYI_ARGS=(--noconfirm --clean --name StashOfExile2 --collect-submodules soe2
  --add-data "data/modlists.json:data" --add-data "data/gamedata.json:data" --add-data "data/uniquedata.json:data" --add-data "snapshots:snapshots" --add-data "data/regexdata.json:data"
  --add-data "data/default_rules.json:data" --add-data "data/searchdata.json:data" --add-data "data/anointdata.json:data"
  --add-data "data/cxnames.json:data" --add-data "data/gamedb.json:data" --add-data "data/gamedb_hide.json:data" --add-data "data/atlasmasters.json:data" --add-data "data/moneymakers.json:data" --add-data "data/mapdata.json:data" --add-data "data/bossdata.json:data" --add-data "data/weightdata.json:data" --add-data "data/campaign.json:data"
  --add-data "data/crafthelper.json:data" --add-data "data/tierdata.json:data" --add-data "themes:themes" --add-data "data/atlas_trees:data/atlas_trees" --add-data "data/unique_map_tips.json:data"
  --add-data "stashofexile2.ico:."
  --add-data "soe2/sekhemas.json:soe2" --add-data "soe2/cleanwords.json:soe2" --add-data "soe2/fonts:soe2/fonts" --add-data "soe2/sounds:soe2/sounds" --add-data "linux/fonts.conf:linux"
  --hidden-import PIL._tkinter_finder --hidden-import cv2 --hidden-import mss --hidden-import numpy
  --hidden-import nacl.signing --hidden-import _cffi_backend
  --collect-submodules Xlib --hidden-import pystray._xorg --hidden-import pystray._base
  --exclude-module pystray._win32 --exclude-module pystray._darwin --exclude-module pystray._appindicator
  --exclude-module pystray._gtk --exclude-module gi --exclude-module winrt
  stashofexile2.py)
"$PY" -m PyInstaller --onefile "${PYI_ARGS[@]}"

BIN=dist/StashOfExile2
ls -l "$BIN"

if [ "${SMOKE:-1}" = "1" ]; then
  echo "Smoke run: $BIN --selftest (a throwaway home folder)"
  SMOKE_HOME=$(mktemp -d)
  run() { HOME="$SMOKE_HOME" XDG_RUNTIME_DIR="$SMOKE_HOME" timeout 120 "$@"; }
  if [ -n "${DISPLAY:-}" ]; then
    OUT=$(run "$BIN" --selftest 2>&1) || { echo "$OUT"; echo "Smoke run failed"; exit 1; }
  elif command -v xvfb-run >/dev/null; then
    OUT=$(run xvfb-run -a -s "-screen 0 1920x1080x24" "$BIN" --selftest 2>&1) || { echo "$OUT"; echo "Smoke run failed"; exit 1; }
  else
    echo "No display and no xvfb-run - install xvfb or run with SMOKE=0"; exit 1
  fi
  echo "$OUT" | grep -E "^selftest:" || { echo "$OUT"; echo "Smoke run: no window"; exit 1; }
  echo "$OUT" | grep -q "mapped=True" || { echo "Smoke run: the window didn't show"; exit 1; }
  run "$BIN" --check-linux || true
  rm -rf "$SMOKE_HOME"
fi

if [ "${APPIMAGE:-0}" = "1" ]; then
  # The AppImage: the same app built as a folder, wrapped by appimagetool, MIT. APPIMAGETOOL names the tool's file;
  # the release job downloads a pinned version and checks its sha256 first.
  TOOL=${APPIMAGETOOL:-appimagetool}
  command -v "$TOOL" >/dev/null || [ -x "$TOOL" ] || { echo "APPIMAGE=1 needs appimagetool: set APPIMAGETOOL to its file"; exit 1; }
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
  ARCH=x86_64 "$TOOL" --appimage-extract-and-run --no-appstream "$AD" "dist/$IMG"
  chmod +x "dist/$IMG"
  if [ "${SMOKE:-1}" = "1" ]; then
    echo "Smoke run: $IMG --selftest"
    SMOKE_HOME=$(mktemp -d)
    run() { HOME="$SMOKE_HOME" XDG_RUNTIME_DIR="$SMOKE_HOME" timeout 120 "$@"; }
    X=()
    [ -n "${DISPLAY:-}" ] || X=(xvfb-run -a -s "-screen 0 1920x1080x24")
    # With no FUSE on the machine, the AppImage runs from a folder it unpacks first: the same files, the same check
    OUT=$(run "${X[@]}" "dist/$IMG" --selftest 2>&1) || OUT=$(run "${X[@]}" "dist/$IMG" --appimage-extract-and-run --selftest 2>&1) \
      || { echo "$OUT"; echo "AppImage smoke run failed"; exit 1; }
    echo "$OUT" | grep -E "^selftest:" || { echo "$OUT"; echo "AppImage smoke run: no window"; exit 1; }
    echo "$OUT" | grep -q "mapped=True" || { echo "AppImage smoke run: the window didn't show"; exit 1; }
    echo "$OUT" | grep -q "update saves=True, AppImage install=True, update picks StashOfExile2-99.0.0-x86_64.AppImage" \
      || { echo "AppImage smoke run: the updater can't save next to the AppImage or picks the wrong file"; exit 1; }
    rm -rf "$SMOKE_HOME"
  fi
  (cd dist && sha256sum "$IMG" > SHA256SUMS-appimage.txt)
  echo "Built dist/$IMG ($(du -h "dist/$IMG" | cut -f1))"
  cat dist/SHA256SUMS-appimage.txt
fi

PKG="StashOfExile2-$VER-linux"
rm -rf "dist/$PKG" "dist/$PKG.tar.gz" dist/SHA256SUMS
mkdir -p "dist/$PKG"
cp "$BIN" "dist/$PKG/StashOfExile2"
cp linux/README.md "dist/$PKG/README.md"
cp linux/hyprland.conf linux/hyprland.lua linux/fonts.conf "dist/$PKG/"
cp LICENSE THIRD_PARTY_NOTICES.txt TOS.md "dist/$PKG/"
chmod +x "dist/$PKG/StashOfExile2"
tar -C dist -czf "dist/$PKG.tar.gz" "$PKG"
(cd dist && sha256sum "$PKG.tar.gz" > SHA256SUMS)
echo "Built dist/$PKG.tar.gz ($(du -h "dist/$PKG.tar.gz" | cut -f1))"
cat dist/SHA256SUMS
