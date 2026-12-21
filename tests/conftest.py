from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from bot.config import Settings
from bot.limits import RateLimiter
from bot.llm import LLMError


class FakeLLM:
    """Records the messages it gets and returns canned answers."""

    def __init__(self, answers=None, fail=False):
        self.calls = []
        self.answers = list(answers or [])
        self.fail = fail

    async def complete(self, messages, temperature=0.8):
        self.calls.append(messages)
        if self.fail:
            raise LLMError("boom")
        return self.answers.pop(0) if self.answers else f"answer {len(self.calls)}"


@pytest.fixture
def settings():
    return Settings(telegram_token="t", openai_api_key="k", date_turns=2, requests_per_hour=100, _env_file=None)


@pytest.fixture
def llm():
    return FakeLLM()


class Chat:
    """A fake Telegram chat for one user: send text or press buttons, read replies."""

    def __init__(self, settings, llm, user_id=1, language="en", limiter=None):
        self.replies: list[tuple[str, object]] = []
        self.context = SimpleNamespace(
            user_data={},
            bot_data={"settings": settings, "llm": llm, "limiter": limiter or RateLimiter(100)},
            bot=SimpleNamespace(send_chat_action=AsyncMock()),
        )
        self.user = SimpleNamespace(id=user_id, language_code=language)

    def _update(self, text=None, data=None):
        async def reply_text(text, reply_markup=None):
            self.replies.append((text, reply_markup))

        message = SimpleNamespace(text=text, reply_text=reply_text)
        query = SimpleNamespace(data=data, answer=AsyncMock(), edit_message_reply_markup=AsyncMock()) if data else None
        return SimpleNamespace(
            effective_user=self.user,
            effective_chat=SimpleNamespace(id=self.user.id),
            effective_message=message,
            callback_query=query,
        )

    async def send(self, handler, text=None):
        await handler(self._update(text=text), self.context)
        return self.replies[-1][0]

    async def press(self, handler, data):
        await handler(self._update(data=data), self.context)
        return self.replies[-1][0]

    @property
    def last_buttons(self):
        markup = self.replies[-1][1]
        return [b.callback_data for row in markup.inline_keyboard for b in row] if markup else []


@pytest.fixture
def make_chat(settings, llm):
    return lambda **kw: Chat(settings, llm, **kw)
