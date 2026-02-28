import json
import logging
from pathlib import Path
from typing import Any, Dict

# Путь к файлу хранения настроек
SETTINGS_FILE = Path("user_settings.json")


def default_settings() -> Dict[str, Any]:
    """Вернуть новый словарь настроек с значениями по умолчанию."""
    return {
        "channels": [],
        "top_n": 10,
        "days": 1,
        "frequency_days": 1,  # периодичность рассылки (в днях)
        "prompt": "важная новость о маркетинге для сферы HoReCa",
        "chat_id": None,
        "custom_channels": [],
        "is_configured": False,
        "ranking_mode": "ai",
        "summary_enabled": False,
    }


# Значения по умолчанию
DEFAULT_SETTINGS: Dict[str, Any] = default_settings()


def load_settings() -> Dict[str, Any]:
    """Загрузить все настройки из файла."""
    if SETTINGS_FILE.exists():
        with SETTINGS_FILE.open("r", encoding="utf-8") as f:
            try:
                return json.load(f)
            except Exception:
                logging.error(
                    "Не удалось прочитать файл настроек, возвращаем пустой словарь"
                )
                return {}
    return {}


def save_settings(data: Dict[str, Any]) -> None:
    """Сохранить все настройки в файл."""
    with SETTINGS_FILE.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def get_user_settings(user_id: int) -> Dict[str, Any]:
    """Получить настройки пользователя, заполнив отсутствующие поля значениями по умолчанию."""
    data = load_settings()
    stored = data.get(str(user_id))
    settings = default_settings()
    if stored:
        settings.update(stored)
    return settings


def update_user_settings(user_id: int, **kwargs) -> Dict[str, Any]:
    """Обновить настройки пользователя и сохранить их."""
    data = load_settings()
    uid = str(user_id)
    settings = data.get(uid, default_settings())
    settings.update(kwargs)
    data[uid] = settings
    save_settings(data)
    logging.info("Обновлены настройки для пользователя %s: %s", uid, kwargs)
    return settings


def all_user_settings() -> Dict[str, Any]:
    """Вернуть настройки всех пользователей."""
    return load_settings()
