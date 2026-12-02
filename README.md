# ZaktonLabs Channel Audit Kit

A free YouTube channel audit that answers one question first: **can this channel bring in clients?**

It checks 33 things (client potential first, then discovery, packaging, retention, channel setup, sustainability and how the channel makes money) and writes a designed report with three tabs: Clients, Monetization and Growth. You can read it in your browser or save it as a PDF. It runs on your own computer with Claude Code.

## What you need
- A Mac (Windows: audits run in the Claude Code chat; the window is Mac-only for now)
- [Claude Code](https://docs.claude.com/en/docs/claude-code/setup), in the Claude desktop app or in Terminal
- [Python from python.org](https://www.python.org/downloads/)
- A free YouTube Data API key (the app walks you through it)

## Start
1. Make a new folder, for example `Channel Audit`.
2. Put `CLAUDE.md` from this kit in it.
3. Open that folder in Claude Code (desktop app: Code tab → choose the folder).
4. Type **run audit app**.

Claude installs the kit, checks your computer, and opens the audit window. Type a channel and press **Run audit**. The report opens when it's done.

Next time: open the same folder in Claude Code and type **run audit app** again, or double-click **Run Audit.command**.

## Other things you can type
| Type | What happens |
|---|---|
| `audit @handle` | Runs the audit in the chat, no window |
| `list audits` | Shows your past audits |
| `why did A4 fail?` | Explains a result from your latest audit |
| `update the kit` | Gets the newest version, keeping your key and audits |

## Privacy
Your API key stays in `.env` on your computer. Audits are saved in `audits/` on your computer. The kit only reads public channel data.
