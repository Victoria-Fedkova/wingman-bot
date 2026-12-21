"""User-facing texts in English and Ukrainian. The language follows the Telegram client."""

LANGUAGES = {"en": "English", "uk": "Ukrainian"}

TEXTS = {
    "en": {
        "start": (
            "Hi, I'm Wingman, your AI dating coach 👋\n\n"
            "/profile – write a dating profile bio\n"
            "/opener – a first message for a new match\n"
            "/reply – what to answer in an ongoing chat\n"
            "/date – practice chatting with a fictional match\n"
            "/ask – ask me anything\n"
            "/cancel – stop the current mode"
        ),
        "menu_profile": "Write a dating profile",
        "menu_opener": "First message for a match",
        "menu_reply": "Help with an ongoing chat",
        "menu_date": "Practice date",
        "menu_ask": "Ask the AI",
        "menu_cancel": "Stop current mode",
        "profile_intro": "Let's write your profile. Five quick questions.",
        "q_name_age": "What's your first name and age?",
        "q_occupation": "What do you do for work or study?",
        "q_hobbies": "What do you enjoy doing in your free time?",
        "q_dislikes": "What is a dealbreaker for you in people?",
        "q_goal": "What are you looking for (something casual, long-term, friends)?",
        "opener_intro": "Tell me a bit about your match.",
        "q_match_name": "What's their name?",
        "q_match_age": "How old are they?",
        "q_match_occupation": "What do they do?",
        "q_match_details": "Anything from their profile worth mentioning (hobbies, photos, bio)?",
        "q_match_goal": "What are you hoping for with them?",
        "generating": "Thinking… ✍️",
        "regenerate": "🔁 Another version",
        "like": "👍 I like it",
        "liked": "Great, good luck! 🍀",
        "reply_intro": (
            "Paste or forward the last messages from your chat, one per message, "
            "starting each with 'Me:' or 'Them:'. Then tap a button below."
        ),
        "reply_next": "Suggest my next message",
        "reply_invite": "Suggest a date invite",
        "reply_saved": "Saved ({count} messages). Add more or tap a button.",
        "reply_empty": "Send me a few messages from the chat first.",
        "date_intro": "Pick someone to practice with. Your goal: get a date in {turns} messages.",
        "date_start": "You're chatting with {name}. Say hi! ({turns} messages)",
        "date_over": "That was your last message. Here's my feedback:",
        "date_left": "({left} left)",
        "ask_intro": "Ask me anything.",
        "cancelled": "Stopped. Type /start for the menu.",
        "no_mode": "Pick a mode first: /start",
        "rate_limited": "You've hit the limit for this hour. Please try again a bit later.",
        "error": "Something went wrong talking to the AI. Please try again.",
    },
    "uk": {
        "start": (
            "Привіт, я Wingman, твій AI-коуч для знайомств 👋\n\n"
            "/profile – написати анкету для сайту знайомств\n"
            "/opener – перше повідомлення для нового метчу\n"
            "/reply – що відповісти в листуванні\n"
            "/date – потренуватися з вигаданим персонажем\n"
            "/ask – запитати що завгодно\n"
            "/cancel – вийти з поточного режиму"
        ),
        "menu_profile": "Написати анкету",
        "menu_opener": "Перше повідомлення",
        "menu_reply": "Допомога з листуванням",
        "menu_date": "Тренувальне побачення",
        "menu_ask": "Запитати AI",
        "menu_cancel": "Вийти з режиму",
        "profile_intro": "Пишемо твою анкету. П'ять коротких питань.",
        "q_name_age": "Як тебе звати і скільки тобі років?",
        "q_occupation": "Ким ти працюєш або де навчаєшся?",
        "q_hobbies": "Чим любиш займатися у вільний час?",
        "q_dislikes": "Що тобі точно не підходить у людях?",
        "q_goal": "Що шукаєш (легке спілкування, стосунки, друзів)?",
        "opener_intro": "Розкажи трохи про свій метч.",
        "q_match_name": "Як її/його звати?",
        "q_match_age": "Скільки їй/йому років?",
        "q_match_occupation": "Чим вона/він займається?",
        "q_match_details": "Що цікавого в анкеті (хобі, фото, опис)?",
        "q_match_goal": "Чого ти хочеш від цього знайомства?",
        "generating": "Думаю… ✍️",
        "regenerate": "🔁 Інший варіант",
        "like": "👍 Подобається",
        "liked": "Чудово, успіхів! 🍀",
        "reply_intro": (
            "Встав або перешли останні повідомлення з чату, по одному, "
            "починаючи з 'Я:' або 'Вона:'/'Він:'. Потім натисни кнопку нижче."
        ),
        "reply_next": "Що написати далі",
        "reply_invite": "Як запросити на побачення",
        "reply_saved": "Збережено ({count} повідомлень). Додай ще або натисни кнопку.",
        "reply_empty": "Спочатку надішли кілька повідомлень з чату.",
        "date_intro": "Обери, з ким потренуватися. Мета: домовитися про побачення за {turns} повідомлень.",
        "date_start": "Ти пишеш {name}. Привітайся! ({turns} повідомлень)",
        "date_over": "Це було останнє повідомлення. Мій відгук:",
        "date_left": "(залишилось {left})",
        "ask_intro": "Питай що завгодно.",
        "cancelled": "Зупинено. Напиши /start, щоб відкрити меню.",
        "no_mode": "Спершу обери режим: /start",
        "rate_limited": "Ліміт запитів на цю годину вичерпано. Спробуй трохи пізніше.",
        "error": "Не вдалося отримати відповідь від AI. Спробуй ще раз.",
    },
}


def lang_of(language_code: str | None) -> str:
    return "uk" if (language_code or "").lower().startswith("uk") else "en"


def t(lang: str, key: str, **kwargs: object) -> str:
    return TEXTS[lang][key].format(**kwargs)
