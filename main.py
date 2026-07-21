"""Entry point: start the Telegram bot (long-polling)."""
from __future__ import annotations

import logging

from telegram_bot import build_application

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s: %(message)s", level=logging.INFO
)
# python-telegram-bot's httpx logs are noisy at INFO
logging.getLogger("httpx").setLevel(logging.WARNING)


def main() -> None:
    app = build_application()
    print("Bot starting (long-polling). Press Ctrl+C to stop.")
    app.run_polling(allowed_updates=["message", "callback_query"])


if __name__ == "__main__":
    main()
