# Project wiki

Accumulated knowledge for LLM agents (and humans) working on this repo. The goal is
**recall**: anything hard-won — API facts, design rationale, gotchas — gets written
here once so no future session has to re-derive it.

## Pages

| Page | Contents |
|---|---|
| [architecture.md](architecture.md) | Components, data flow, the permission-bridge sequence |
| [decisions.md](decisions.md) | ADR log — *why* things are the way they are |
| [sdk-notes.md](sdk-notes.md) | Claude Agent SDK (Python) facts, verified against the installed version |
| [telegram-notes.md](telegram-notes.md) | Telegram Bot API / python-telegram-bot facts and limits |
| [roadmap.md](roadmap.md) | Planned improvements, ranked |

## Maintenance rules

1. **Read before working**: consult the relevant page before touching an area it covers.
2. **Write after learning**: when you discover a non-obvious fact (API behavior, limit,
   footgun) or make a design decision, record it in the right page *in the same
   session*. Date ADR entries.
3. **Correct, don't append**: if a recorded fact turns out wrong, fix it in place.
4. **Keep it distilled**: facts and reasons, not narration. If a page stops being
   true, that's a bug — treat it like one.
