import argparse
import logging
import time
from datetime import datetime
from threading import Thread
from zoneinfo import ZoneInfo

from digest.processor import process_news
from digest.user_settings import all_user_settings
from digest.bot import main as bot_main

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def main(run_once: bool = False) -> None:
    def send_for_all_users():
        users = all_user_settings()
        if not users:
            logger.warning(
                "Нет зарегистрированных пользователей, используем значения по умолчанию"
            )
            process_news()
            return
        for user_id, sett in users.items():
            logger.info("Запуск обработки для пользователя %s: %s", user_id, sett)
            process_news(
                channels_list=sett.get("channels") or None,
                days=sett.get("days", 1),
                top_n=sett.get("top_n", 10),
                chat_id=str(sett.get("chat_id")),
                prompt=sett.get("prompt") or None,
                ranking_mode=sett.get("ranking_mode"),
                summary_enabled=sett.get("summary_enabled"),
            )

    if run_once:
        send_for_all_users()
        return

    def schedule_loop():
        logger.info("Запуск ежедневного расписания на 10:00 по Москве")
        moscow_tz = ZoneInfo("Europe/Moscow")
        while True:
            now = datetime.now(moscow_tz)
            if now.hour == 10 and now.minute == 0:
                send_for_all_users()
                time.sleep(60)
            time.sleep(30)

    Thread(target=schedule_loop, daemon=True).start()
    bot_main()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--once", action="store_true", help="Запустить сразу без ожидания расписания"
    )
    args = parser.parse_args()
    main(run_once=args.once)
