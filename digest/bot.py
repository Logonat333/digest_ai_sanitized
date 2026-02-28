import logging
import re

from .token import get_token
from telegram import Update, BotCommand, ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    ConversationHandler,
    filters,
)

from .processor import process_news
from .user_settings import get_user_settings, update_user_settings

BOT_TOKEN = get_token()

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

async def _post_init(app) -> None:
    """Register bot command list for native Telegram command menu."""
    await app.bot.set_my_commands(
        [
            BotCommand("start", "Запуск и показ меню"),
            BotCommand("channels", "Меню управления каналами"),
            BotCommand("setup", "Пошаговая настройка"),
            BotCommand("addchannel", "Добавить каналы через пробел"),
            BotCommand("settop", "Сколько новостей выводить"),
            BotCommand("setdays", "Период сбора новостей (в днях)"),
            BotCommand("setprompt", "Настроить промт для отбора"),
            BotCommand("info", "Показать текущие настройки"),
            BotCommand("news", "Получить подборку сейчас"),
            BotCommand("menu", "Показать список команд"),
        ]
    )


# --- Пошаговая настройка и управление подборками (ConversationHandler) ---
(
    SET_DAYS,
    SET_PERIODICITY,
    SET_TOP_N,
    SET_PROMPT,
    SET_RANKING_MODE,
    SET_SUMMARY,
    SET_PRESET,
    CH_MENU,
    CH_ADD,
    CUSTOM_CREATE_INPUT,
    CUSTOM_MANAGE_CHOICE,
    CUSTOM_MANAGE_ADD,
    CUSTOM_MANAGE_REMOVE,
    CUSTOM_MANAGE_CONFIRM,
) = range(14)

SUPPLIERS_PRESET_CHANNELS = [
    "kurilkarestoratorov",
    "HoReCaGO_school_Rostov",
    "dmitry_levitsky",
    "juristvrestorane",
    "NeRestorani",
    "the_restorator",
    "endorestorator",
    "foodtechonline",
    "streamcoffeelive",
    "iiko_russia",
    "Baza_Restoratora",
    "rkeeper_team",
    "helprestaurant",
]

DEFAULT_PROMPT = "важная новость о маркетинге для сферы HoReCa"

BTN_START_SETUP = "Начать настройку"
BTN_CHANGE_SETTINGS = "Изменить настройки"
BTN_CREATE_CUSTOM = "Создать свою подборку"
BTN_MANAGE_CUSTOM = "Управлять своей подборкой"
BTN_SHOW_SETTINGS = "Показать текущие настройки"
BTN_GET_NEWS = "Получить новости"
BTN_ADD_CHANNELS = "Добавить каналы"
BTN_REMOVE_CHANNELS = "Удалить каналы"
BTN_DONE = "Готово"
BTN_YES = "Да"
BTN_NO = "Нет"
BTN_CANCEL = "Отмена"
BTN_PROMPT_KEEP = "Сохранить промт"
BTN_RANKING_AI = "AI Определение"
BTN_RANKING_VIEWS = "Количество просмотров"
BTN_SUMMARY_ENABLE = "Включить"
BTN_SUMMARY_DISABLE = "Отключить"


def _start_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        [[KeyboardButton(BTN_START_SETUP)]],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


def _days_keyboard(include_cancel: bool = False) -> ReplyKeyboardMarkup:
    rows = [
        [KeyboardButton("1 день"), KeyboardButton("3 дня")],
        [KeyboardButton("7 дней"), KeyboardButton("30 дней")],
    ]
    if include_cancel:
        rows.append([KeyboardButton(BTN_CANCEL)])
    return ReplyKeyboardMarkup(rows, resize_keyboard=True, one_time_keyboard=True)


def _periodicity_keyboard(include_cancel: bool = False) -> ReplyKeyboardMarkup:
    rows = [
        [KeyboardButton("Ежедневно"), KeyboardButton("Раз в 3 дня")],
        [KeyboardButton("Еженедельно"), KeyboardButton("Ежемесячно")],
    ]
    if include_cancel:
        rows.append([KeyboardButton(BTN_CANCEL)])
    return ReplyKeyboardMarkup(rows, resize_keyboard=True, one_time_keyboard=True)


def _top_keyboard(include_cancel: bool = False) -> ReplyKeyboardMarkup:
    rows = [
        [KeyboardButton("5"), KeyboardButton("10")],
        [KeyboardButton("15"), KeyboardButton("20")],
    ]
    if include_cancel:
        rows.append([KeyboardButton(BTN_CANCEL)])
    return ReplyKeyboardMarkup(rows, resize_keyboard=True, one_time_keyboard=True)


PRESET_LABELS = [
    "• Новости IT в HoReCa",
    "• Новости топ-ресторанов и отелей",
    "• Новости рынка поставщиков",
    "• Тренды и аналитика HoReCa",
]

