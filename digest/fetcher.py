import logging
import re
from datetime import datetime

import requests
from bs4 import BeautifulSoup

ALLOWED_TAGS = {
    "b",
    "strong",
    "i",
    "em",
    "u",
    "s",
    "del",
    "code",
    "pre",
    "blockquote",
    "ul",
    "ol",
    "li",
    "a",
}
ALLOWED_ATTRS = {"a": {"href"}}


def _parse_views(text: str | None) -> int | None:
    if not text:
        return None
    value = text.strip().replace(" ", "")
    if not value:
        return None
    multiplier = 1
    if value[-1] in {"K", "k"}:
        multiplier = 1000
        value = value[:-1]
    elif value[-1] in {"M", "m"}:
        multiplier = 1_000_000
        value = value[:-1]
    value = value.replace(",", ".")
    try:
        return int(float(value) * multiplier)
    except ValueError:
        return None


def _sanitize_html_for_telegram(text_div) -> str | None:
    """Convert Telegram post HTML into safe subset allowed by Telegram."""
    raw_html = text_div.decode_contents()
    soup = BeautifulSoup(raw_html, "html.parser")

    # Convert <br> to newline placeholders; Telegram HTML treats \n as line break
    for br in soup.find_all("br"):
        br.replace_with("\n")

    # Flatten paragraph-like containers while preserving spacing
    for tag_name in ("p", "div"):
        for tag in soup.find_all(tag_name):
            tag.insert_before("\n\n")
            tag.unwrap()

    # Clean all tags keeping only allowed ones
    for tag in list(soup.find_all(True)):
        if tag.name not in ALLOWED_TAGS:
            tag.unwrap()
            continue
        allowed_attrs = ALLOWED_ATTRS.get(tag.name, set())
        for attr in list(tag.attrs):
            if attr not in allowed_attrs:
                del tag[attr]
        if tag.name == "a":
            href = tag.get("href", "").strip()
            if not href:
                tag.unwrap()
                continue
            if href.startswith("//"):
                href = f"https:{href}"
            tag["href"] = href

    sanitized = str(soup).strip()
    if not sanitized:
        return None
    # Collapse multiple blank lines
    sanitized = re.sub(r"(\n\s*){3,}", "\n\n", sanitized)
    return sanitized


def fetch_news(channel_name: str, start_date, end_date):
    """Return list of dicts {text, url} for posts in date range."""
    logging.info(
        "Запрос канала %s за период %s - %s",
        channel_name,
        start_date,
        end_date,
    )
    url = f"https://t.me/s/{channel_name}"
    news_list = []
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
    except Exception as e:
        logging.error(f"Ошибка при запросе {url}: {e}")
        return news_list

    try:
        soup = BeautifulSoup(response.content, "html.parser")
        messages = soup.find_all("div", class_="tgme_widget_message")
        logging.info(f"Канал {channel_name}: найдено сообщений {len(messages)}")
        for msg in messages:
            text_div = msg.find("div", class_="tgme_widget_message_text")
            if not text_div:
                continue
            text = text_div.get_text(strip=True)
            formatted = _sanitize_html_for_telegram(text_div)
            views_span = msg.find("span", class_="tgme_widget_message_views")
            views = _parse_views(views_span.get_text(strip=True)) if views_span else None

            # Extract per-message direct URL (https://t.me/<channel>/<id>)
            url = None
            date_link = msg.find("a", class_="tgme_widget_message_date")
            if date_link and date_link.has_attr("href"):
                href = date_link["href"]
                # drop query params like ?single
                url = href.split("?")[0]
                if url and not url.startswith("http"):
                    url = f"https://t.me{url}"

            time_tag = msg.find("time", class_="time")
            if time_tag and time_tag.has_attr("datetime"):
                dt_str = time_tag["datetime"]
                try:
                    pub_datetime = datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
                except Exception as pe:
                    logging.error(
                        f"Ошибка парсинга даты '{dt_str}' на канале {channel_name}: {pe}"
                    )
                    continue
                if start_date <= pub_datetime.date() <= end_date:
                    news_list.append(
                        {
                            "text": text,
                            "url": url,
                            "formatted": formatted,
                            "views": views,
                        }
                    )
            else:
                logging.warning(
                    f"Не найден элемент времени для сообщения на канале {channel_name}. Используется указанная дата"
                )
                news_list.append(
                    {
                        "text": text,
                        "url": url,
                        "formatted": formatted,
                        "views": views,
                    }
                )
    except Exception as e:
        logging.error(f"Ошибка обработки содержимого {url}: {e}")

    logging.info(
        f"Канал {channel_name}: получено новостей за период {start_date} - {end_date}: {len(news_list)}"
    )
    return news_list
