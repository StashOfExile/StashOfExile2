<div align="center">

<img src="docs/icon.png" width="96" height="96" alt="StashOfExile2 icon">

# StashOfExile2

A free, open-source Windows and Linux companion for **Path of Exile 2**.

[![Latest release](https://img.shields.io/github/v/release/StashOfExile/StashOfExile2?label=latest%20release&color=d9822b&style=flat-square)](https://github.com/StashOfExile/StashOfExile2/releases/latest)
[![Total downloads](https://img.shields.io/github/downloads/StashOfExile/StashOfExile2/total?label=downloads&color=2f6f3e&style=flat-square)](https://github.com/StashOfExile/StashOfExile2/releases)
[![Downloads of the latest release](https://img.shields.io/github/downloads/StashOfExile/StashOfExile2/latest/total?label=latest%20release%20downloads&color=2f6f3e&style=flat-square)](https://github.com/StashOfExile/StashOfExile2/releases/latest)
[![License: AGPL-3.0](https://img.shields.io/badge/license-AGPL--3.0-4b5563?style=flat-square)](LICENSE)
[![Discord](https://img.shields.io/badge/discord-join-5865f2?logo=discord&logoColor=white&style=flat-square)](https://discord.gg/8dwn9kaGNr)
[![Last commit](https://img.shields.io/github/last-commit/StashOfExile/StashOfExile2?color=4b5563&style=flat-square)](https://github.com/StashOfExile/StashOfExile2/commits)
![Active users this week](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fsoe2-board.stashofexile2.workers.dev%2Fusage%2Fcount&query=%24.week&label=active%20users%20this%20week&color=2f6f3e&style=flat-square&cacheSeconds=21600)

</div>

<a id="features"></a>
## Features

**Trade**
- **Price Checks** (Ctrl+D): Regular price checker for single items.
- **Bulk Pricing** (Ctrl+Alt+C): Slow paced bulk price checks for Coins, Tablets, Jewels, and more. Set and forget, let it work in the background while you go on with your life. Come back to full tabs of price checks.
- **Exchange Rates**: Current exchange rates between currencies.
- **Market Insights**: Your most valuable price checks, and the most expensive listings seen while using the app's price checkers.

**Stash**
- **Wealth**: Manually scan your stash daily, or multiple times a day, to track your net worth over time.
- **Regex**: Stash search text, ready to paste.

**League**
- **Map Profit** (CTRL+SHIFT+R): Track your profits per map, based on what's in your inventory.
- **Farming Strategies**: Community built farming strats and their estimated profits.
- **Leaderboards**: Everyone's run times, ranked.
- **Calendar**: Upcoming GGG events, such as Twitch Drops, Races, and more.

**Codex**
- **Game Search**: No more alt-tabbing between website tabs. All the game's data in one place, every patch, compared side by side.
- **Map Library**: Rank every map you run, from S for a great layout for any content down to Avoid for a bad layout. Your ranks feed the community ratings.

**Overlay**
- A session timer, notes, a calculator, price checks, exchange rates and helpers, on the Overlay.
- **Link Catcher**: Web links players post in game chat, saved in one list on your PC, with the newest on the Overlay. <!-- linkcatch-readme -->

**Contents:** [Features](#features) · [Download](#download) · [Built to follow the game's rules](#built-to-follow-the-games-rules) · [Keyboard shortcuts](#keyboard-shortcuts) · [Install](#install) · [About this project](#about-this-project) · [Community](#community)

<a id="download"></a>
## ⬇️ Download

<div align="center">

[![Download for Windows](https://img.shields.io/badge/Download%20for%20Windows-d9822b?style=for-the-badge)](https://github.com/StashOfExile/StashOfExile2/releases/latest)

</div>

- **Linux:** see [linux/](linux/README.md).
- The app can update itself when you turn that on. Each release lists the SHA-256 of every download and a VirusTotal scan of the exe: [docs/INSTALL.md](docs/INSTALL.md).

**Open source, always free.**

- No logins, no passwords, no bullshit.
- There are no tiers, subscriptions or paywalls.
- Turn most features and all data sharing on or off. Helpers show on the Overlay.
- Every line of code is here to read.

<a href="docs/screenshots/dashboard.png"><img src="docs/screenshots/dashboard.png" width="860" alt="The Dashboard"></a><br>
<sub>The Dashboard: prices, your league and what's new. Click a picture for full size.</sub>

<details>
<summary>More screenshots</summary>

| | | |
|---|---|---|
| <a href="docs/screenshots/price-checks.png"><img src="docs/screenshots/price-checks.png" width="260" alt="Price Checks"></a><br><sub>Price Checks: an item's price from the trade site.</sub> | <a href="docs/screenshots/price-check-overlay.png"><img src="docs/screenshots/price-check-overlay.png" width="260" alt="The price check card on the Overlay"></a><br><sub>The price check card on the Overlay.</sub> | <a href="docs/screenshots/wealth.png"><img src="docs/screenshots/wealth.png" width="260" alt="Wealth"></a><br><sub>Wealth: what your stash is worth.</sub> |
| <a href="docs/screenshots/map-profit.png"><img src="docs/screenshots/map-profit.png" width="260" alt="Map Profit"></a><br><sub>Map Profit: what each map earned.</sub> | <a href="docs/screenshots/farming-strategies.png"><img src="docs/screenshots/farming-strategies.png" width="260" alt="Farming Strategies"></a><br><sub>Farming Strategies: shared strats and their profit.</sub> | <a href="docs/screenshots/leaderboards.png"><img src="docs/screenshots/leaderboards.png" width="260" alt="Leaderboards"></a><br><sub>Leaderboards: best times by community name.</sub> |

</details>

*Screenshots use sample data over a real game screen.*

## Built to follow the game's rules

We build the app to follow Grinding Gear Games' rules for third-party tools. We can't promise how GGG treats any tool, so use it at your own risk.

- One key press is one action. Nothing plays the game for you.
- The app reads your screen or clipboard once per key press, and never by itself.
- The app never touches the game's memory or network traffic, and never changes game files. It only reads the game's log, Client.txt.
- Bulk Pricing prices each item you copy with Ctrl+Alt+C; it never presses keys or clicks for you.
- Price Checks use the trade site's own search, the same way other price checkers do. GGG hasn't approved this or any other tool. Searches stay well under the site's limits, and after a 429 the app stops until you search again.

Every read and its trigger: [docs/THIRD_PARTY_POLICY.md](docs/THIRD_PARTY_POLICY.md) and [TOS.md](TOS.md).

## Keyboard shortcuts

Change any key in Settings › Keybinds.

<!-- keys:start -->
| Key | Action | Group |
|---|---|---|
| Ctrl+Shift+Space | Show/Hide App | App |
| Ctrl+D | Price Check | Price Checks |
| Esc | Close Price Check | Price Checks |
| Ctrl+Alt+C | Add to Bulk Pricing | Bulk Pricing |
| Ctrl+Shift+D | Open poe2db | Tools |
| Ctrl+Shift+N | Open poe.ninja | Tools |
| Pause | Pause/Resume Timer | Overlay |
| F6 | Show/Hide Overlay | Overlay |
| Ctrl+Shift+S | Start/Stop Stopwatch | Overlay |
| Ctrl+Shift+R | Read Key | Overlay |
| Ctrl+Alt+N | Mark Run Done | Farming Strategies |
| F5 | Go to Hideout | Chat commands |
<!-- keys:end -->

## Install

1. Download `Setup-StashOfExile2-<version>.exe` from the [latest release](https://github.com/StashOfExile/StashOfExile2/releases/latest).
2. Choose **Full Install** or **Portable**.

To run it without installing, download `Portable-StashOfExile2-<version>.exe`.

For Linux, Windows SmartScreen and checking your download, see [docs/INSTALL.md](docs/INSTALL.md).

<details>
<summary>Privacy</summary>

Community data sharing is off until you turn it on. When it is on, each send carries a random install ID, never your name, character or account. Details: [PRIVACY.md](docs/PRIVACY.md).

</details>

<details>
<summary>Credits and license</summary>

Credits: [CREDITS.md](CREDITS.md). The code is under the [GNU AGPL v3.0](LICENSE). Game data belongs to Grinding Gear Games and isn't covered by this license; sources are in [THIRD_PARTY_NOTICES.txt](THIRD_PARTY_NOTICES.txt).

</details>

## About this project

I'm not a programmer. I've been building and fixing computers since I was a teen, and playing games since the 90s. I'm an ideas person, and Claude, an AI, turned every one of those ideas into code. I won't pretend otherwise.

It started as a proof of concept for bulk price-checking tablets. It worked, and thanks to ADHD it kept growing. Hundreds of hours of testing and tweaking went into making it feel like a real tool and not one more pile of AI slop.

Ideas come from me, from friends and from other projects. Borrowed ideas are credited in [CREDITS.md](CREDITS.md) wherever I have a source. No credit means it was a friend's idea, my own, or I couldn't find where it came from.


This was nothing more than a fun project to make the game easier for myself and my friends. It won't be perfect. Feedback and suggestions are welcome on [Discord](https://discord.gg/8dwn9kaGNr).

## Community

Questions and bug reports: [Discord](https://discord.gg/8dwn9kaGNr). Plans: [ROADMAP.md](ROADMAP.md).

---

This product isn't affiliated with or endorsed by Grinding Gear Games in any way. Path of Exile 2 is a trademark of Grinding Gear Games.