PRESET_CHANNELS = {
    label: list(SUPPLIERS_PRESET_CHANNELS) for label in PRESET_LABELS
}


def _prompt_keyboard(include_cancel: bool = False) -> ReplyKeyboardMarkup:
    rows = [[KeyboardButton(BTN_PROMPT_KEEP)]]
    if include_cancel:
        rows.append([KeyboardButton(BTN_CANCEL)])
    return ReplyKeyboardMarkup(rows, resize_keyboard=True, one_time_keyboard=True)


def _ranking_keyboard(include_cancel: bool = False) -> ReplyKeyboardMarkup:
    rows = [[KeyboardButton(BTN_RANKING_AI), KeyboardButton(BTN_RANKING_VIEWS)]]
    if include_cancel:
        rows.append([KeyboardButton(BTN_CANCEL)])
    return ReplyKeyboardMarkup(rows, resize_keyboard=True, one_time_keyboard=True)


def _summary_keyboard(include_cancel: bool = False) -> ReplyKeyboardMarkup:
    rows = [[KeyboardButton(BTN_SUMMARY_ENABLE), KeyboardButton(BTN_SUMMARY_DISABLE)]]
    if include_cancel:
        rows.append([KeyboardButton(BTN_CANCEL)])
    return ReplyKeyboardMarkup(rows, resize_keyboard=True, one_time_keyboard=True)


def _preset_keyboard(include_cancel: bool = False) -> ReplyKeyboardMarkup:
    rows = [
        [KeyboardButton(PRESET_LABELS[0]), KeyboardButton(PRESET_LABELS[1])],
        [KeyboardButton(PRESET_LABELS[2]), KeyboardButton(PRESET_LABELS[3])],
    ]
    if include_cancel:
        rows.append([KeyboardButton(BTN_CANCEL)])
    return ReplyKeyboardMarkup(rows, resize_keyboard=True, one_time_keyboard=True)


def _main_menu_keyboard(has_custom: bool) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        [
            [KeyboardButton(BTN_GET_NEWS)],
            [KeyboardButton(BTN_CHANGE_SETTINGS), KeyboardButton(BTN_CREATE_CUSTOM)],
            [KeyboardButton(BTN_MANAGE_CUSTOM), KeyboardButton(BTN_SHOW_SETTINGS)],
        ],
        resize_keyboard=True,
    )


def _cancel_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup([[KeyboardButton(BTN_CANCEL)]], resize_keyboard=True)


def _yes_no_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        [[KeyboardButton(BTN_YES), KeyboardButton(BTN_NO)]], resize_keyboard=True
    )


def _custom_manage_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        [
            [KeyboardButton(BTN_ADD_CHANNELS), KeyboardButton(BTN_REMOVE_CHANNELS)],
            [KeyboardButton(BTN_DONE)],
        ],
        resize_keyboard=True,
    )


def _menu_markup(settings) -> ReplyKeyboardMarkup:
    return (
        _main_menu_keyboard(bool(settings.get("custom_channels")))
        if settings.get("is_configured")
        else _start_keyboard()
    )


async def setup_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    settings = get_user_settings(update.effective_user.id)
    allow_cancel = bool(settings.get("is_configured"))
    context.user_data["setup_allow_cancel"] = allow_cancel
    await update.message.reply_text(
        "1️⃣ За какой период выводить новости?",
        reply_markup=_days_keyboard(allow_cancel),
    )
    return SET_DAYS


async def setup_days_choice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    mapping = {
        "1 день": 1,
        "3 дня": 3,
        "7 дней": 7,
        "30 дней": 30,
    }
    choice = (update.message.text or "").strip()
    if choice == BTN_CANCEL and context.user_data.get("setup_allow_cancel"):
        return await setup_cancel(update, context)
    days = mapping.get(choice)
    if days is None:
        await update.message.reply_text(
            "Пожалуйста, выберите один из вариантов",
            reply_markup=_days_keyboard(context.user_data.get("setup_allow_cancel")),
        )
        return SET_DAYS
    update_user_settings(update.effective_user.id, days=days)
    await update.message.reply_text(
        "2️⃣ Как часто присылать подборку новостей?",
        reply_markup=_periodicity_keyboard(context.user_data.get("setup_allow_cancel")),
    )
    return SET_PERIODICITY


async def setup_periodicity_choice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    mapping = {
        "Ежедневно": 1,
        "Раз в 3 дня": 3,
        "Еженедельно": 7,
        "Ежемесячно": 30,
    }
    choice = (update.message.text or "").strip()
    if choice == BTN_CANCEL and context.user_data.get("setup_allow_cancel"):
        return await setup_cancel(update, context)
    frequency = mapping.get(choice)
    if frequency is None:
        await update.message.reply_text(
            "Пожалуйста, выберите один из вариантов",
            reply_markup=_periodicity_keyboard(context.user_data.get("setup_allow_cancel")),
        )
        return SET_PERIODICITY
    update_user_settings(update.effective_user.id, frequency_days=frequency)
    await update.message.reply_text(
        "3️⃣ Сколько новостей включать в рассылку?",
        reply_markup=_top_keyboard(context.user_data.get("setup_allow_cancel")),
    )
    return SET_TOP_N


