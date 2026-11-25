"""Telegram message delivery via direct HTTP to Bot API.

Uses requests (already a project dependency) instead of the heavy
python-telegram-bot library. Simpler, fewer dependencies, no async.
"""

from __future__ import annotations

from datetime import datetime

import requests

from config import get_telegram_token, get_telegram_chat_id

# Telegram Bot API endpoint
_API_URL = "https://api.telegram.org/bot{token}/sendMessage"


def _format_for_telegram(summary: str, subject: str) -> str:
    """Format summary as clean Telegram HTML message."""
    lines: list[str] = []

    # Header
    if subject:
        lines.append(f"<b>📚 {_escape_html(subject)}</b>")
    lines.append(f"<b>🎓 Lecture Summary</b>")
    lines.append("")

    # Process each line — bold section headings, preserve bullets
    for line in summary.split("\n"):
        stripped = line.strip()
        if not stripped:
            lines.append("")
            continue

        # Detect section headings by emoji prefixes
        if any(stripped.startswith(prefix) for prefix in ("📌", "🔑", "📝", "⚡")):
            lines.append(f"<b>{_escape_html(stripped)}</b>")
        elif stripped.startswith("•"):
            lines.append(f"  {_escape_html(stripped)}")
        else:
            lines.append(_escape_html(stripped))

    # Footer
    lines.append("")
    timestamp = datetime.now().strftime("%B %d, %Y • %I:%M %p")
    lines.append(f"<i>🕐 {timestamp}</i>")

    return "\n".join(lines)


def _escape_html(text: str) -> str:
    """Escape HTML special characters for Telegram HTML parse mode."""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _validate_config() -> str | None:
    """Return an error message if Telegram is not configured, else None."""
    if not get_telegram_token():
        return "Telegram bot token is not set. Add TELEGRAM_BOT_TOKEN to your .env file."
    if not get_telegram_chat_id():
        return "Telegram chat ID is not set. Add TELEGRAM_CHAT_ID to your .env file."
    return None


def send_summary(summary: str, subject: str = "") -> tuple[bool, str]:
    """Send formatted summary to Telegram. Returns (success, message)."""
    config_error = _validate_config()
    if config_error:
        return False, config_error

    formatted = _format_for_telegram(summary, subject)
    url = _API_URL.format(token=get_telegram_token())

    payload = {
        "chat_id": get_telegram_chat_id(),
        "text": formatted,
        "parse_mode": "HTML",
    }

    try:
        response = requests.post(url, json=payload, timeout=15)
        data = response.json()

        if data.get("ok"):
            return True, "Summary sent to Telegram successfully! ✅"

        # Telegram API returned an error
        description = data.get("description", "Unknown error")
        return False, f"Telegram API error: {description}"

    except requests.ConnectionError:
        return False, "Cannot reach Telegram servers. Please check your internet connection."
    except requests.Timeout:
        return False, "Telegram request timed out. Please try again."
    except requests.RequestException as exc:
        return False, f"Failed to send message: {exc}"
