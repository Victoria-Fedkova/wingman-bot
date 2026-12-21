"""Telegram handlers. Each user's state lives in context.user_data, so users never share a chat."""

import logging
from collections.abc import Awaitable, Callable
from typing import Any

from telegram import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message, Update
from telegram.constants import ChatAction
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes, MessageHandler, filters

from . import prompts
from .coach import OPENER_QUESTIONS, PROFILE_QUESTIONS, ChatLog, PracticeDate, Questionnaire, format_facts, generate
from .i18n import lang_of, t
from .llm import LLMError

log = logging.getLogger(__name__)

App = Application[Any, Any, Any, Any, Any, Any]

GENERATORS = {
    "profile": prompts.PROFILE,
    "opener": prompts.OPENER,
    "reply_next": prompts.REPLY_NEXT,
    "reply_invite": prompts.REPLY_INVITE,
}


def _lang(update: Update) -> str:
    user = update.effective_user
    return lang_of(user.language_code if user else None)


def _msg(update: Update) -> Message:
    """Every handler here is registered for messages or button presses, which always carry one."""
    if update.effective_message is None:
        raise RuntimeError("update has no message")
    return update.effective_message


def _query(update: Update) -> CallbackQuery:
    if update.callback_query is None:
        raise RuntimeError("update has no callback query")
    return update.callback_query


def _user_id(update: Update) -> int:
    if update.effective_user is None:
        raise RuntimeError("update has no user")
    return update.effective_user.id


def _chat_id(update: Update) -> int:
    if update.effective_chat is None:
        raise RuntimeError("update has no chat")
    return update.effective_chat.id


def _state(context: ContextTypes.DEFAULT_TYPE) -> dict[Any, Any]:
    """The user's own conversation state (python-telegram-bot creates it for user updates)."""
    if context.user_data is None:
        raise RuntimeError("update has no user data")
    return context.user_data


def _next_key(quiz: Questionnaire) -> str:
    key = quiz.next_question_key()
    if key is None:
        raise RuntimeError("questionnaire is already complete")
    return key


def _reset(context: ContextTypes.DEFAULT_TYPE, mode: str | None) -> None:
    _state(context).clear()
    _state(context)["mode"] = mode


def _regen_keyboard(lang: str, kind: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(t(lang, "like"), callback_data="like"),
                InlineKeyboardButton(t(lang, "regenerate"), callback_data=f"regen:{kind}"),
            ]
        ]
    )


async def _ai(update: Update, context: ContextTypes.DEFAULT_TYPE, call: Callable[[], Awaitable[str]]) -> str | None:
    """Run an AI call with rate limiting, a typing indicator and a friendly error."""
    lang = _lang(update)
    if not context.bot_data["limiter"].allow(_user_id(update)):
        await _msg(update).reply_text(t(lang, "rate_limited"))
        return None
    await context.bot.send_chat_action(_chat_id(update), ChatAction.TYPING)
    try:
        return await call()
    except LLMError:
        await _msg(update).reply_text(t(lang, "error"))
        return None


async def _generate_and_send(update: Update, context: ContextTypes.DEFAULT_TYPE, kind: str, user_text: str) -> None:
    lang = _lang(update)
    _state(context)["last"] = (kind, user_text)
    answer = await _ai(update, context, lambda: generate(context.bot_data["llm"], GENERATORS[kind], user_text, lang))
    if answer:
        await _msg(update).reply_text(answer, reply_markup=_regen_keyboard(lang, kind))


# commands


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    _reset(context, None)
    await _msg(update).reply_text(t(_lang(update), "start"))


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    _reset(context, None)
    await _msg(update).reply_text(t(_lang(update), "cancelled"))


async def _start_quiz(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    mode: str,
    questions: list[tuple[str, str]],
    intro_key: str,
) -> None:
    lang = _lang(update)
    _reset(context, mode)
    quiz = Questionnaire(questions)
    _state(context)["quiz"] = quiz
    await _msg(update).reply_text(t(lang, intro_key))
    await _msg(update).reply_text(t(lang, _next_key(quiz)))


