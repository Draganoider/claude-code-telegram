"""Per-chat session state with live-mutable settings adjustable from Telegram."""
from __future__ import annotations

from dataclasses import dataclass, field

import config

# Permission modes, in *our* vocabulary (mapped to SDK behavior in claude_runner):
#   ask       -> every tool call prompts Approve/Deny in Telegram
#   allowlist -> tools in `allowed` are auto-approved, everything else prompts
#   auto      -> approve everything (bypass); use only for a trusted, locked-down bot
PERMISSION_MODES = ("ask", "allowlist", "auto")


@dataclass
class Session:
    """State for one Telegram chat. Mutated live by control-panel handlers."""

    chat_id: int
    cwd: str = field(default_factory=lambda: config.DEFAULT_CWD)
    model: str | None = field(default_factory=lambda: config.DEFAULT_MODEL)
    permission_mode: str = field(default_factory=lambda: config.DEFAULT_PERMISSION_MODE)

    # Claude session id, captured from the SDK so we can `resume` and keep context.
    claude_session_id: str | None = None

    # Tool names auto-approved in 'allowlist' mode (e.g. "Read", "Grep", "Edit").
    allowed_tools: set[str] = field(default_factory=lambda: {"Read", "Grep", "Glob"})

    # True while a Claude query is in flight (used to guard concurrent messages).
    busy: bool = False

    def summary(self) -> str:
        allow = ", ".join(sorted(self.allowed_tools)) or "(none)"
        return (
            f"*Working dir:* `{self.cwd}`\n"
            f"*Model:* `{self.model or 'default'}`\n"
            f"*Permission mode:* `{self.permission_mode}`\n"
            f"*Auto-allowed tools:* `{allow}`\n"
            f"*Session:* `{self.claude_session_id or 'new'}`"
        )


class SessionStore:
    """Holds one Session per Telegram chat id."""

    def __init__(self) -> None:
        self._sessions: dict[int, Session] = {}

    def get(self, chat_id: int) -> Session:
        if chat_id not in self._sessions:
            self._sessions[chat_id] = Session(chat_id=chat_id)
        return self._sessions[chat_id]

    def reset(self, chat_id: int) -> Session:
        """Start a fresh Claude session but keep the chat's settings."""
        old = self.get(chat_id)
        fresh = Session(
            chat_id=chat_id,
            cwd=old.cwd,
            model=old.model,
            permission_mode=old.permission_mode,
            allowed_tools=set(old.allowed_tools),
        )
        self._sessions[chat_id] = fresh
        return fresh
