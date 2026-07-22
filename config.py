"""Environment-backed configuration and the auth allowlist."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


def _require(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise SystemExit(
            f"Missing required env var {name}. Copy .env.example to .env and fill it in."
        )
    return value


TELEGRAM_BOT_TOKEN: str = _require("TELEGRAM_BOT_TOKEN")

ALLOWED_USER_IDS: set[int] = {
    int(x) for x in os.getenv("ALLOWED_USER_IDS", "").replace(" ", "").split(",") if x
}

DEFAULT_CWD: str = os.getenv("DEFAULT_CWD", str(Path.cwd())).strip()
# Validate at startup: a bad cwd otherwise surfaces later as an opaque
# subprocess error (WinError 267) when the SDK spawns the Claude CLI.
if not Path(DEFAULT_CWD).is_dir():
    raise SystemExit(
        f"DEFAULT_CWD is not an existing directory: {DEFAULT_CWD!r}. Fix it in .env."
    )
DEFAULT_CWD = str(Path(DEFAULT_CWD).resolve())
DEFAULT_MODEL: str | None = os.getenv("DEFAULT_MODEL", "").strip() or None
DEFAULT_PERMISSION_MODE: str = os.getenv("DEFAULT_PERMISSION_MODE", "ask").strip().lower()

if not ALLOWED_USER_IDS:
    raise SystemExit(
        "ALLOWED_USER_IDS is empty. Refusing to start an open bot with shell/file "
        "access. Add your Telegram user ID to .env (message @userinfobot to find it)."
    )


def is_authorized(user_id: int | None) -> bool:
    return user_id is not None and user_id in ALLOWED_USER_IDS
