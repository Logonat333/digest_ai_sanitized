import logging

from transformers import pipeline


def _get_text_and_url(item):
    if isinstance(item, dict):
        return item.get("text", ""), item.get("url")
    # fallback for string input
    return str(item), None


def _get_formatted(item):
    if isinstance(item, dict):
        return item.get("formatted")
    return None


def _get_views(item):
    if isinstance(item, dict):
        return item.get("views")
    return None


def rank_news(news_list, prompt, top_n: int = 10, mode: str = "ai"):
    """Rank news items using AI classification or view counts."""
    mode = (mode or "ai").lower()
    if mode == "views":
        scored_news = []
        for item in news_list:
            text, url = _get_text_and_url(item)
            if not text:
                continue
            formatted = _get_formatted(item)
            views = _get_views(item) or 0
            scored_news.append(
                {
                    "text": text,
                    "formatted": formatted,
                    "score": views,
                    "score_label": "Просмотры",
                    "url": url,
                    "views": views,
                }
            )
        scored_news.sort(key=lambda x: x["score"], reverse=True)
        logging.info("Ранжирование по просмотрам завершено")
        return scored_news[:top_n]

    logging.info("Инициализация модели zero-shot классификации...")
    try:
        classifier = pipeline(
            "zero-shot-classification", model="facebook/bart-large-mnli"
        )
    except RuntimeError as e:
        logging.error(
            "Не удалось инициализировать модель: %s. "
            "Убедитесь, что установлен PyTorch или TensorFlow.",
            e,
        )
        raise
    scored_news = []
    candidate_labels = [prompt]
    for item in news_list:
        text, url = _get_text_and_url(item)
        formatted = _get_formatted(item)
        views = _get_views(item)
        if not text:
            continue
        try:
            result = classifier(text, candidate_labels)
            score = result["scores"][0]
            scored_news.append(
                {
                    "text": text,
                    "formatted": formatted,
                    "score": score,
                    "score_label": "Оценка",
                    "url": url,
                    "views": views,
                }
            )
        except Exception as e:
            logging.error(f"Ошибка при классификации новости: {e}")

    scored_news.sort(key=lambda x: x["score"], reverse=True)
    logging.info("Классификация завершена")
    return scored_news[:top_n]
