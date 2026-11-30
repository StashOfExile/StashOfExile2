# Privacy

Stash of Exile 2 runs on your PC. This page says what it sends, to whom and when. Nothing it sends is sold or used for ads.

## What the app contacts
- **GGG's trade site** (pathofexile.com), when you price an item, check a strat's cost or read an Expedition reward: the search, made of the item's mods, base and league. No account, no login.
- **poe.ninja**, for prices on Exchange Rates, Wealth and the overlay: through the StashOfExile2 community server's copy, or directly when that copy doesn't answer.
- **GitHub**, once a day for game data, at start-up for the update check, and when you install an update.
- **Item pictures**, from GGG's image server and RePoE's game art on GitHub, the first time a picture is shown.
- **The StashOfExile2 community server** on Cloudflare, run by the app's developer. With no box ticked the app only downloads shared prices, Mod Book ratings, map ranks, events and patch notes from it. The server counts downloads per day by list and app version, nothing about who.

Every server sees your IP address, as any website does. The community server keeps a scrambled (hashed) copy of your IP address for one day to limit abuse, then deletes it.

## What you can turn on
Each switch is off until you tick it, in Setup or in Settings › Privacy & community. Untick a box and the app stops sending it immediately, including anything waiting to be sent.

- **Community data sharing.** About once an hour it sends the community server the prices your searches find on the trade site, your Mod Book ratings, your map ranks, campaign zones the built-in guide doesn't have yet, and mod lines the app couldn't read. Each send carries a random install ID, made on your PC. It never sends your name, character or account, your wealth, or your items or stash. You get updated prices and map ranks whether or not you share.
- **Leaderboard times.** With Community data sharing on and a community name, your best map, boss, trial and act times, with your class, level, deaths and league, and the day but not the time, show under your community name.
- **Strats you post** on Farming Strategies are public under your community name, with any picture you add. Check a picture before you post it: it shows whatever was on your screen.
- **Count me as a user.** While the app runs, it sends this PC's random ID every 10 minutes, so the Dashboard can show how many people use the app. It is the same ID each time, and a different ID from the install ID above. The server keeps it hashed with the time it was last seen, and deletes it after 30 days without a ping. It never sends your name, character or account.
- **Help improve Stash of Exile.** When something breaks, it sends an error report: where in the app, the type of error, how often, your app version, Windows or Linux, and the random install ID. For a trade site error it also sends the site's short error message, only when it is one of the site's fixed messages, like "Unknown stat provided", with the code of the stat it didn't know. Error reports never include your name, character or account, your items, or your chat messages. The server forgets which install sent an error after 30 days.
- **Report a bug and Suggest a feature** send only what you write and choose to add, after you see every word. They become public GitHub issues.

## Logs on your PC
`app_log.txt` and `crash_report.txt` stay on your PC. They leave out your account name, character names and folder paths. A bug report can add your screen setup: screen size, scaling, HDR and the game window's mode, from Windows, never from the game.

## Leave and delete my data
Settings › Privacy & community › Leave and delete my data, with or without a community account. One "Are you sure?" shows what will happen. It can't be undone.
- Deleted: your Count me ID, and the error reports only your install sent. An error report other installs sent too keeps their count, without your install.
- Kept, with your install's random ID removed so they can no longer be linked to you: your prices, Mod Book ratings, map ranks, campaign zones and unread mod lines.
- With a community account: your name and leaderboard times are deleted, and you are signed out. Your strats, their pictures and your suggestions stay, shown as "Former member". Your votes and reviews on strats stay without your name.
- With "Also delete everything I posted" ticked: your strats, pictures and suggestions are deleted too, with your votes and reviews on strats.

After Leave, this PC makes new IDs, so nothing it sends later links back to you.
