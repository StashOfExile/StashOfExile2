# Install and update


Download `Setup-StashOfExile2-<version>.exe` from the [latest release](https://github.com/StashOfExile/StashOfExile2/releases/latest). It asks first:

- **Full Install** - puts it in your Start menu and Windows search, and in Settings › Apps to uninstall. Your settings live in `%APPDATA%\StashOfExile2`
- **Portable** - one folder you pick. Nothing else on your PC changes. A new player's settings live in that folder too; if you already use the app, your settings stay where they are.

Both install for you only, so there's no admin prompt. Both can update themselves; this is off until you turn it on. Game data updates on its own once a day.

The project moved to [github.com/StashOfExile/StashOfExile2](https://github.com/StashOfExile/StashOfExile2). If your 2.x app doesn't offer 3.0, download it once from Releases. Your settings are kept, and the app can update itself from then on.

Each release lists the SHA-256 of every download and a VirusTotal scan of the exe: open the [latest release](https://github.com/StashOfExile/StashOfExile2/releases/latest), then the VirusTotal link under **Check your download**.

## Windows SmartScreen and VirusTotal

**Windows SmartScreen** may say "Windows protected your PC" the first time you run a new version, because the app isn't signed with a paid code-signing certificate and each new version starts with no download history. To run it, press **More info**, then **Run anyway**.

**VirusTotal** usually shows one or two of about 70 engines flagging the exe, with generic names like `W32.Malware`. These are false positives:

- **PyInstaller.** The app is written in Python and packed into one exe with PyInstaller. Some malware uses the same packer, so a few engines flag anything packed with it. VirusTotal's own PyInstaller rule says this alone doesn't mean a file is malicious.
- **The tags** `overlay`, `obfuscated`, `detect-debug-environment` and `calls-wmi` describe how PyInstaller and Python work: the code is stored as a compressed archive at the end of the exe, and Python asks Windows which version it's running on.
- **`checks-user-input`** is the Read Key and the other hotkeys you set. The app waits for your key press, then reads.
- **Cloudflare `workers.dev`** is where Leaderboards, Farming Strategies posts and Community data sharing live. It's an info-level note, not a warning.

To check it yourself:

- Compare the exe's SHA-256 with the one on the release page.
- Read the code. Everything the exe runs is in this repo.
- Build it yourself. Each release has a build kit zip with the exact code for that version; run `build_exe.bat` in it. Or run it from source, below.
- Upload the exe to VirusTotal yourself, or scan it with your own antivirus.

From source (Python 3.12): `py -m pip install requests pystray pillow mss numpy opencv-python-headless` then `py stashofexile2.py`.

## Linux

Every release has a Linux download on the same page: `StashOfExile2-<version>-linux.tar.gz`, with its checksum file `SHA256SUMS-linux.txt`. Same code and same version as the Windows app, built at the same time.

- Tested on Arch + Hyprland. X11 desktops and other Wayland compositors should work too, with limits.
- `tar xzf StashOfExile2-*-linux.tar.gz`, then `./StashOfExile2 --check-linux`: it lists what works on your setup, each with its fix.
- The same third-party rules hold: the screen and clipboard are read only once per key press.
- It updates itself from the same releases. Packages, window rules and known issues: [linux/README.md](../linux/README.md).

