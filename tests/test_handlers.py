from bot import handlers
from bot.limits import RateLimiter
from tests.conftest import FakeLLM


async def test_profile_flow_asks_five_questions_then_generates(make_chat, llm):
    chat = make_chat()
    assert await chat.send(handlers.profile) == "What's your first name and age?"
    for answer in ["Ann, 29", "Designer", "Climbing", "Rudeness"]:
        await chat.send(handlers.on_text, answer)
    assert await chat.send(handlers.on_text, "Long-term") == "answer 1"
    assert chat.last_buttons == ["like", "regen:profile"]
    user_msg = llm.calls[0][1]["content"]
    assert "Name and age: Ann, 29" in user_msg and "Looking for: Long-term" in user_msg

    # regenerate reuses the same facts
    assert await chat.press(handlers.on_button, "regen:profile") == "answer 2"
    assert llm.calls[1][1]["content"] == user_msg


async def test_users_do_not_share_state(make_chat):
    alice, bob = make_chat(user_id=1), make_chat(user_id=2)
    await alice.send(handlers.profile)
    await bob.send(handlers.ask)
    await alice.send(handlers.on_text, "Ann, 29")
    assert alice.context.user_data["quiz"].answers == {"name_age": "Ann, 29"}
    assert "quiz" not in bob.context.user_data


async def test_reply_mode_collects_chat_then_suggests(make_chat, llm):
    chat = make_chat()
    await chat.send(handlers.reply)
    assert await chat.press(handlers.on_button, "reply:reply_next") == "Send me a few messages from the chat first."
    await chat.send(handlers.on_text, "Them: I love hiking")
    assert await chat.send(handlers.on_text, "Me: me too!") == "Saved (2 messages). Add more or tap a button."
    await chat.press(handlers.on_button, "reply:reply_invite")
    assert llm.calls[0][1]["content"] == "Them: I love hiking\nMe: me too!"
    assert "invite" in llm.calls[0][0]["content"]


async def test_practice_date_ends_with_feedback(make_chat):
    chat = make_chat(language="uk")
    await chat.send(handlers.date)
    assert "date:mia" in chat.last_buttons
    assert "Mia" in await chat.press(handlers.on_button, "date:mia")
    assert "(залишилось 1)" in await chat.send(handlers.on_text, "Привіт!")
    await chat.send(handlers.on_text, "Кава в п'ятницю?")
    texts = [r[0] for r in chat.replies[-3:]]
    assert texts[1] == "Це було останнє повідомлення. Мій відгук:" and texts[2] == "answer 3"
    assert chat.context.user_data == {"mode": None}


async def test_rate_limit_blocks_ai_calls(make_chat):
    chat = make_chat(limiter=RateLimiter(1))
    await chat.send(handlers.ask)
    assert await chat.send(handlers.on_text, "q1") == "answer 1"
    assert "limit" in await chat.send(handlers.on_text, "q2")


async def test_ai_error_is_reported_politely(settings):
    from tests.conftest import Chat

    chat = Chat(settings, FakeLLM(fail=True))
    await chat.send(handlers.ask)
    assert await chat.send(handlers.on_text, "hi") == "Something went wrong talking to the AI. Please try again."


async def test_text_without_mode_points_to_menu(make_chat):
    assert await make_chat().send(handlers.on_text, "hello") == "Pick a mode first: /start"


def test_app_builds_and_registers_handlers(settings):
    from bot.main import build_app

    app = build_app(settings.model_copy(update={"telegram_token": "123:ABC"}), llm=FakeLLM())
    assert len(app.handlers[0]) == len(handlers.COMMANDS) + 2


def test_state_file_enables_persistence_of_user_data_only(settings, tmp_path):
    from bot.main import build_app

    plain = build_app(settings, llm=object())
    assert plain.persistence is None

    settings.state_file = tmp_path / "state.pickle"
    app = build_app(settings, llm=object())
    assert app.persistence is not None
    assert app.persistence.store_data.user_data and not app.persistence.store_data.bot_data
