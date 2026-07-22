# Claude Agent SDK (Python) — verified facts

Verified against `claude-agent-sdk` **0.2.124** (2026-07-22) with Claude Code CLI
2.1.19. Docs: https://code.claude.com/docs/en/agent-sdk/python

## Entry points

- `query(prompt=..., options=...)` — one-shot async iterator of messages.
- `ClaudeSDKClient(options=...)` — continuous session; `async with` context manager;
  methods: `connect()`, `query()`, `receive_messages()`, `receive_response()`,
  `interrupt()`, `disconnect()`.
- `receive_response()` yields messages up to and including the turn's
  `ResultMessage`, then ends — right granularity for one prompt/reply cycle.

## Message / block types we consume

- `AssistantMessage.content` → list of blocks: `TextBlock(text)`,
  `ToolUseBlock(id, name, input)`.
- `ResultMessage` → `session_id`, `total_cost_usd`, `is_error`.

## `ClaudeAgentOptions` fields we rely on

| Field | Notes |
|---|---|
| `cwd` | project dir Claude operates in |
| `model` | e.g. `claude-opus-4-8`, `claude-sonnet-5`; `None` = default |
| `permission_mode` | we always pass `"default"` (see ADR-004) |
| `can_use_tool` | async callback — THE permission hook (below) |
| `resume` | session id string → continues that conversation |
| `fork_session` | with `resume`: branch into a new session id |
| `setting_sources` | `[]` disables all filesystem settings (see ADR-004) |
| `continue_conversation` | resume most recent session (we use explicit `resume` instead) |
| `max_turns`, `max_budget_usd` | available caps, not currently set |

## `can_use_tool` — the permission callback

```python
async def cb(tool_name: str, input_data: dict, context: ToolPermissionContext)
    -> PermissionResultAllow | PermissionResultDeny
```

- **Async** — you may await arbitrary I/O (we await a Telegram button tap).
- `PermissionResultAllow(updated_input=..., updated_permissions=...)` — can rewrite
  the tool's input before it runs.
- `PermissionResultDeny(message=..., interrupt=...)` — message is shown to Claude;
  `interrupt=True` aborts the whole turn.
- `ToolPermissionContext` carries `tool_use_id`, `suggestions` (permission-rule
  suggestions), and display metadata (`title`, `description`).
- Gotcha (CONFIRMED 2026-07-22 by probe): read-only operations are auto-approved
  *without* invoking the callback — `Read`, and read-only Bash commands (`ls`,
  `pwd`). `Write` did invoke it. In `ask` mode a read-only run therefore shows
  zero permission prompts; this is CLI behavior, not a bridge bug.

## SDK permission modes (for reference — we don't use most)

`default`, `acceptEdits`, `plan`, `dontAsk`, `bypassPermissions`, `auto`
(model-classifier decides).

## Session utilities (not yet used; candidates for /sessions)

`list_sessions(directory=..., limit=...)`, `get_session_messages(id)`,
`get_session_info(id)`, `rename_session(id, name)`, `tag_session(id, tag)`.

## Gotchas seen in the field

- **Invalid `cwd` → `CLIConnectionError: … [WinError 267] The directory name is
  invalid`** (Windows). The SDK passes `cwd` straight to the subprocess spawn of the
  CLI; a nonexistent directory fails only at query time with this opaque error.
  Defense: `config.py` validates `DEFAULT_CWD` at startup, `/cwd` validates at the
  handler. Anything else that sets `Session.cwd` must validate too.

## Auth

The SDK reuses the `claude` CLI login on the machine. `ANTHROPIC_API_KEY` env var
is the alternative. No auth code exists in this repo on purpose.
