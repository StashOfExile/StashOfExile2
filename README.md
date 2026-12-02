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
![Installs sharing data](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fsoe2-board.stashofexile2.workers.dev%2Fmods%2Fstats&query=%24.players&label=installs%20sharing%20data&color=2f6f3e&style=flat-square&cacheSeconds=21600)

</div>

## ⬇️ Download

<div align="center">

[![Download for Windows](https://img.shields.io/badge/Download%20for%20Windows-d9822b?style=for-the-badge)](https://github.com/StashOfExile/StashOfExile2/releases/latest)

</div>

- **Linux:** see [linux/](linux/README.md).
- The app can update itself when you turn that on. Each release lists the SHA-256 of every download and a VirusTotal scan of the exe: [docs/INSTALL.md](docs/INSTALL.md).

**Open source, always free.**

- No logins. No account to make, and nothing asks for your Path of Exile password.
- No tiers. Every feature is in the one free build.
- You can read every line before you run it.
- AI-built: Claude writes all the code. The ideas are mine, my friends', and some inspiration from other projects.

![The Dashboard](docs/screenshots/dashboard.png)
*The Dashboard: prices, your league and what's new, at a glance.*

| | |
|---|---|
| ![Price Checks](docs/screenshots/price-checks.png)<br>*Price Checks: an item's price from the trade site.* | ![The price check card over the game](docs/screenshots/price-check-overlay.png)<br>*The price check card, over the game.* |
| ![Wealth](docs/screenshots/wealth.png)<br>*Wealth: what your stash is worth.* | ![Bulk Pricing](docs/screenshots/bulk-pricing.png)<br>*Bulk Pricing: many items priced in one go.* |

<details>
<summary>More screenshots</summary>

| | |
|---|---|
| ![Map Profit](docs/screenshots/map-profit.png)<br>*Map Profit: what each map earned.* | ![Farming Strategies](docs/screenshots/farming-strategies.png)<br>*Farming Strategies: shared strats and their profit.* |
| ![Leaderboards](docs/screenshots/leaderboards.png)<br>*Leaderboards: best times by community name.* | ![Game Search](docs/screenshots/game-search.png)<br>*Game Search: the game's own data, searchable.* |
| ![The Drawer over the game](docs/screenshots/drawer.png)<br>*The Drawer: the app beside the game.* | ![Mod Lab](docs/screenshots/mod-lab.png)<br>*Mod Lab: how much each mod adds to a price.* |

</details>

*Screenshots use sample data over a real game screen.*

## Built to follow the game's rules

We do everything we can to stay within Grinding Gear Games' rules for third-party tools. We can't guarantee how GGG treats any third-party tool, so use it at your own risk.

- One key press is one action. Nothing plays the game for you.
- The app reads your screen or clipboard once per key press, and never by itself.
- The app never touches the game's memory or network traffic, and never changes game files. It only reads the game's log, Client.txt.
- Bulk Pricing prices each item you copy with Ctrl+Alt+C; it never presses keys or clicks for you.
- Price Checks use the trade site's own search, the same way other price checkers do. GGG hasn't approved this or any other tool. Searches stay well under the site's limits, and after a 429 the app stops until you search again.

Every read and its trigger: [docs/THIRD_PARTY_POLICY.md](docs/THIRD_PARTY_POLICY.md) and [TOS.md](TOS.md).

## Features

**Trade**
- Price Checks (**Ctrl+D**)
- Bulk Pricing
- Exchange Rates

**Mods**
- Mod Lab
- Market Insights
- Craft Helper

**Stash**
- Wealth
- Regex

**League**
- League Plan
- Map Profit
- Farming Strategies
- Leaderboards
- Calendar

**Codex**
- Game Search
- Map Library

**Overlay**
- Price Checks, rates, notes and helpers over the game

## Install

1. Download `Setup-StashOfExile2-<version>.exe` from the [latest release](https://github.com/StashOfExile/StashOfExile2/releases/latest).
2. Choose **Full Install** or **Portable**.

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

I'm not a programmer. I've been building and fixing computers since I was a teen, and playing games since the 90s. I'm an ideas person, and AI (Claude) turned every one of those ideas into code. I won't pretend otherwise.

It started as a proof of concept for bulk price-checking tablets. It worked, so it kept growing (thanks, ADHD). Hundreds of hours of testing and tweaking went into making it feel like a real tool and not one more pile of AI slop.

Ideas come from me, from friends, and some from existing projects. Borrowed ideas are credited in [CREDITS.md](CREDITS.md) wherever I have a source. No credit means it was a friend's idea, my own, or I couldn't find where it came from.

It's 100% free and open source. The only cost was my Claude subscription, so nothing is gatekept.

You're in control: most features, and all optional data sharing, can be turned on or off. A few features depend on each other, and the app tells you when that's the case.

This was nothing more than a fun project to make the game easier for myself and my friends. It won't be perfect. Feedback and suggestions are welcome on [Discord](https://discord.gg/8dwn9kaGNr).

## Community

Questions and bug reports: [Discord](https://discord.gg/8dwn9kaGNr). Plans: [ROADMAP.md](ROADMAP.md).

---

This product isn't affiliated with or endorsed by Grinding Gear Games in any way. Path of Exile 2 is a trademark of Grinding Gear Games.