async def setup_top_choice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    mapping = {"5": 5, "10": 10, "15": 15, "20": 20}
    choice = (update.message.text or "").strip()
    if choice == BTN_CANCEL and context.user_data.get("setup_allow_cancel"):
        return await setup_cancel(update, context)
    top_n = mapping.get(choice)
    if top_n is None:
        await update.message.reply_text(
            "Пожалуйста, выберите один из вариантов",
            reply_markup=_top_keyboard(context.user_data.get("setup_allow_cancel")),
        )
        return SET_TOP_N
    update_user_settings(update.effective_user.id, top_n=top_n)
    settings = get_user_settings(update.effective_user.id)
    current_prompt = settings.get("prompt") or DEFAULT_PROMPT
    await update.message.reply_text(
        "4️⃣ Настроить промт\n"
        f"Текущий промт:\n{current_prompt}\n\n"
        "Отправьте новый текст промта или нажмите 'Сохранить промт'.",
        reply_markup=_prompt_keyboard(context.user_data.get("setup_allow_cancel")),
    )
    return SET_PROMPT


async def setup_prompt_choice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (update.message.text or "").strip()
    if text == BTN_CANCEL and context.user_data.get("setup_allow_cancel"):
        return await setup_cancel(update, context)
    settings = get_user_settings(update.effective_user.id)
    if text == BTN_PROMPT_KEEP or not text:
        prompt_value = settings.get("prompt") or DEFAULT_PROMPT
        update_user_settings(update.effective_user.id, prompt=prompt_value)
        await update.message.reply_text("Промт сохранён.")
    else:
        update_user_settings(update.effective_user.id, prompt=text)
        await update.message.reply_text("Промт обновлён.")
    await update.message.reply_text(
        "5️⃣ Принцип определения ТОП Новостей",
        reply_markup=_ranking_keyboard(context.user_data.get("setup_allow_cancel")),
    )
    return SET_RANKING_MODE


async def setup_ranking_choice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (update.message.text or "").strip()
    if text == BTN_CANCEL and context.user_data.get("setup_allow_cancel"):
        return await setup_cancel(update, context)
    if text == BTN_RANKING_AI:
        update_user_settings(update.effective_user.id, ranking_mode="ai")
        await update.message.reply_text("Выбран режим AI определение топа.")
    elif text == BTN_RANKING_VIEWS:
        update_user_settings(update.effective_user.id, ranking_mode="views")
        await update.message.reply_text(
            "Выбран режим по количеству просмотров. Новости будут сортироваться по популярности."
        )
    else:
        await update.message.reply_text(
            "Пожалуйста, выберите один из вариантов",
            reply_markup=_ranking_keyboard(context.user_data.get("setup_allow_cancel")),
        )
        return SET_RANKING_MODE
    await update.message.reply_text(
        "6️⃣ AI Сокращение\n"
        "Мы можем сокращать новости и отправлять краткие выводы со ссылкой на источник."
        "\nСейчас функция находится в разработке.\nВыберите: 'Включить' или 'Отключить'.",
        reply_markup=_summary_keyboard(context.user_data.get("setup_allow_cancel")),
    )
    return SET_SUMMARY


async def setup_summary_choice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (update.message.text or "").strip()
    if text == BTN_CANCEL and context.user_data.get("setup_allow_cancel"):
        return await setup_cancel(update, context)
    if text == BTN_SUMMARY_ENABLE:
        update_user_settings(update.effective_user.id, summary_enabled=True)
    elif text == BTN_SUMMARY_DISABLE:
        update_user_settings(update.effective_user.id, summary_enabled=False)
    else:
        await update.message.reply_text(
            "Пожалуйста, выберите один из вариантов",
            reply_markup=_summary_keyboard(context.user_data.get("setup_allow_cancel")),
        )
        return SET_SUMMARY
    await update.message.reply_text(
        "Функция AI сокращения временно недоступна, но мы запомнили ваш выбор.",
    )
    await update.message.reply_text(
        "7️⃣ Выберите готовую подборку",
        reply_markup=_preset_keyboard(context.user_data.get("setup_allow_cancel")),
    )
    return SET_PRESET


