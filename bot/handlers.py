"""Telegram handlers. Each user's state lives in context.user_data, so users never share a chat."""
import logging

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ChatAction
from telegram.ext import (Application, CallbackQueryHandler, CommandHandler, ContextTypes,
                          MessageHandler, filters)

from . import prompts
from .coach import OPENER_QUESTIONS, PROFILE_QUESTIONS, ChatLog, PracticeDate, Questionnaire, format_facts, generate
from .i18n import lang_of, t
from .llm import LLMError

log = logging.getLogger(__name__)

GENERATORS = {"profile": prompts.PROFILE, "opener": prompts.OPENER,
              "reply_next": prompts.REPLY_NEXT, "reply_invite": prompts.REPLY_INVITE}


def _lang(update: Update) -> str:
    user = update.effective_user
    return lang_of(user.language_code if user else None)


def _reset(context: ContextTypes.DEFAULT_TYPE, mode: str | None) -> None:
    context.user_data.clear()
    context.user_data["mode"] = mode


def _regen_keyboard(lang: str, kind: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[InlineKeyboardButton(t(lang, "like"), callback_data="like"),
                                  InlineKeyboardButton(t(lang, "regenerate"), callback_data=f"regen:{kind}")]])


async def _ai(update: Update, context: ContextTypes.DEFAULT_TYPE, call):
    """Run an AI call with rate limiting, a typing indicator and a friendly error."""
    lang = _lang(update)
    if not context.bot_data["limiter"].allow(update.effective_user.id):
        await update.effective_message.reply_text(t(lang, "rate_limited"))
        return None
    await context.bot.send_chat_action(update.effective_chat.id, ChatAction.TYPING)
    try:
        return await call()
    except LLMError:
        await update.effective_message.reply_text(t(lang, "error"))
        return None


async def _generate_and_send(update: Update, context: ContextTypes.DEFAULT_TYPE, kind: str, user_text: str):
    lang = _lang(update)
    context.user_data["last"] = (kind, user_text)
    answer = await _ai(update, context, lambda: generate(context.bot_data["llm"], GENERATORS[kind], user_text, lang))
    if answer:
        await update.effective_message.reply_text(answer, reply_markup=_regen_keyboard(lang, kind))


# commands

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    _reset(context, None)
    await update.effective_message.reply_text(t(_lang(update), "start"))


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    _reset(context, None)
    await update.effective_message.reply_text(t(_lang(update), "cancelled"))


async def _start_quiz(update, context, mode: str, questions, intro_key: str) -> None:
    lang = _lang(update)
    _reset(context, mode)
    quiz = Questionnaire(questions)
    context.user_data["quiz"] = quiz
    await update.effective_message.reply_text(t(lang, intro_key))
    await update.effective_message.reply_text(t(lang, quiz.next_question_key()))


async def profile(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _start_quiz(update, context, "profile", PROFILE_QUESTIONS, "profile_intro")


async def opener(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _start_quiz(update, context, "opener", OPENER_QUESTIONS, "opener_intro")


async def reply(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    lang = _lang(update)
    _reset(context, "reply")
    context.user_data["chat"] = ChatLog(max_chars=context.bot_data["settings"].max_history_chars)
    await update.effective_message.reply_text(t(lang, "reply_intro"), reply_markup=InlineKeyboardMarkup([
        [InlineKeyboardButton(t(lang, "reply_next"), callback_data="reply:reply_next")],
        [InlineKeyboardButton(t(lang, "reply_invite"), callback_data="reply:reply_invite")],
    ]))


async def date(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    lang = _lang(update)
    _reset(context, "date_pick")
    buttons = [[InlineKeyboardButton(f"{c['emoji']} {c['name']}", callback_data=f"date:{cid}")]
               for cid, c in prompts.CHARACTERS.items()]
    turns = context.bot_data["settings"].date_turns
    await update.effective_message.reply_text(t(lang, "date_intro", turns=turns),
                                              reply_markup=InlineKeyboardMarkup(buttons))


async def ask(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    _reset(context, "ask")
    await update.effective_message.reply_text(t(_lang(update), "ask_intro"))


# free text, routed by the user's current mode

async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    lang = _lang(update)
    text = update.effective_message.text
    mode = context.user_data.get("mode")

    if mode in ("profile", "opener"):
        quiz: Questionnaire = context.user_data["quiz"]
        quiz.answer(text)
        if not quiz.done:
            await update.effective_message.reply_text(t(lang, quiz.next_question_key()))
        else:
            await _generate_and_send(update, context, mode, format_facts(quiz.answers))
    elif mode == "reply":
        chat: ChatLog = context.user_data["chat"]
        chat.add(text)
        await update.effective_message.reply_text(t(lang, "reply_saved", count=len(chat.lines)))
    elif mode == "date":
        session: PracticeDate = context.user_data["date"]
        llm = context.bot_data["llm"]
        answer = await _ai(update, context, lambda: session.say(llm, text))
        if not answer:
            return
        left = session.turns - session.user_turns
        await update.effective_message.reply_text(answer if session.finished else f"{answer}\n\n{t(lang, 'date_left', left=left)}")
        if session.finished:
            await update.effective_message.reply_text(t(lang, "date_over"))
            feedback = await _ai(update, context, lambda: session.feedback(llm))
            if feedback:
                await update.effective_message.reply_text(feedback)
            _reset(context, None)
    elif mode == "ask":
        llm = context.bot_data["llm"]
        answer = await _ai(update, context, lambda: generate(llm, prompts.ASSISTANT, text, lang))
        if answer:
            await update.effective_message.reply_text(answer)
    else:
        await update.effective_message.reply_text(t(lang, "no_mode"))


# buttons

async def on_button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    lang = _lang(update)
    data = query.data or ""

    if data == "like":
        await query.edit_message_reply_markup(None)
        await update.effective_message.reply_text(t(lang, "liked"))
    elif data.startswith("regen:"):
        last = context.user_data.get("last")
        if not last:
            await update.effective_message.reply_text(t(lang, "no_mode"))
            return
        await query.edit_message_reply_markup(None)
        await _generate_and_send(update, context, *last)
    elif data.startswith("reply:") and context.user_data.get("mode") == "reply":
        chat: ChatLog = context.user_data["chat"]
        if not chat.lines:
            await update.effective_message.reply_text(t(lang, "reply_empty"))
            return
        await _generate_and_send(update, context, data.split(":", 1)[1], chat.text())
    elif data.startswith("date:") and data[5:] in prompts.CHARACTERS:
        cid = data[5:]
        s = context.bot_data["settings"]
        _reset(context, "date")
        context.user_data["date"] = PracticeDate(cid, lang, s.date_turns, max_chars=s.max_history_chars)
        await query.edit_message_reply_markup(None)
        await update.effective_message.reply_text(
            t(lang, "date_start", name=prompts.CHARACTERS[cid]["name"], turns=s.date_turns))
    else:
        await update.effective_message.reply_text(t(lang, "no_mode"))


async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    log.exception("Unhandled error", exc_info=context.error)
    if isinstance(update, Update) and update.effective_message:
        await update.effective_message.reply_text(t(_lang(update), "error"))


COMMANDS = [("start", start), ("profile", profile), ("opener", opener), ("reply", reply),
            ("date", date), ("ask", ask), ("cancel", cancel)]


def register(app: Application) -> None:
    for name, fn in COMMANDS:
        app.add_handler(CommandHandler(name, fn))
    app.add_handler(CallbackQueryHandler(on_button))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    app.add_error_handler(on_error)
