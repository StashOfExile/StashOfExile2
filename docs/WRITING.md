# Writing rules

For every word a player reads: the app, the README, What's New, release notes, pull requests, Discord posts and bot messages. They hold in any language the app is written in.

`docs/banned_phrases.txt` lists the phrases a checker can find, one pattern a line. The checks that read text today are `tools/check_ui_text.py`, `tools/check_words.py`, `tools/check_tooltips.py`, `tools/check_spelling.py` and the Vale styles in `.vale/styles/SoE2`.

## The short version

1. Say what the thing is or does. Then stop.
2. One short sentence per label, tooltip, empty state or status line.
3. Active voice, present tense, US spelling.
4. The game's own words, as the game writes them.
5. One name per thing, from `soe2/names.py`.

## Cut these

- **Filler and hype.** Padded words add no fact.
- **Reassurance.** No line that calms the reader or says a choice can change.
- **How it works.** No second sentence about when data comes or what the screen does next.
- **Reasons.** Never why it was built, who asked, or how the code decides.
- **History.** Say what a thing is now, never what it was called.
- **Asides in parentheses.** Put the detail in its own sentence or the tooltip, or leave it out. A keyboard shortcut after an action is fine.
- **Contrast tags.** No tacked-on "not X, but Y" or "no X, only Y".
- **Denials nobody asked for.** Don't answer a question the reader doesn't have.
- **Vague time.** Give the real time, or none.
- **Vague things.** Say which name, which data, which players. "Never your name, character or account", not "Never names".
- **Comparisons.** Never compare the app to another tool or site.

<!-- vale off -->

## Bad, then good

| Bad | Good | Why |
|---|---|---|
| No patch notes yet. The newest show here once the board has read the forum. | No patch notes yet. | How it works |
| 11 questions, about two minutes. Enter keeps what is chosen and moves on. | 11 questions, about two minutes. | How it works |
| Pick any. Your picks tick the pages and helpers on the next screens. | Pick any. | How it works |
| Use the Overlay. Pick its helpers next. | Use the Overlay. | How it works |
| You see every word before your idea is sent. | Leave it out. | Reassurance |
| You can always change it later. | Leave it out. | Reassurance |
| Search it first (Enter) | Search | Aside |
| Your session is kept (paused) | Session paused | Aside |
| Keep 20: a card under 14 | Remind me when I'm 30% below what I keep | Formula shorthand |
| Never names | Never your name, character or account | Vague |
| Reaches us right away | Reaches us within a day | Vague time |

<!-- vale on -->

## By kind of text

| Text | Limit |
|---|---|
| Tooltip | One sentence, 15 words at most. A privacy tooltip may hold one fact a line |
| Dialog | Two sentences a paragraph at most |
| Empty state | One sentence and one button |
| Status line | One sentence |
| Error | What happened, in plain words, and what to do |
| Refused input | One line beside the thing refused that says why, with a mark and a word |
| Page, helper or setting | A name in Title Case, then one line of 3 to 8 words that starts with a verb |

- Conditions come first: "To export data, click Export."
- Confidence is High, Medium or Low.
- A state is never a color alone. It has a mark and a word.
- A button says what it does. A download is named for who it's for.
- Every screen has one main button, the biggest and first. If a player has to read a sentence to know what to click, change the layout.
- Never say something is automatic when the player starts it.
- Name no forum. A link may name the place it opens.
- Never name another player, a seller or a contributor in the app. Credits go on About and in `CREDITS.md`.

## The app's own words

- "On the Overlay", for anything shown there.
- "Read Key", for the key that reads the screen.
- Theme is the app's look. Layout is where the Overlay's parts sit. Style is the Overlay's look.
- Full words: Farming Strategies, Expedition.

## What's New, release notes and pull requests

- Groups, in this order: New, Improved, Fixes, Removed. Leave out an empty group. At most 10 lines a group.
- One line per change, one short sentence with a full stop. Big changes first.
- New: "Added ...". Improved: the thing first, then "now", "can now" or "no longer". Removed: "... has been removed".
- A changed number gives the old one: "now 10 minutes, previously 5".
- Say what the player gets. Leave out the code, the tools and the tests.
- A change players don't see still gets one plain line under Improved.
- "Fixed a bug where ..." only when the fix was seen working. "Should no longer ..." when it's tested but could still happen. "Potential fix for ..." when it can't be tested here.
- Delete each clause. If the line still says what changed, leave the clause out.

## Privacy text

Text about sharing matches `docs/PRIVACY.md` in meaning, line for line. Change both in the same pull request. Say who sends what, and when.

## Code comments

Explain why, or a rule the code can't show. Never what one line does.
