---
name: smoke-test
description: Verify the bot still builds after code changes, without needing a real Telegram token or Claude login. Run after any edit to the Python modules, and before committing.
---

# Smoke test

No test suite exists yet; this is the fastest correctness gate. Run from the repo
root (Bash tool):

```bash
python -m py_compile config.py state.py claude_runner.py telegram_bot.py main.py md_render.py \
  && TELEGRAM_BOT_TOKEN=dummy ALLOWED_USER_IDS=123 python -c "
import telegram_bot
app = telegram_bot.build_application()
print('BUILD OK — handlers:', len(app.handlers[0]))
"
```

Expected output: `BUILD OK — handlers: 9` (update the count here if you add/remove
handlers — this file asserting a stale count is a bug).

What it catches: syntax errors, broken imports (incl. SDK/PTB API drift after
upgrades), handler registration mistakes, config-module regressions.

What it does NOT catch: runtime behavior against real Telegram/Claude. For a live
test, the user must run `python main.py` with a filled-in `.env` and message the
bot — you cannot do this part; ask them.

If imports fail after a dependency upgrade, check `docs/wiki/sdk-notes.md` /
`docs/wiki/telegram-notes.md` for the versions facts were verified against, fix the
code, then update those pages.
