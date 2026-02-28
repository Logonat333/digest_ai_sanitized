import os
from pathlib import Path

TOKEN_FILE = Path("bot_token.txt")


def get_token() -> str | None:
    """Return Telegram bot token from env or file."""
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if token:
        return token
    if TOKEN_FILE.exists():
        return TOKEN_FILE.read_text(encoding="utf-8").strip()
    return None
