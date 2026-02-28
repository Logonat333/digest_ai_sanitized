# Digest AI

## English

Digest AI is a Python service that collects posts from public Telegram channels, ranks them, and sends a digest to Telegram (or prints to console if Telegram delivery is not configured).

### Key Features

- Collects channel posts from `https://t.me/s/<channel>`.
- Filters messages by selected date range.
- Supports two ranking modes:
- `ai`: relevance ranking via zero-shot classification (`facebook/bart-large-mnli`).
- `views`: ranking by Telegram view count.
- Sends formatted top-N results to Telegram.
- Includes a Telegram bot for user-level configuration.

### Tech Stack

- Python 3.11+
- `python-telegram-bot`
- `transformers` + PyTorch
- `requests` + `beautifulsoup4`

### Security

- Never commit secrets (`.env`, tokens, API keys, local state files).
- Keep `bot_token.txt`, `openai_api_key.txt`, and `user_settings.json` local only.
- Use environment variables or CI/CD secrets for production.

## Русский

Digest AI это Python-сервис для сбора новостей из публичных Telegram-каналов, их ранжирования и отправки дайджеста в Telegram (или вывода в консоль, если отправка не настроена).

### Основные возможности

- Собирает посты из `https://t.me/s/<channel>`.
- Фильтрует сообщения по выбранному периоду дат.
- Поддерживает два режима ранжирования:
- `ai`: оценка релевантности через zero-shot классификацию (`facebook/bart-large-mnli`).
- `views`: сортировка по количеству просмотров в Telegram.
- Отправляет форматированный топ-N новостей в Telegram.
- Включает Telegram-бота для настройки параметров по пользователям.

### Технологии

- Python 3.11+
- `python-telegram-bot`
- `transformers` + PyTorch
- `requests` + `beautifulsoup4`

### Безопасность

- Не коммитьте секреты (`.env`, токены, API-ключи, локальные state-файлы).
- Файлы `bot_token.txt`, `openai_api_key.txt` и `user_settings.json` должны оставаться только локальными.
- Для production используйте переменные окружения и секреты CI/CD.
