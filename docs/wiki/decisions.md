# Decision log (ADRs)

Newest first. Record: context → decision → consequences. Date every entry.

## ADR-008 (2026-07-22): Convert streamed output to Telegram-HTML ourselves (supersedes ADR-005)
Plain-text streaming was safe but ugly. Instead of trusting Claude's markdown
(ADR-005's rejected option), `md_render.to_telegram_html()` converts it: every
character is escaped by *us*, and only Telegram-supported tags are emitted, so the
entity parser can't be broken by model output. `_StreamRenderer._flush` still falls
back to plain text if Telegram rejects the HTML — a run must never die on
formatting. Same session also collapsed per-tool-call messages into one edited
`_ToolStatus` message per run.

## ADR-007 (2026-07-22): Long-polling, not webhooks
Single-user bot on a home machine with no public endpoint. `run_polling` needs zero
infra. Revisit (→ webhooks) only for always-on hosting.

## ADR-006 (2026-07-22): Hard startup refusal on empty `ALLOWED_USER_IDS`
The bot is an RCE surface. An unset allowlist must be a startup error, not a warning
— `config.py` raises `SystemExit`. Never soften this.

## ADR-005 (2026-07-22): Stream Claude output without `parse_mode` — SUPERSEDED by ADR-008
Claude's output contains arbitrary markdown that regularly breaks Telegram's
Markdown/MarkdownV2 entity parser (unbalanced `*`, `_`, backticks). Streamed content
goes as plain text; only bot-authored control messages (panel, permission prompts,
which we fully control) use `ParseMode.MARKDOWN`.

## ADR-004 (2026-07-22): Own permission vocabulary (`ask`/`allowlist`/`auto`), SDK pinned to `permission_mode="default"` + `setting_sources=[]`
We do NOT map our modes onto SDK permission modes. The SDK is always run in
`default` mode so every non-trivially-safe tool call reaches `can_use_tool`, and
`setting_sources=[]` prevents filesystem settings from pre-approving tools behind
the bot's back. All mode logic lives in our callback, reading the live `Session` —
that's what makes modes switchable mid-run from Telegram.
Known caveat, CONFIRMED by direct probe (2026-07-22): the CLI auto-approves
read-only operations — `Read`, and also **read-only Bash commands** (`ls`, `pwd`)
— without ever calling `can_use_tool`. Only mutating calls (`Write`, `Edit`,
dangerous Bash) reach the Telegram buttons. Acceptable; means a fully read-only
run shows no permission cards even in `ask` mode.

## ADR-003 (2026-07-22): Fresh `ClaudeSDKClient` per message + `resume`
Alternative was one long-lived client per chat. Fresh-client-per-message chosen
because: cwd/model changes take effect on the next message with zero plumbing,
crashes don't strand a broken client, and `resume=<session_id>` preserves full
context anyway. Cost: small per-message startup overhead. Acceptable.

## ADR-002 (2026-07-22): Typed events as the runner↔bot seam
`claude_runner` yields `TextEvent/ToolEvent/DoneEvent/ErrorEvent` instead of SDK
message objects, so SDK API drift is contained in one file and the bot layer stays
testable without the SDK.

## ADR-001 (2026-07-22): Drive a headless session via the Agent SDK — do not try to control the IDE/Desktop session
There is no API to inject input into a running interactive Claude Code (VS Code)
or Claude Desktop session. The bot therefore owns its own headless session pointed
at the same repo. Same tools and files; separate conversation. This is a product
constraint, not a shortcut — don't burn time looking for an injection path.
