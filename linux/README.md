# StashOfExile2 on Linux

> **GGG ToS rules check - read first.** One key press is one action, only when you press it · nothing acts in the game by itself (helpers only read and show) · never touch the game's memory, code or traffic · the mouse is never moved or clicked for you · it reads Client.txt, the trade site (within its limits) and poe.ninja, and your clipboard or screen only once per key press (the Read Key, a copy key). The same rules hold on Linux - see [TOS.md](../TOS.md).

The Linux build comes with every release, from the same code as the Windows app. **Tested setup: Arch + Hyprland** (Wayland, the game through Steam / Proton as an XWayland window) - a player builds every release there with `build_linux.sh` and plays with it daily. X11 desktops and other Wayland compositors should work too, with the limits below.

## AppImage: one file for most distros

Download `StashOfExile2-<version>-x86_64.AppImage` from the latest release. Check it with `sha256sum -c SHA256SUMS-appimage.txt`, then run `chmod +x StashOfExile2-*.AppImage` and start it.

It runs on Ubuntu 24.04 and newer, Fedora 39 and newer, Debian 13, Arch, openSUSE Tumbleweed and Bazzite. On older systems, use the build from source.

If it says FUSE is missing, start it with `--appimage-extract-and-run`.

You still install these from your package manager: tesseract with English, xdotool and xclip. On Hyprland add grim and socat, on sway grim, on GNOME gnome-screenshot. KDE already has its screen tool.

When updates are on, the app saves the new AppImage over the old one and asks you to restart.

## Arch + Hyprland (tested)

1. Packages:
   ```
   sudo pacman -S tesseract tesseract-data-eng grim socat xdotool ttf-liberation
   ```
   tesseract: OCR for the helpers that read text · grim: the Read Key's screen picture · socat: passes the Hyprland key binds to the app · xdotool: the price check key's copy and chat commands (the game hears XTest keys; `wtype` doesn't reach it) · ttf-liberation: fonts for the app's text.
2. Get the app: `StashOfExile2-<version>-linux.tar.gz` on the [latest release](https://github.com/StashOfExile/StashOfExile2/releases/latest) (`sha256sum -c SHA256SUMS-linux.txt`, then `tar xzf StashOfExile2-*-linux.tar.gz`), or build it: `./build_linux.sh` (makes `dist/StashOfExile2`).
3. Window rules: add `hyprland.lua` (Lua configs) or `hyprland.conf` (classic) from this folder to your config. The app's class is `Stashofexile2`.
4. Run it: `./StashOfExile2`. Then `./StashOfExile2 --check-linux` (or Settings › Advanced › Linux check): the first line should read `Hyprland: IPC ok · N of N pass-through binds in place · socat`.

**Keys:** for every key in Settings › Keybinds (Read Key Ctrl+Shift+R, the price check key, Ctrl+C / Ctrl+Alt+C, chat keys ...) the app adds a pass-through Hyprland bind while it runs - `hyprctl eval 'hl.bind(...)'`, else `hyprctl keyword bindnd`, described `SoE2 <key>`. Your config file is never edited; only missing binds are added. The app checks for them every 20 s over Hyprland's IPC, so a config reload is fine. Mouse-button keys can't be Hyprland binds. Pick keys the game doesn't use.

**Fonts:** the app asks for Windows fonts (Segoe UI, Tahoma, Consolas). Its own `fonts.conf` maps them to Liberation / Noto / DejaVu for this app only (`FONTCONFIG_FILE`; yours wins if set, `SOE2_SYSTEM_FONTS=1` turns it off).

**Data:** `~/.stashofexile2`. Updates: when updates are on, the Linux build checks the releases for the newest `-linux.tar.gz` and saves it next to the app.

## Known issues (Hyprland)

- **Run the game windowed** (the compositor can still make it fill the screen). In fullscreen and windowed fullscreen the game holds the mouse. The Overlay still answers your click, and the game gets the same click.
- **To keep those clicks out of the game,** set Wine's `GrabPointer` to `N` for the game, with [protontricks](https://github.com/Matoking/protontricks): `protontricks -c 'wine reg add "HKCU\Software\Wine\X11 Driver" /v GrabPointer /d N /f' 2694490`, then start the game again. The mouse can then leave the game on a second screen. To undo it, run the same line with `Y`. Checked in Proton 10's code and reported by a player, not tested by us in the game.
- **Copying from a Wayland app:** XWayland hands the Wayland clipboard to X11 apps when an X11 window gets focus, so the app sees it once you click it. Copies made in the game are seen immediately.
- The app's hotkeys reach the game too (pass-through) - Windows can keep them; Linux can't.
- Locked overlays let clicks through to the game, on X11 and through XWayland. The see-through styles still show with a box.
- Tags can be left out of screenshots and streams only on Windows.
- Tesseract reads small game text a little less reliably than Windows' reader.

## KDE Plasma on Wayland

Works with XWayland, which Plasma runs by default.

- **Keys:** heard while the game runs through XWayland. If a key does nothing, bind it in System Settings › Keyboard › Shortcuts › Add Command to `StashOfExile2 --key "Ctrl+Shift+R"`, one shortcut per key. Run from source, the command is Python with the app's script instead: `StashOfExile2 --check-linux` shows the exact line for your PC.
- **Screen picture:** `spectacle`, which comes with Plasma. Display scaling such as 125% is handled.
- **Clicks on the Overlay in fullscreen:** see Run the game windowed, above.
- `StashOfExile2 --check-linux` says what works on your PC and how to fix the rest.

## Other desktops (secondary)

| | X11 (GNOME on Xorg, Plasma X11, Xfce ...) | Other Wayland (GNOME, KDE, sway) |
|---|---|---|
| Keys | heard by the app (X11 RECORD) | heard while the game (XWayland) is in front; else bind a desktop shortcut to `StashOfExile2 --key "Ctrl+Shift+R"` |
| Game in front | the window manager's hints | the same, through XWayland |
| Screen picture | built in | `grim` (sway), `spectacle` (KDE), `gnome-screenshot` (GNOME, may ask once); `SOE2_CAPTURE=...` picks one |
| Clipboard / keys out | `xclip`, `xdotool` | `xclip` (XWayland), `xdotool` (XWayland) or `ydotool` |

Debian / Ubuntu: `sudo apt install tesseract-ocr xclip xdotool socat` · Fedora: `sudo dnf install tesseract tesseract-langpack-eng xclip xdotool socat`. Tray icon: only with a system tray (GNOME needs the AppIndicator extension).

## Client.txt (Steam / Proton)

The app finds Client.txt in every Steam library listed in `libraryfolders.vdf`: `~/.local/share/Steam/...`, `~/.steam/steam/...`, Flatpak `~/.var/app/com.valvesoftware.Steam/.local/share/Steam/...`, then `steamapps/common/Path of Exile 2/logs/Client.txt`; also Wine / Lutris prefixes. Elsewhere: Settings › Advanced › Game log › Change….

## Report a bug

A GitHub [issue](https://github.com/StashOfExile/StashOfExile2/issues) titled `[Linux] ...` with the output of `./StashOfExile2 --check-linux`, your distro, compositor and what happened. Settings › Advanced › Problems › Report a bug can add the app's log (code locations only).

## Run from source

```
sudo pacman -S python tk tesseract tesseract-data-eng grim socat xdotool ttf-liberation
python -m venv .venv && . .venv/bin/activate
pip install -r linux/requirements-linux.txt
python stashofexile2.py
```
OCR check without the game: `python -c "from soe2 import remnant; print(remnant.selftest())"` prints `Orb of Alchemy x3`.
