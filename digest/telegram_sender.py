import logging
from html import escape

import requests
from bs4 import BeautifulSoup

from .enhanced_formatter import split_subpoints

MAX_TELEGRAM_MESSAGE_LENGTH = 4096


def _format_item_plain(
    index: int,
    text: str,
    score,
    label: str,
    url: str | None = None,
) -> list[str]:
    """Return plain-text lines for console output."""
    parts = split_subpoints(text)
    if isinstance(score, float):
        score_text = f"{score:.2f}"
    else:
        score_text = str(score)
    if not parts:
        base = [f"{index}. {text} ({label}: {score_text})"]
        if url:
            base.append(f"Ссылка: {url}")
        return base

    lines = [f"{index}. {parts[0]} ({label}: {score_text})"]
    for bullet in parts[1:]:
        lines.append(f"   - {bullet}")
    if url:
        lines.append(f"Ссылка: {url}")
    return lines


def _strip_html(formatted: str | None) -> str:
    if not formatted:
        return ""
    soup = BeautifulSoup(formatted, "html.parser")
    return soup.get_text()


def _format_item_html(
    index: int,
    text: str,
    score,
    label: str,
    url: str | None = None,
    formatted: str | None = None,
) -> str:
    if formatted:
        body = formatted.strip()
    else:
        body = escape(text).replace("\n", "<br/>")
    parts = [f"<b>{index}.</b> {body}"]
    if isinstance(score, float):
        score_text = f"{score:.2f}"
    else:
        score_text = escape(str(score))
    parts.append(f"<i>{label}: {score_text}</i>")
    if url:
        parts.append(f"<a href=\"{escape(url)}\">Источник</a>")
    return "\n".join(parts)


def _print_news(top_news):
    metric = top_news[0].get("score_label", "Оценка") if top_news else "Оценка"
    header = f"Топ-{len(top_news)} новостей ({metric}):"
    lines = [header]
    for i, item in enumerate(top_news, 1):
        text = item.get("text", "")
        formatted = item.get("formatted")
        plain = _strip_html(formatted) if formatted else text
        score = item.get("score", 0.0)
        label = item.get("score_label", "Оценка")
        url = item.get("url")
        lines.extend(_format_item_plain(i, plain, score, label, url))
        lines.append("")
    print("\n".join(lines).strip())


def _split_into_chunks(lines, max_length):
    """
    Split a list of lines into chunks where each chunk is <= max_length characters.
    """
    chunks = []
    current_chunk = []
    current_length = 0

    for line in lines:
        # +1 for the newline
        line_length = len(line) + 1
        if current_length + line_length > max_length and current_chunk:
            chunks.append("\n".join(current_chunk))
            current_chunk = []
            current_length = 0

        current_chunk.append(line)
        current_length += line_length

    if current_chunk:
        chunks.append("\n".join(current_chunk))

    return chunks


def send_to_telegram(
    top_news, bot_token: str, chat_id: str, ranking_mode: str = "ai"
) -> None:
    """Send ranked news list to Telegram chat, or print to console if disabled."""
    if not bot_token or not chat_id:
        logging.info("Telegram sending disabled. Выводим новости в консоль")
        _print_news(top_news)
        return

    # Prepare all lines
    metric_desc = "AI" if ranking_mode == "ai" else "Просмотры"
    header = f"<b>Топ-{len(top_news)} новостей (метрика: {metric_desc}):</b>"
    lines = [header]
    for i, item in enumerate(top_news, 1):
        text = item.get("text", "")
        formatted = item.get("formatted")
        score = item.get("score", 0.0)
        label = item.get("score_label", "Оценка")
        url = item.get("url")
        lines.append(_format_item_html(i, text, score, label, url, formatted))
        lines.append("")

    message_chunks = _split_into_chunks(lines, MAX_TELEGRAM_MESSAGE_LENGTH)

    for chunk in message_chunks:
        try:
            resp = requests.post(
                f"https://api.telegram.org/bot{bot_token}/sendMessage",
                data={
                    "chat_id": chat_id,
                    "text": chunk,
                    "disable_web_page_preview": True,
                    "parse_mode": "HTML",
                },
            )
            if not resp.ok:
                logging.error(
                    "Не удалось отправить сообщение в Telegram: %s", resp.text
                )
        except Exception as e:
            logging.error("Ошибка при отправке сообщения в Telegram: %s", e)
