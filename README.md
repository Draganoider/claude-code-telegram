# telegram-claude — control Claude Code from Telegram

A Telegram bot that lets you drive a **headless Claude Code session** on your
machine from your phone. You text the bot, Claude runs in your project (reading,
editing, running commands), and streams the answer back. Permission behavior is a
**live control panel** in Telegram — flip between asking per-action, an
auto-approved allowlist, or full-auto, mid-conversation.

```
You (phone) ──▶ Telegram ──▶ bot ──▶ Claude Agent SDK (runs in your repo)
                               ▲                │
                               └── streams text ┘
                        Ask mode: inline Approve / Deny / Always buttons
```

## ⚠️ Security first

This bot gives whoever can message it the power to **run shell commands and edit
files** on the host machine, through Claude. Protect it:

- `ALLOWED_USER_IDS` is a hard allowlist of Telegram user IDs. The bot refuses to
  start if it's empty and ignores everyone not on it.
- Run it on a machine you control; prefer `ask` or `allowlist` mode over `auto`.
- The bot is the single source of truth for permissions (`setting_sources=[]`), so
  local settings files can't silently pre-approve tools.

## Setup

1. **Create a bot:** message [@BotFather](https://t.me/BotFather) → `/newbot` → copy the token.
2. **Find your user ID:** message [@userinfobot](https://t.me/userinfobot).
3. **Configure:**
   ```bash
   cp .env.example .env
   # edit .env: TELEGRAM_BOT_TOKEN, ALLOWED_USER_IDS, DEFAULT_CWD
   ```
4. **Install deps** (already done if you ran the installer):
   ```bash
   pip install -r requirements.txt
   ```
5. **Auth to Claude:** the SDK reuses your `claude` CLI login. If you're already
   logged in (`claude` works in a terminal), you're set. Otherwise set
   `ANTHROPIC_API_KEY` in `.env`.
6. **Run:**
   ```bash
   python main.py
   ```

## Using it

Send any message → it runs through Claude in the current working directory.

| Command | What it does |
|---|---|
| `/settings` | Open the control panel (buttons for permission mode, new session, refresh) |
| `/cwd <path>` | Change the project directory Claude works in |
| `/model <name>` | Change the model (e.g. `claude-opus-4-8`, `claude-sonnet-5`) |
| `/new` | Start a fresh Claude session (clears context, keeps settings) |
| `/stop` | Interrupt the current run |
| `/help` | Show help |

### Permission modes (switch live from `/settings`)

- **ask** — every tool call sends Approve / Deny / *Always allow* buttons.
- **allowlist** — tools in the auto-allow set run silently; anything else prompts.
  Tap "Always allow X" on a prompt to add a tool to the set.
- **auto** — approve everything. Only for a locked-down, trusted, single-user bot.

Sessions persist context via the SDK's `resume`, keyed per Telegram chat, so it's
one ongoing conversation until you `/new`.

## Files

| File | Role |
|---|---|
| `main.py` | Entry point (long-polling) |
| `config.py` | Env config + auth allowlist |
| `state.py` | Per-chat `Session` with live-mutable settings |
| `claude_runner.py` | Claude Agent SDK wrapper: streaming + `can_use_tool` bridge |
| `telegram_bot.py` | Handlers, control panel, permission buttons |

## Notes & limits

- This drives a **separate** headless session, not the exact one open in your VS
  Code / Claude Desktop UI (there's no API to inject into a running interactive
  session). Same tools, same repo — just a session Telegram owns.
- Read-only tools may be auto-approved by the SDK even in `ask` mode; the
  dangerous ones (Bash, Write, Edit) always route through the approval buttons.
- Long-polling suits a single user. For always-on hosting, switch to webhooks.

## Contributing

Issues and PRs welcome. Please read [SECURITY.md](SECURITY.md) first — this project
executes commands on the host, so security-relevant changes get extra scrutiny.

## License

[MIT](LICENSE) © 2026 evgen.draga
