import pytest

from bot.coach import ChatLog, PracticeDate, Questionnaire, format_facts, generate
from bot.i18n import TEXTS, lang_of
from bot.limits import RateLimiter
from bot.llm import LLMError
from tests.conftest import FakeLLM


def test_questionnaire_collects_answers_in_order():
    q = Questionnaire([("a", "qa"), ("b", "qb")])
    assert q.next_question_key() == "qa"
    q.answer(" one ")
    assert q.next_question_key() == "qb"
    q.answer("two")
    assert q.done and q.answers == {"a": "one", "b": "two"} and q.next_question_key() is None


def test_format_facts_uses_labels():
    assert format_facts({"name_age": "Ann, 29", "hobbies": "climbing"}) == "Name and age: Ann, 29\nHobbies: climbing"


def test_chat_log_keeps_recent_messages_within_limit():
    log = ChatLog(max_chars=25)
    for i in range(10):
        log.add(f"Me: message {i}")
    assert log.lines[-1] == "Me: message 9" and len(log.text()) <= 25


async def test_generate_adds_language_rule():
    llm = FakeLLM()
    await generate(llm, "SYSTEM", "facts", "uk")
    system, user = llm.calls[0]
    assert system["content"].endswith("Always reply in Ukrainian.") and user["content"] == "facts"


async def test_practice_date_counts_turns_and_gives_feedback():
    llm = FakeLLM(["hey!", "maybe :)", "Great job"])
    d = PracticeDate("mia", "en", turns=2)
    assert await d.say(llm, "hi") == "hey!"
    assert not d.finished
    await d.say(llm, "coffee on Friday?")
    assert d.finished
    assert "Mia" in llm.calls[0][0]["content"] and "fictional" in llm.calls[0][0]["content"]
    assert await d.feedback(llm) == "Great job"
    assert "User: coffee on Friday?" in llm.calls[-1][1]["content"]


async def test_failed_turn_is_not_counted():
    d = PracticeDate("leo", "en", turns=2)
    with pytest.raises(LLMError):
        await d.say(FakeLLM(fail=True), "hi")
    assert d.user_turns == 0 and d.history == []


def test_date_history_is_trimmed_but_keeps_system_prompt():
    d = PracticeDate("max", "en", turns=99, max_chars=100)
    for _ in range(20):
        d.history += [{"role": "user", "content": "x" * 30}, {"role": "assistant", "content": "y" * 30}]
    msgs = d.messages()
    assert msgs[0]["role"] == "system" and msgs[1]["role"] == "user"
    assert sum(len(m["content"]) for m in msgs[1:]) <= 100


def test_rate_limiter_window():
    now = [0.0]
    rl = RateLimiter(2, window=60, clock=lambda: now[0])
    assert rl.allow(1) and rl.allow(1) and not rl.allow(1)
    assert rl.allow(2)  # other users are independent
    now[0] = 60
    assert rl.allow(1)


def test_language_detection_and_text_parity():
    assert lang_of("uk") == "uk" and lang_of("en-US") == "en" and lang_of(None) == "en"
    assert TEXTS["en"].keys() == TEXTS["uk"].keys()


async def test_openai_wrapper_with_fake_client():
    from types import SimpleNamespace

    from openai import APIError

    from bot.llm import OpenAILLM

    async def create(**kw):
        create.kw = kw
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="  hi  "))])

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    llm = OpenAILLM("k", "gpt-test", client=client)
    assert await llm.complete([{"role": "user", "content": "x"}]) == "hi"
    assert create.kw["model"] == "gpt-test"

    async def failing(**kw):
        import httpx

        raise APIError("down", request=httpx.Request("POST", "https://api.openai.com"), body=None)

    llm.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=failing)))
    with pytest.raises(LLMError):
        await llm.complete([])


def test_webhook_url_falls_back_to_render(monkeypatch):
    from bot.config import Settings
    from bot.main import webhook_secret

    monkeypatch.setenv("RENDER_EXTERNAL_URL", "https://wingman.onrender.com")
    s = Settings(telegram_token="t", openai_api_key="k", _env_file=None)
    assert s.webhook_url == "https://wingman.onrender.com"
    assert webhook_secret("abc").isalnum() and len(webhook_secret("abc")) == 32


def test_rate_limiter_forgets_idle_users():
    now = [0.0]
    rl = RateLimiter(2, window=60, clock=lambda: now[0])
    for user in range(50):
        rl.allow(user)
    assert rl.tracked_keys == 50
    now[0] = 90
    rl.allow(999)
    assert rl.tracked_keys == 1