async def profile(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _start_quiz(update, context, "profile", PROFILE_QUESTIONS, "profile_intro")


async def opener(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _start_quiz(update, context, "opener", OPENER_QUESTIONS, "opener_intro")


async def reply(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    lang = _lang(update)
    _reset(context, "reply")
    _state(context)["chat"] = ChatLog(max_chars=context.bot_data["settings"].max_history_chars)
    await _msg(update).reply_text(
        t(lang, "reply_intro"),
        reply_markup=InlineKeyboardMarkup(
            [
                [InlineKeyboardButton(t(lang, "reply_next"), callback_data="reply:reply_next")],
                [InlineKeyboardButton(t(lang, "reply_invite"), callback_data="reply:reply_invite")],
            ]
        ),
    )


async def date(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    lang = _lang(update)
    _reset(context, "date_pick")
    buttons = [
        [InlineKeyboardButton(f"{c['emoji']} {c['name']}", callback_data=f"date:{cid}")]
        for cid, c in prompts.CHARACTERS.items()
    ]
    turns = context.bot_data["settings"].date_turns
    await _msg(update).reply_text(t(lang, "date_intro", turns=turns), reply_markup=InlineKeyboardMarkup(buttons))


async def ask(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    _reset(context, "ask")
    await _msg(update).reply_text(t(_lang(update), "ask_intro"))


# free text, routed by the user's current mode


async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    lang = _lang(update)
    text = _msg(update).text or ""
    mode = _state(context).get("mode")

    if mode in ("profile", "opener"):
        quiz: Questionnaire = _state(context)["quiz"]
        quiz.answer(text)
        if not quiz.done:
            await _msg(update).reply_text(t(lang, _next_key(quiz)))
        else:
            await _generate_and_send(update, context, mode, format_facts(quiz.answers))
    elif mode == "reply":
        chat: ChatLog = _state(context)["chat"]
        chat.add(text)
        await _msg(update).reply_text(t(lang, "reply_saved", count=len(chat.lines)))
    elif mode == "date":
        session: PracticeDate = _state(context)["date"]
        llm = context.bot_data["llm"]
        answer = await _ai(update, context, lambda: session.say(llm, text))
        if not answer:
            return
        left = session.turns - session.user_turns
        await _msg(update).reply_text(answer if session.finished else f"{answer}\n\n{t(lang, 'date_left', left=left)}")
        if session.finished:
            await _msg(update).reply_text(t(lang, "date_over"))
            feedback = await _ai(update, context, lambda: session.feedback(llm))
            if feedback:
                await _msg(update).reply_text(feedback)
            _reset(context, None)
    elif mode == "ask":
        llm = context.bot_data["llm"]
        answer = await _ai(update, context, lambda: generate(llm, prompts.ASSISTANT, text, lang))
        if answer:
            await _msg(update).reply_text(answer)
    else:
        await _msg(update).reply_text(t(lang, "no_mode"))


# buttons


async def on_button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = _query(update)
    await query.answer()
    lang = _lang(update)
    data = query.data or ""

    if data == "like":
        await query.edit_message_reply_markup(None)
        await _msg(update).reply_text(t(lang, "liked"))
    elif data.startswith("regen:"):
        last = _state(context).get("last")
        if not last:
            await _msg(update).reply_text(t(lang, "no_mode"))
            return
        await query.edit_message_reply_markup(None)
        await _generate_and_send(update, context, *last)
    elif data.startswith("reply:") and _state(context).get("mode") == "reply":
        chat: ChatLog = _state(context)["chat"]
        if not chat.lines:
            await _msg(update).reply_text(t(lang, "reply_empty"))
            return
        await _generate_and_send(update, context, data.split(":", 1)[1], chat.text())
    elif data.startswith("date:") and data[5:] in prompts.CHARACTERS:
        cid = data[5:]
        s = context.bot_data["settings"]
        _reset(context, "date")
        _state(context)["date"] = PracticeDate(cid, lang, s.date_turns, max_chars=s.max_history_chars)
        await query.edit_message_reply_markup(None)
        await _msg(update).reply_text(t(lang, "date_start", name=prompts.CHARACTERS[cid]["name"], turns=s.date_turns))
    else:
        await _msg(update).reply_text(t(lang, "no_mode"))


async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    log.exception("Unhandled error", exc_info=context.error)
    if isinstance(update, Update) and update.effective_message:
        await _msg(update).reply_text(t(_lang(update), "error"))


COMMANDS = [
    ("start", start),
    ("profile", profile),
    ("opener", opener),
    ("reply", reply),
    ("date", date),
    ("ask", ask),
    ("cancel", cancel),
]


def register(app: App) -> None:
    for name, fn in COMMANDS:
        app.add_handler(CommandHandler(name, fn))
    app.add_handler(CallbackQueryHandler(on_button))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    app.add_error_handler(on_error)
