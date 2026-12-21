"""Entry point: long polling locally, webhook when WEBHOOK_URL is set."""

import hashlib
import logging

from telegram import BotCommand
from telegram.ext import ApplicationBuilder, PersistenceInput, PicklePersistence

from . import handlers
from .concurrency import PerUserUpdateProcessor
from .config import Settings
from .handlers import App
from .i18n import TEXTS
from .limits import RateLimiter
from .llm import LLM, OpenAILLM

MENU = ["profile", "opener", "reply", "date", "ask", "cancel"]


async def _set_menu(app: App) -> None:
    for lang, code in (("en", None), ("uk", "uk")):
        cmds = [BotCommand(c, TEXTS[lang][f"menu_{c}"]) for c in MENU]
        await app.bot.set_my_commands(cmds, language_code=code)


def build_app(settings: Settings, llm: LLM | None = None) -> App:
    builder = (
        ApplicationBuilder()
        .token(settings.telegram_token)
        .concurrent_updates(PerUserUpdateProcessor(settings.max_concurrent_updates))
        .post_init(_set_menu)
    )
    if settings.state_file:
        # Only per-user conversation state is saved; bot_data holds live clients.
        store = PersistenceInput(bot_data=False, chat_data=False, callback_data=False)
        builder = builder.persistence(PicklePersistence(settings.state_file, store_data=store, update_interval=30))
    app = builder.build()
    app.bot_data["settings"] = settings
    app.bot_data["llm"] = llm or OpenAILLM(settings.openai_api_key, settings.openai_model, settings.openai_timeout)
    app.bot_data["limiter"] = RateLimiter(settings.requests_per_hour)
    handlers.register(app)
    return app


def webhook_secret(token: str) -> str:
    """Stable secret so Telegram's webhook calls can be verified without extra config."""
    return hashlib.sha256(token.encode()).hexdigest()[:32]


def main() -> None:
    logging.basicConfig(format="%(asctime)s %(levelname)s %(name)s: %(message)s", level=logging.INFO)
    logging.getLogger("httpx").setLevel(logging.WARNING)  # don't log URLs that contain the token
    settings = Settings()
    app = build_app(settings)
    if settings.webhook_url:
        app.run_webhook(
            listen="0.0.0.0",
            port=settings.port,
            url_path="telegram",
            webhook_url=settings.webhook_url.rstrip("/") + "/telegram",
            secret_token=settings.webhook_secret or webhook_secret(settings.telegram_token),
        )
    else:
        app.run_polling()


if __name__ == "__main__":
    main()
