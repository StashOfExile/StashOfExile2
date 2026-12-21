# Privacy

Last updated: 8 December 2026.

Stash of Exile 2 runs on your PC. This page says what it sends, to whom and when. Nothing it sends is sold or used for ads.

## What the app reads on your PC
- **The game's log file, Client.txt.** It reads it for zone changes, whispers, deaths and run times, which Map Profit, Leaderboards and the helpers use. It never changes the file, and the file never leaves your PC.
- **Link Catcher**, while you have it on: web links from game chat in Client.txt are kept on your PC, the newest 500, each with its time, chat channel and site. Never who posted it. They never leave your PC.

## What the app contacts
- **GGG's trade site** (pathofexile.com), when you price an item: one search per press, made of the item's mods, base and league. No account, no login.
- **poe.ninja**, for prices on Exchange Rates, Wealth, price checks and the overlay: through the StashOfExile2 community server's copy only, never from your PC.
- **GitHub**, once a day for game data, at start-up for the update check, and when you install an update.
- **Item pictures**, from GGG's image server and RePoE's game art on GitHub, the first time a picture is shown.
- **Link safety check**: before a link you type or open in the app can be opened or posted, the app sends the link's site name, such as maxroll.gg, to Cloudflare's malware-blocking DNS at security.cloudflare-dns.com. Never the full link, your name, character or account. The answer is kept on your PC for a day. The community board checks links posted to it the same way.
- **The StashOfExile2 community server** on Cloudflare, run by the app's developer. With no box ticked the app only downloads shared Mod Book ratings, map ranks, events, patch notes and poe.ninja prices from it. Downloads carry your app version and your league. The server counts downloads per day by list and app version, nothing about who.

The community server gets your IP address with each download and each send. It keeps no copy from downloads. For what you send, it keeps a scrambled (hashed) copy until the day ends (UTC) to limit abuse, and deletes it the next day.

Cloudflare runs the community server and handles every request, your IP address included, under its own privacy policy.

## What you can turn on
Each switch is off until you tick it, in Setup or in Settings › Privacy & community. Untick a box and the app stops sending it immediately, including anything waiting to be sent.

- **Community data sharing.** About once an hour it sends the community server your Mod Book ratings, your map ranks, campaign zones the built-in guide doesn't have yet, and unrecognized mod lines, each with its item's base type, like Gold Ring. If you have a community name, it also sends your best times, with class, level and deaths, shown under your community name. Each send carries a random install ID, made on your PC. It never sends your account name or your character's name, your wealth, or your items or stash. You get shared ratings and map ranks whether or not you share. Prices from your trade site searches are never sent. From 3.4.0 on, your install also sends a random secret with what it shares; the server keeps the first one scrambled, so only your install can ask it to forget you. For an install that shared only before 3.4.0, the server has no secret to check, so it accepts the first Leave request for that install ID.
- **Leaderboard times.** Your best times show under your community name, with your class, level, deaths and league, and the day but not the time. Leaderboards › Share my times turns them off on their own.
- **Strats you post** on Farming Strategies are public under your community name. A picture you add to a strat stays on your PC and is never posted.
- **Count me as a user.** While the app runs, it sends this PC's random ID every 10 minutes, so the Dashboard can show how many people use the app. It is the same ID each time, and a different ID from the install ID above. The server keeps it hashed with the time it was last seen, and deletes it after 30 days without a ping. It never sends your account name or your character's name.
- **Usage Statistics.** Once a week, it sends which pages you opened and which tools you used that week, how many times each, and your app version. No ID, name, item or setting. The server adds them to that week's totals. To stop floods, it keeps a scrambled form of your internet address for 8 days, then deletes it.
- **Help improve Stash of Exile.** When something breaks, it sends an error report: where in the app, the type of error, how often, your app version, your Windows version or Linux, and the random install ID. For a trade site error it also sends the site's short error message, only when it is one of the site's fixed messages, like "Unknown stat provided", with the code of the stat it didn't know. Error reports never include your account name or your character's name, your items, or your chat messages.
- **Report a Problem**, on Codex pages, sends the community server the page, the item, the line and your note, with your app version. It carries no install ID and no name.
- **Report a Bug and Suggest a Feature or Improvement** copy your report and open our Discord. Nothing is sent until you post it yourself, in a forum anyone in the server can read. A report always has the app version, your Windows or Linux version, your screen class and your league, with your account, character and Windows user names taken out. Ticked boxes add your screen setup or the app's error log. With Include screen configuration ticked, a bug report adds your screens' size, refresh rate, scaling and HDR; the game window's size, which screen it is on and whether it has a title bar or fills the screen; the language Windows uses to read text on your screen; and, if your last Read Key press missed your inventory, when it was and the words the app read there. With Include logs ticked, it adds the last crash, freeze or slow report and the newest app log entries: only where in the app's code each happened and the type of error, never their messages, item text or chat.
- **Older app versions** send reports to public GitHub issues.

