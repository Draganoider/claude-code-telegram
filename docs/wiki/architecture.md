# Architecture

## Data flow

```
You (phone)
   │ text message
   ▼
Telegram Bot API  ◀── long-polling ── main.py (Application.run_polling)
   │
   ▼
telegram_bot.on_message
   │  guards: auth allowlist, session.busy
   ▼
claude_runner.run_query(session, prompt, request_approval)
   │  fresh ClaudeSDKClient(resume=session.claude_session_id)
   ▼
Claude Agent SDK ──▶ Claude Code (headless) in session.cwd
   │ streamed messages
   ▼
typed events: TextEvent / ToolEvent / DoneEvent / ErrorEvent
   │
   ▼
_StreamRenderer edits a live Telegram message (rolls over at TG_LIMIT=4000)
```

## The permission bridge (the interesting part)

When Claude wants to use a tool, the SDK awaits our `can_use_tool` callback.
Because it's **async**, we can hold the tool call open while the user decides
on their phone:

```
SDK calls can_use_tool(tool_name, input, ctx)
   │
   ├─ mode == "auto"                → PermissionResultAllow
   ├─ mode == "allowlist" and tool  → PermissionResultAllow
   │        in session.allowed_tools
   └─ otherwise:
        1. create asyncio.Future, store in telegram_bot._pending[approval_id]
        2. send message with inline buttons:
             ✅ Allow   ⛔ Deny   ✅ Always allow <tool>
           callback_data = "perm:<approval_id>:<decision>"
        3. await future (timeout 300s → deny)
        4. CallbackQueryHandler resolves the future with the tapped decision
        5. "always" also adds the tool to session.allowed_tools
```

Mode logic reads `session.permission_mode` **at call time**, so flipping the mode
from `/settings` affects even the currently running query.

## Session continuity

- One `Session` per Telegram chat (`state.SessionStore`), holding settings + the
  Claude session id.
- Each user message creates a *fresh* `ClaudeSDKClient` with
  `resume=session.claude_session_id`; the id is (re)captured from every
  `ResultMessage`. `/new` resets the id but keeps settings.
- In-flight clients are registered in `claude_runner._active_clients[chat_id]`
  so `/stop` can call `client.interrupt()`.

## Module responsibilities

| Module | Owns | Must not know about |
|---|---|---|
| `config.py` | env, auth allowlist | telegram objects, SDK |
| `state.py` | `Session`, `SessionStore`, mode vocabulary | telegram objects, SDK |
| `claude_runner.py` | SDK calls, event types, permission dispatch | telegram objects |
| `telegram_bot.py` | handlers, rendering, buttons, the approval Future registry | SDK message types |
| `main.py` | logging + `run_polling` | everything else |

The seam: `claude_runner` never imports telegram; `telegram_bot` never imports
`claude_agent_sdk`. Communication is typed events one way and the
`request_approval` callback the other.
