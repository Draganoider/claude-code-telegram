# Telegram Bot API / python-telegram-bot — verified facts

Verified against `python-telegram-bot` **22.8** (2026-07-22).

## Hard limits that shape the code

| Limit | Value | Where handled |
|---|---|---|
| Message text length | 4096 chars | `_StreamRenderer` rolls over at `TG_LIMIT=4000` |
| `callback_data` per button | **64 bytes** | approval ids are short counters: `perm:<n>:<decision>` |
| Edit of unchanged text | `BadRequest: Message is not modified` | caught and ignored in `_flush` |

## PTB v20+ API shape (all async)

- `Application.builder().token(...).build()`; handlers via `add_handler`.
- `run_polling(allowed_updates=[...])` — we pass `["message", "callback_query"]`;
  anything not listed is never delivered.
- `ContextTypes.DEFAULT_TYPE` ctx: `ctx.args` = split command args,
  `ctx.application.bot` = Bot instance for sends outside a handler.
- Inline buttons: `InlineKeyboardMarkup([[InlineKeyboardButton(text, callback_data=...)]])`;
  taps arrive as `CallbackQueryHandler` updates → **must call `query.answer()`**
  or the client shows a perpetual spinner.
- PTB and the Agent SDK share one asyncio loop — an `asyncio.Future` created in a
  `can_use_tool` callback can be resolved from a `CallbackQueryHandler`. This is
  the foundation of the approval bridge.

## Parse modes

- `ParseMode.MARKDOWN` throws `BadRequest` on unbalanced `*`/`_`/backticks.
  Never feed raw model-generated text to any parse mode.
- `ParseMode.HTML` is the safe target for model output *if we do the escaping*
  (ADR-008, `md_render.py`). Supported tags: `<b> <i> <u> <s> <code> <pre>
  <pre><code class="language-x"> <a href> <blockquote> <blockquote expandable>
  <tg-spoiler>`. No headings/lists/tables — map them (heading→bold, list→`•`).
  `&`, `<`, `>` must be escaped everywhere outside tags.
- The 4096-char limit counts *visible* chars after parsing — tags and entity
  escapes don't count, so length-checking the raw markdown buffer is a safe
  approximation.
- `httpx` logs every polling request at INFO — silenced in `main.py`.

## Ops

- Bot tokens: create/revoke via @BotFather (`/revoke` rotates a leaked token).
- Numeric user id for the allowlist: message @userinfobot.
- Long-polling needs no public IP/port; webhooks require HTTPS + public endpoint.
