---
name: wiki
description: Consult and maintain the project knowledge wiki in docs/wiki. Use BEFORE working on the permission bridge, SDK integration, Telegram limits, or architecture — and AFTER learning any durable fact or making a design decision, to record it.
---

# Project wiki workflow

The wiki at `docs/wiki/` is this project's long-term memory. Two duties:

## 1. Recall (before working)

Read the relevant page before touching an area it covers:

| Working on… | Read first |
|---|---|
| Permissions, approval buttons, modes | `docs/wiki/architecture.md` (permission bridge) + ADR-004 in `decisions.md` |
| Anything calling `claude_agent_sdk` | `docs/wiki/sdk-notes.md` |
| Message rendering, buttons, limits, parse errors | `docs/wiki/telegram-notes.md` |
| "Why is X like this?" / changing a design | `docs/wiki/decisions.md` |
| Picking what to build next | `docs/wiki/roadmap.md` |

Do not re-research a fact the wiki already records (e.g. re-fetching SDK docs for
the `can_use_tool` signature) — trust the wiki unless evidence contradicts it.

## 2. Record (after learning or deciding)

In the SAME session, update the wiki when you:

- discover a non-obvious API fact, limit, or footgun → add to `sdk-notes.md` or
  `telegram-notes.md` with the version it was verified against;
- make or change a design decision → append a dated ADR to `decisions.md`
  (newest first: context → decision → consequences);
- change the architecture → fix `architecture.md` so it stays true;
- complete/decide a roadmap item → remove it from `roadmap.md` (and ADR it).

If a recorded fact proves wrong, correct it in place — a stale wiki page is a bug.

Style: distilled facts and reasons, no narration. Keep pages skimmable.