## Logs on your PC
`app_log.txt` and `crash_report.txt` stay on your PC unless you add them to a bug report. They leave out your account name, character names and folder paths.

A bug report with Include logs ticked also adds parts of `hang_report.txt` and `slow_report.txt`, as described above.

**Save logs.** Saves one file of the app's logs on your PC, with character and account names, chat and whispers taken out. It sends nothing. You choose whether to attach it to your post.

The app's other logs stay on your PC and are never sent: `error_log.txt`, `update_log.txt`, `verify_log.txt`, `market_log.txt`, `currency_log.txt`, `favours_log.txt`, `remnant_log.txt` and `unpriced_items.txt`. `unmatched_mods.txt` stays on your PC too; with Community data sharing on, its unrecognized mod lines are sent as described above.

## Leave and delete my data
Settings › Privacy & community › Leave and delete my data, with or without a community account. One "Are you sure?" shows what will happen. It can't be undone.
- Deleted: your Count me ID and your error reports. A report other installs also sent keeps their count, without your install.
- Kept, with your install's random ID removed so they can no longer be linked to you: your Mod Book ratings, map ranks, campaign zones and unrecognized mod lines.
- With a community account: your name and leaderboard times are deleted, and you are signed out. Your strats and suggestions stay, shown as "Former member". Your votes and reviews on strats stay without your name.
- With "Also delete everything I posted" ticked: your strats and suggestions are deleted too, with your votes and reviews on strats.

After Leave, this PC makes new IDs, so nothing it sends later links back to you.

## How long the server keeps it
- Mod Book ratings and map ranks: until you change them or choose Leave, then without your install ID.
- Campaign zones and unrecognized mod lines: with no end date; after Leave, without your install ID.
- Leaderboard times: your 10 fastest per board, until you choose Leave.
- Count me ID: 30 days after its last ping. Which install sent an error report: 30 days. The newest 5,000 kinds of error are kept.
- Sign-in for a community account: a scrambled token, for 180 days or until you sign out or choose Leave.
- Report a Problem: until an admin marks it fixed or dismissed, then 180 days. The same report sent again opens it again. A hidden report stays until an admin changes it.
- The scrambled IP copy: until the day ends (UTC), then deleted the next day.
- Download counts, per day by list and app version: 90 days.
- When your install last sent shared data, with its scrambled ID: until you choose Leave.

## Questions and deletion requests
Write to stashofexile@gmail.com. Leave and delete my data in the app does the same immediately.

## Terms
Stash of Exile 2 is free software under the AGPL-3.0 license. It is provided as-is, with no warranty of any kind. Use it at your own risk.

Nothing on this page or in the app is legal advice.

Using third-party tools with Path of Exile 2 is at your own risk.

What you post on the community server is public. Posts can be removed.

These terms and this page can change; the date at the top shows the last change.