async def setup_preset_choice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    choice = (update.message.text or "").strip()
    user_id = update.effective_user.id
    if choice == BTN_CANCEL and context.user_data.get("setup_allow_cancel"):
        return await setup_cancel(update, context)
    channels_for_choice = PRESET_CHANNELS.get(choice)
    if channels_for_choice:
        preset_name = choice.lstrip("• ").strip()
        settings = update_user_settings(
            user_id,
            channels=list(channels_for_choice),
            is_configured=True,
        )
        context.user_data.pop("setup_allow_cancel", None)
        await update.message.reply_text(
            f"Настройка завершена! Подборка '{preset_name}' подключена.\n\n"
            "Нажмите кнопку 'Получить новости', чтобы получить подборку уже сейчас.",
            reply_markup=ReplyKeyboardRemove(),
        )
        await update.message.reply_text(
            "Главное меню",
            reply_markup=_menu_markup(settings)
        )
        return ConversationHandler.END
    await update.message.reply_text(
        "Пожалуйста, выберите одну из доступных подборок",
        reply_markup=_preset_keyboard(context.user_data.get("setup_allow_cancel")),
    )
    return SET_PRESET


async def setup_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    settings = get_user_settings(user_id)
    context.user_data.pop("setup_allow_cancel", None)
    await update.message.reply_text(
        "Настройка отменена",
        reply_markup=ReplyKeyboardRemove(),
    )
    await update.message.reply_text(
        "Главное меню" if settings.get("is_configured") else "Готовы начать заново?",
        reply_markup=_menu_markup(settings),
    )
    return ConversationHandler.END


def _normalize_channel_token(token: str) -> str | None:
    t = (token or "").strip()
    if not t:
        return None
    m = re.search(r"(?:https?://)?t\.me/(?:s/)?([A-Za-z0-9_]+)", t)
    if m:
        return m.group(1)
    if t.startswith("@"):
        t = t[1:]
    t = t.strip()
    return t or None


def _tokenize_channels(text: str) -> list[str]:
    """Split free-form channel list by commas, spaces or newlines."""
    return [tok for tok in re.split(r"[\s,;]+", (text or "").strip()) if tok]


async def channels_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    settings = get_user_settings(update.effective_user.id)
    channels = settings.get("channels", [])
    tracked = "\n".join(f"@{c}" for c in channels) if channels else "нет"
    await update.message.reply_text(
        "Мои каналы:\n"
        f"{tracked}\n\n"
        "Команды:\n"
        " • add @channel1 @channel2 — добавить\n"
        " • remove @channel1 @channel2 — удалить\n"
        " • done — выйти из меню"
    )
    return CH_MENU


async def channels_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (update.message.text or "").strip()
    lowered = text.lower()
    if lowered.startswith("add"):
        rest = text.partition(" ")[2]
        if rest:
            tokens = _tokenize_channels(rest)
            if not tokens:
                await update.message.reply_text(
                    "После команды перечислите каналы через пробел."
                )
                return CH_MENU
            settings = get_user_settings(update.effective_user.id)
            channels = settings.get("channels", [])
            added = []
            for tok in tokens:
                name = _normalize_channel_token(tok)
                if not name:
                    continue
                if name not in channels:
                    channels.append(name)
                    added.append(name)
            update_user_settings(update.effective_user.id, channels=channels)
            if added:
                await update.message.reply_text(
                    "Добавлены: " + ", ".join(f"@{c}" for c in added)
                )
            else:
                await update.message.reply_text("Новых каналов не добавлено")
            return await channels_start(update, context)
        await update.message.reply_text(
            "Отправьте каналы через пробел: ссылки t.me, @username или название"
        )
        return CH_ADD
    if lowered.startswith("remove"):
        rest = text.partition(" ")[2]
        if not rest:
            await update.message.reply_text(
                "После команды перечислите каналы через пробел."
            )
            return CH_MENU
        tokens = _tokenize_channels(rest)
        settings = get_user_settings(update.effective_user.id)
        channels = settings.get("channels", [])
        removed = []
        for tok in tokens:
            name = _normalize_channel_token(tok)
            if name in channels:
                channels = [c for c in channels if c != name]
                removed.append(name)
        update_user_settings(update.effective_user.id, channels=channels)
        if removed:
            await update.message.reply_text(
                "Удалены: " + ", ".join(f"@{c}" for c in removed)
            )
        else:
            await update.message.reply_text("Ни один из указанных каналов не найден")
        return await channels_start(update, context)
    if lowered in {"done", "назад", "back"}:
        await update.message.reply_text("Выход из меню каналов")
        return ConversationHandler.END
    await update.message.reply_text(
        "Используйте команды add, remove или done."
    )
    return CH_MENU


