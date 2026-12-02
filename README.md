# ZaktonLabs Channel Audit Kit

A free YouTube channel audit that answers one question first: **can this channel bring in clients?**

It checks the things public data can answer (client potential first, then discovery, packaging and channel setup), shows how the channel makes money now and how it could earn more, and writes a designed report with three tabs: Clients, Monetization and Growth. You read it in your browser or save it as a PDF. It runs on your own computer, inside Claude Code.

## What you need
- [Claude Code](https://docs.claude.com/en/docs/claude-code/setup), in the Claude desktop app or in Terminal. Mac or Windows.
- Python 3 ([python.org](https://www.python.org/downloads/), or the one already on your Mac)
- A free YouTube Data API key (Claude walks you through getting one)

## Start
1. Make a new folder, for example `Channel Audit`.
2. Put `CLAUDE.md` from this kit in it.
3. Open that folder in Claude Code (desktop app: Code tab → choose the folder).
4. Type **run audit app**.

Claude installs the kit, checks your computer and helps you get a YouTube key. Then type **audit @handle**. The report opens in your browser in about 3 minutes.

Next time: open the same folder in Claude Code and type **audit @handle**.

## What you can type
| Type | What happens |
|---|---|
| `audit @handle` | Runs an audit and opens the report |
| `list audits` | Opens a page listing every audit, with a link to each report |
| `add owner info` | If you own the channel: adds your own answers and YouTube Studio numbers, then checks again |
| `why did A4 fail?` | Explains a result from your latest audit |
| `update the kit` | Gets the newest version, keeping your key and audits |

## Privacy
Your API key stays in `.env` on your computer. Audits are saved in `audits/` on your computer. The kit only reads public channel data.
