import os
import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from .channels import channels
from .fetcher import fetch_news
from .ranking import rank_news
from .telegram_sender import send_to_telegram
from .token import get_token

BOT_TOKEN = get_token()
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")


def process_news(
    channels_list=None,
    days: int = 1,
    top_n: int = 10,
    chat_id: str | None = None,
    prompt: str | None = None,
    ranking_mode: str | None = None,
    summary_enabled: bool | None = None,
):
    """Collect news, rank them and send to Telegram."""
    if channels_list is None:
        channels_list = channels

    logging.info(
        "Начало обработки: channels=%s days=%s top_n=%s chat_id=%s prompt=%s",
        channels_list,
        days,
        top_n,
        chat_id or CHAT_ID,
        (prompt or "важная новость о маркетинге для сферы HoReCa"),
    )

    end_date = datetime.now(ZoneInfo("Europe/Moscow")).date()
    start_date = end_date - timedelta(days=days - 1)
    all_news = []

    for channel in channels_list:
        channel_news = fetch_news(channel, start_date, end_date)
        all_news.extend(channel_news)

    logging.info(
        f"Всего собрано новостей за период {start_date} - {end_date}: {len(all_news)}"
    )

    if not all_news:
        logging.warning("Нет новостей для обработки.")
        return

    prompt = prompt or "важная новость о маркетинге для сферы HoReCa"

    mode = (ranking_mode or "ai").lower()
    if summary_enabled:
        logging.info("Режим AI сокращения отмечен пользователем, функция пока недоступна.")
    top_news = rank_news(all_news, prompt, top_n=top_n, mode=mode)

    logging.info(f"Топ-{top_n} новостей:")
    for i, item in enumerate(top_news, 1):
        news = item.get("text", "")
        score = item.get("score", 0.0)
        label = item.get("score_label", "Оценка")
        url = item.get("url")
        if label == "Оценка":
            score_text = f"{score:.2f}"
        else:
            score_text = str(int(score)) if isinstance(score, (int, float)) else str(score)
        if url:
            logging.info(f"{i}. {news} ({label}: {score_text}) — {url}")
        else:
            logging.info(f"{i}. {news} ({label}: {score_text})")

    send_to_telegram(top_news, BOT_TOKEN, chat_id or CHAT_ID, mode)
    logging.info("Отправка новостей завершена")
