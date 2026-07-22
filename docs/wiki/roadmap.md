# Roadmap

Ranked by value/effort. Move an item into an ADR when it gets decided/built.

1. **Message queueing** — while `session.busy`, queue incoming texts instead of
   rejecting them; drain in order when the run finishes.
2. **`/sessions` picker** — list recent Claude sessions (`list_sessions()` in the
   SDK, see [sdk-notes.md](sdk-notes.md)) as inline buttons; tap to `resume` one.
3. **Allowlist editor in the panel** — buttons to add/remove tools from
   `session.allowed_tools` instead of only "Always allow" at prompt time.
4. **Cost/usage tracking** — accumulate `total_cost_usd` per session/day; `/usage`.
5. **File & photo support** — send a photo/document to the bot → save to a temp
   path in `cwd` and reference it in the prompt.
6. **Worktree isolation mode** — run Claude in a git worktree so remote edits are
   reviewable before merging (pairs well with `auto` mode).
7. **Webhook deployment** — for always-on hosting (see ADR-007 before starting).
8. **Persist `SessionStore`** — survives bot restarts (JSON file is enough).