async def channels_add(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text or ""
    if text.strip().lower() in {"done", "назад", "back"}:
        return await channels_start(update, context)
    tokens = _tokenize_channels(text)
    if not tokens:
        await update.message.reply_text("Отправьте хотя бы один канал или напишите 'done'")
        return CH_ADD
    settings = get_user_settings(update.effective_user.id)
    channels = settings.get("channels", [])
    added = []
    for tok in tokens:
        name = _normalize_channel_token(tok)
        if not name:
            continue
        if name not in channels:
            channels.append(name)
            added.append(name)
    update_user_settings(update.effective_user.id, channels=channels)
    if added:
        await update.message.reply_text(
            "Добавлены: " + ", ".join(f"@{c}" for c in added)
        )
    else:
        await update.message.reply_text("Новых каналов не добавлено")
    return await channels_start(update, context)


async def custom_create_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    settings = get_user_settings(update.effective_user.id)
    custom = settings.get("custom_channels") or []
    if custom:
        tracked = "\n".join(f"@{c}" for c in custom)
        await update.message.reply_text(
            "Своя подборка уже создана:\n"
            f"{tracked}\n\nВыберите действие для управления.",
            reply_markup=_custom_manage_keyboard(),
        )
        return CUSTOM_MANAGE_CHOICE
    await update.message.reply_text(
        "Отправьте каналы через пробел (можно в формате @channel или ссылки на t.me).",
        reply_markup=_cancel_keyboard(),
    )
    return CUSTOM_CREATE_INPUT


def _extract_channels(tokens: list[str]) -> list[str]:
    result: list[str] = []
    for tok in tokens:
        name = _normalize_channel_token(tok)
        if not name:
            continue
        if name not in result:
            result.append(name)
    return result


async def custom_create_receive(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (update.message.text or "").strip()
    if text == BTN_CANCEL:
        settings = get_user_settings(update.effective_user.id)
        await update.message.reply_text(
            "Создание подборки отменено",
            reply_markup=_menu_markup(settings),
        )
        return ConversationHandler.END
    tokens = _tokenize_channels(text)
    channels = _extract_channels(tokens)
    if not channels:
        await update.message.reply_text(
            "Не удалось распознать каналы. Попробуйте ещё раз.",
            reply_markup=_cancel_keyboard(),
        )
        return CUSTOM_CREATE_INPUT
    settings = update_user_settings(
        update.effective_user.id,
        custom_channels=channels,
        channels=channels,
        is_configured=True,
    )
    tracked = "\n".join(f"@{c}" for c in channels)
    await update.message.reply_text(
        "Ваша подборка создана:\n"
        f"{tracked}",
        reply_markup=_menu_markup(settings),
    )
    return ConversationHandler.END


async def custom_manage_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    settings = get_user_settings(update.effective_user.id)
    custom = settings.get("custom_channels") or []
    if not custom:
        await update.message.reply_text(
            "У вас пока нет собственной подборки. Создать её?",
            reply_markup=_yes_no_keyboard(),
        )
        return CUSTOM_MANAGE_CONFIRM
    tracked = "\n".join(f"@{c}" for c in custom)
    await update.message.reply_text(
        "Текущая подборка:\n"
        f"{tracked}\n\nВыберите действие.",
        reply_markup=_custom_manage_keyboard(),
    )
    return CUSTOM_MANAGE_CHOICE


async def custom_manage_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (update.message.text or "").strip()
    if text == BTN_YES:
        return await custom_create_start(update, context)
    if text == BTN_NO:
        settings = get_user_settings(update.effective_user.id)
        await update.message.reply_text(
            "Хорошо! Если захотите, можно создать подборку позже.",
            reply_markup=_menu_markup(settings),
        )
        return ConversationHandler.END
    await update.message.reply_text(
        "Пожалуйста, выберите 'Да' или 'Нет'.",
        reply_markup=_yes_no_keyboard(),
    )
    return CUSTOM_MANAGE_CONFIRM


async def custom_manage_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (update.message.text or "").strip()
    user_id = update.effective_user.id
    settings = get_user_settings(user_id)
    custom = settings.get("custom_channels") or []
    if text == BTN_ADD_CHANNELS:
        await update.message.reply_text(
            "Укажите каналы для добавления через пробел.",
            reply_markup=_cancel_keyboard(),
        )
        return CUSTOM_MANAGE_ADD
    if text == BTN_REMOVE_CHANNELS:
        if not custom:
            await update.message.reply_text(
                "Подборка пуста. Сначала добавьте каналы.",
                reply_markup=_custom_manage_keyboard(),
            )
            return CUSTOM_MANAGE_CHOICE
        tracked = "\n".join(f"@{c}" for c in custom)
        await update.message.reply_text(
            "Укажите каналы для удаления через пробел.\n"
            f"Сейчас в подборке:\n{tracked}",
            reply_markup=_cancel_keyboard(),
        )
        return CUSTOM_MANAGE_REMOVE
    if text in {BTN_DONE, BTN_CANCEL}:
        await update.message.reply_text(
            "Возвращаю в главное меню.",
            reply_markup=_menu_markup(settings),
        )
        return ConversationHandler.END
    await update.message.reply_text(
        "Выберите действие из меню ниже.",
        reply_markup=_custom_manage_keyboard(),
    )
    return CUSTOM_MANAGE_CHOICE


async def custom_manage_add(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (update.message.text or "").strip()
    if text == BTN_CANCEL:
        return await custom_manage_start(update, context)
    tokens = _tokenize_channels(text)
    additions = _extract_channels(tokens)
    if not additions:
        await update.message.reply_text(
            "Не удалось распознать каналы. Попробуйте ещё раз.",
            reply_markup=_cancel_keyboard(),
        )
        return CUSTOM_MANAGE_ADD
    settings = get_user_settings(update.effective_user.id)
    custom = settings.get("custom_channels") or []
    added = []
    for ch in additions:
        if ch not in custom:
            custom.append(ch)
            added.append(ch)
    update_user_settings(
        update.effective_user.id,
        custom_channels=custom,
        channels=custom,
        is_configured=True,
    )
    if added:
        await update.message.reply_text(
            "Добавлены: " + ", ".join(f"@{c}" for c in added)
        )
    else:
        await update.message.reply_text("Все указанные каналы уже есть в подборке")
    return await custom_manage_start(update, context)


async def custom_manage_remove(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (update.message.text or "").strip()
    if text == BTN_CANCEL:
        return await custom_manage_start(update, context)
    tokens = _tokenize_channels(text)
    removals = _extract_channels(tokens)
    if not removals:
        await update.message.reply_text(
            "Не удалось распознать каналы. Попробуйте ещё раз.",
            reply_markup=_cancel_keyboard(),
        )
        return CUSTOM_MANAGE_REMOVE
    settings = get_user_settings(update.effective_user.id)
    custom = settings.get("custom_channels") or []
    new_custom = [ch for ch in custom if ch not in removals]
    removed = [ch for ch in custom if ch in removals]
    update_user_settings(
        update.effective_user.id,
        custom_channels=new_custom,
        channels=new_custom,
        is_configured=True,
    )
    if removed:
        await update.message.reply_text(
            "Удалены: " + ", ".join(f"@{c}" for c in removed)
        )
    else:
        await update.message.reply_text("Ни один из указанных каналов не найден")
    return await custom_manage_start(update, context)


async def custom_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    settings = get_user_settings(update.effective_user.id)
    await update.message.reply_text(
        "Действие отменено",
        reply_markup=_menu_markup(settings),
    )
    return ConversationHandler.END


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    logger.info(
        "Command /start from user %s in chat %s",
        update.effective_user.id,
        update.effective_chat.id,
    )
    settings = update_user_settings(
        update.effective_user.id,
        chat_id=str(update.effective_chat.id),
    )
    welcome_text = (
        "Привет! 👋\n\n"
        "Я — твой персональный помощник по новостям из мира HoReCa.\n\n"
        "Чтобы настроить подборку под себя, ответь на несколько вопросов:\n"
        "1️⃣ За какой период выводить новости (1 день, 3 дня, 7 дней и 30 дней)\n"
        "2️⃣ С какой периодичностью присылать подборку (1 день, 3 дня, 7 дней и 30 дней)\n"
        "3️⃣ Сколько новостей включать в рассылку (5, 10,15 или 20)\n"
        "4️⃣ Настроить промт\n"
        "5️⃣ Принцип определения ТОП Новостей\n"
        "6️⃣ AI Сокращение\n"
        "7️⃣ Выберите готовую подборку:\n\n"
        " • Новости IT в HoReCa\n"
        " • Новости топ-ресторанов и отелей\n"
        " • Новости рынка поставщиков\n"
        " • Тренды и аналитика HoReCa\n\n"
        "После настройки я буду регулярно присылать тебе свежие и актуальные материалы 🚀"
    )

    if settings.get("is_configured"):
        await update.message.reply_text(
            "Главное меню",
            reply_markup=_menu_markup(settings),
        )
    else:
        await update.message.reply_text(
            welcome_text + "\n\nГотовы начать? Нажмите 'Начать настройку'.",
            reply_markup=_start_keyboard(),
        )


async def menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    settings = get_user_settings(update.effective_user.id)
    await update.message.reply_text(
        "Доступные команды:\n"
        "/setup — пошаговая настройка\n"
        "/channels — управление каналами\n"
        "/addchannel <каналы> — добавить каналы\n"
        "/settop <n> — сколько новостей выводить\n"
        "/setdays <d> — период сбора новостей\n"
        "/setprompt <текст> — обновить промт\n"
        "/info — показать текущие настройки\n"
        "/news — получить подборку",
        reply_markup=_menu_markup(settings),
    )


async def addchannel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    logger.info(
        "Command /addchannel from user %s args=%s",
        update.effective_user.id,
        context.args,
    )
    text = update.message.text or ""
    rest = text.partition(" ")[2]
    if not rest:
        await update.message.reply_text("Укажите имя канала после команды")
        return
    raw_channels = _tokenize_channels(rest)
    settings = get_user_settings(update.effective_user.id)
    added = []
    for ch in raw_channels:
        name = _normalize_channel_token(ch)
        if not name:
            continue
        if name not in settings["channels"]:
            settings["channels"].append(name)
            added.append(name)
    update_user_settings(update.effective_user.id, channels=settings["channels"])
    if added:
        added_list = ", ".join(f"@{c}" for c in added)
        response = f"Добавлены каналы: {added_list}"
    else:
        response = "Все указанные каналы уже добавлены"
    tracked = "\n".join(f"@{c}" for c in settings["channels"])
    await update.message.reply_text(
        f"{response}\n\nВот список каналов которые вы отслеживаете:\n{tracked}"
    )


async def settop(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    logger.info(
        "Command /settop from user %s args=%s",
        update.effective_user.id,
        context.args,
    )
    if not context.args:
        await update.message.reply_text("Укажите число новостей")
        return
    try:
        n = int(context.args[0])
    except ValueError:
        await update.message.reply_text("Неверное число")
        return
    update_user_settings(update.effective_user.id, top_n=n)
    await update.message.reply_text(f"Количество новостей: {n}")


async def setdays(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    logger.info(
        "Command /setdays from user %s args=%s",
        update.effective_user.id,
        context.args,
    )
    if not context.args:
        await update.message.reply_text("Укажите период в днях")
        return
    try:
        d = int(context.args[0])
    except ValueError:
        await update.message.reply_text("Неверное число")
        return
    update_user_settings(update.effective_user.id, days=d)
    await update.message.reply_text(f"Период сбора: {d} дн.")


async def info(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Отправить пользователю текущие настройки."""
    logger.info(
        "Command /info from user %s",
        update.effective_user.id,
    )
    settings = get_user_settings(update.effective_user.id)
    channels = settings.get("channels", [])
    top_n = settings.get("top_n", 10)
    days = settings.get("days", 1)
    prompt = settings.get("prompt") or DEFAULT_PROMPT
    custom_channels = settings.get("custom_channels") or []
    ranking_mode = settings.get("ranking_mode", "ai")
    summary_enabled = settings.get("summary_enabled", False)
    if channels:
        tracked = "\n".join(f"@{c}" for c in channels)
    else:
        tracked = "нет"
    if custom_channels:
        custom = "\n".join(f"@{c}" for c in custom_channels)
    else:
        custom = "нет"
    await update.message.reply_text(
        "Текущие настройки:\n\n"
        "Каналы:\n"
        f"{tracked}\n\n"
        f"Период сбора: {days} дн\n\n"
        f"Количество новостей: {top_n}\n\n"
        f"Промт: {prompt}\n\n"
        f"Принцип определения ТОП Новостей: {'AI' if ranking_mode == 'ai' else 'Количество просмотров'}\n\n"
        f"AI Сокращение: {'Включено' if summary_enabled else 'Отключено'}\n\n"
        "Своя подборка:\n"
        f"{custom}",
        reply_markup=_menu_markup(settings),
    )


async def news(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    logger.info(
        "Command /news from user %s",
        update.effective_user.id,
    )
    settings = get_user_settings(update.effective_user.id)
    if not settings["channels"]:
        await update.message.reply_text("Добавьте каналы через /addchannel")
        return

    current_chat_id = str(update.effective_chat.id)
    # Обновляем сохранённый chat_id, если нужно
    if settings.get("chat_id") != current_chat_id:
        update_user_settings(update.effective_user.id, chat_id=current_chat_id)

    await update.message.reply_text("Собираю новости, подождите...")
    process_news(
        channels_list=settings["channels"],
        days=settings.get("days", 1),
        top_n=settings.get("top_n", 10),
        chat_id=str(settings.get("chat_id") or current_chat_id),
        prompt=settings.get("prompt"),
        ranking_mode=settings.get("ranking_mode"),
        summary_enabled=settings.get("summary_enabled"),
    )


async def setprompt(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    logger.info(
        "Command /setprompt from user %s",
        update.effective_user.id,
    )
    text = update.message.text or ""
    new_prompt = text.partition(" ")[2].strip()
    if not new_prompt:
        settings = get_user_settings(update.effective_user.id)
        current_prompt = settings.get("prompt") or DEFAULT_PROMPT
        await update.message.reply_text(
            "Текущий промт:\n"
            f"{current_prompt}\n\n"
            "Укажите текст промта после команды, например:\n"
            f"/setprompt {DEFAULT_PROMPT}"
        )
        return
    update_user_settings(update.effective_user.id, prompt=new_prompt)
    await update.message.reply_text(f"Промт обновлён: {new_prompt}")


def main() -> None:
    if not BOT_TOKEN:
        raise RuntimeError("Не задан TELEGRAM_BOT_TOKEN")
    logger.info("Starting Telegram bot")
    app = ApplicationBuilder().token(BOT_TOKEN).post_init(_post_init).build()

    app.add_handler(CommandHandler("start", start))
    # Channels management conversation (separate from setup)
    app.add_handler(
        ConversationHandler(
            entry_points=[CommandHandler("channels", channels_start)],
            states={
                CH_MENU: [MessageHandler(filters.TEXT & ~filters.COMMAND, channels_menu)],
                CH_ADD: [MessageHandler(filters.TEXT & ~filters.COMMAND, channels_add)],
            },
            fallbacks=[CommandHandler("menu", menu)],
        )
    )
    # Conversation for step-by-step setup — add before catch-all MessageHandler
    app.add_handler(
        ConversationHandler(
            entry_points=[
                CommandHandler("setup", setup_start),
                MessageHandler(
                    filters.TEXT
                    & ~filters.COMMAND
                    & filters.Regex(f"^({BTN_START_SETUP}|{BTN_CHANGE_SETTINGS})$"),
                    setup_start,
                ),
            ],
            states={
                SET_DAYS: [MessageHandler(filters.TEXT & ~filters.COMMAND, setup_days_choice)],
                SET_PERIODICITY: [
                    MessageHandler(
                        filters.TEXT & ~filters.COMMAND, setup_periodicity_choice
                    )
                ],
                SET_TOP_N: [MessageHandler(filters.TEXT & ~filters.COMMAND, setup_top_choice)],
                SET_PROMPT: [MessageHandler(filters.TEXT & ~filters.COMMAND, setup_prompt_choice)],
                SET_RANKING_MODE: [
                    MessageHandler(
                        filters.TEXT & ~filters.COMMAND, setup_ranking_choice
                    )
                ],
                SET_SUMMARY: [
                    MessageHandler(filters.TEXT & ~filters.COMMAND, setup_summary_choice)
                ],
                SET_PRESET: [MessageHandler(filters.TEXT & ~filters.COMMAND, setup_preset_choice)],
            },
            fallbacks=[CommandHandler("cancel", setup_cancel), CommandHandler("menu", menu)],
        )
    )
    app.add_handler(CommandHandler("addchannel", addchannel))
    app.add_handler(CommandHandler("settop", settop))
    app.add_handler(CommandHandler("setdays", setdays))
    app.add_handler(CommandHandler("setprompt", setprompt))
    app.add_handler(CommandHandler("info", info))
    app.add_handler(CommandHandler("news", news))
    app.add_handler(CommandHandler("menu", menu))
    app.add_handler(
        ConversationHandler(
            entry_points=[
                MessageHandler(
                    filters.TEXT
                    & ~filters.COMMAND
                    & filters.Regex(f"^{BTN_CREATE_CUSTOM}$"),
                    custom_create_start,
                ),
                MessageHandler(
                    filters.TEXT
                    & ~filters.COMMAND
                    & filters.Regex(f"^{BTN_MANAGE_CUSTOM}$"),
                    custom_manage_start,
                ),
            ],
            states={
                CUSTOM_CREATE_INPUT: [
                    MessageHandler(
                        filters.TEXT & ~filters.COMMAND, custom_create_receive
                    )
                ],
                CUSTOM_MANAGE_CONFIRM: [
                    MessageHandler(
                        filters.TEXT & ~filters.COMMAND, custom_manage_confirm
                    )
                ],
                CUSTOM_MANAGE_CHOICE: [
                    MessageHandler(
                        filters.TEXT & ~filters.COMMAND, custom_manage_menu
                    )
                ],
                CUSTOM_MANAGE_ADD: [
                    MessageHandler(
                        filters.TEXT & ~filters.COMMAND, custom_manage_add
                    )
                ],
                CUSTOM_MANAGE_REMOVE: [
                    MessageHandler(
                        filters.TEXT & ~filters.COMMAND, custom_manage_remove
                    )
                ],
            },
            fallbacks=[
                CommandHandler("menu", menu),
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND & filters.Regex(f"^{BTN_CANCEL}$"),
                    custom_cancel,
                ),
            ],
        )
    )
    app.add_handler(
        MessageHandler(
            filters.TEXT
            & ~filters.COMMAND
            & filters.Regex(f"^{BTN_SHOW_SETTINGS}$"),
            info,
        )
    )
    app.add_handler(
        MessageHandler(
            filters.TEXT
            & ~filters.COMMAND
            & filters.Regex(f"^{BTN_GET_NEWS}$"),
            news,
        )
    )

    app.run_polling()


if __name__ == "__main__":
    main()
