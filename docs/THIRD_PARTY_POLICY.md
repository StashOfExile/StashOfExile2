# Third-party policy


GGG's rule for tools: *"Reading from the screen or clipboard may only be performed once per manual key press."* The app follows it at its strictest: only a key you press starts a read. A timer, a click, a file change or the app starting never does.

- **One read per key press.** Holding a key reads once. Each read shows the read mark (👁) for a second and writes a line in the app's log.
- **Your screen: only on the Read Key.** **Ctrl+Shift+R** as the app comes (Settings › Keybinds). One picture of the game window; every helper that applies where you are reads its part, then it's dropped. Clear the key and nothing reads the screen.
- **Your clipboard: only on a copy key.** The price check key (Ctrl+D), Ctrl+Alt+C for Bulk Pricing: one read, 0.2 s after the press. A chat command key reads it once, to put your text back. Ctrl+V in one of the app's boxes. Nothing watches the clipboard.
- **The game's log (Client.txt)** is followed all the time: where you are, Breach warnings, whispers. GGG's overlay rules cover it too (12 Nov 2026 wording): it is read only for what each helper's line says.
- **Never** the game's memory or network traffic, and never a change to game files. The app only reads the game's log, Client.txt. The game client is never changed.
- **Never a macro.** After your key press the app does at most one thing in the game: the game's own item copy, or one chat command. The mouse is never moved or clicked for you.
- The trade site is searched only for what you started, well inside its limits, with a User-Agent that says who is asking. Three refused searches within a minute pause searching for a minute, like a 429. Rates come from poe.ninja.
- **No game art ships with the app.** Item pictures load from poe.ninja and the trade site when needed and stay only on your PC.
- The full list of every read and its trigger: [TOS.md](../TOS.md).
- **Older versions are gone.** Every release before 3.0.0 was removed from GitHub, because those versions read the screen by themselves. Don't use them with the game. Details: [docs/REMOVED_VERSIONS.md](docs/REMOVED_VERSIONS.md).

This product isn't affiliated with or endorsed by Grinding Gear Games in any way.
