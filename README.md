# Wingman: AI Dating Coach for Telegram

![python](https://img.shields.io/badge/python-3.11%2B-blue)
![mypy](https://img.shields.io/badge/mypy-strict-blue)
![license](https://img.shields.io/badge/license-MIT-green)

A Telegram bot that helps with online dating: it writes a dating-profile bio, suggests a first
message for a new match, proposes what to answer in an ongoing chat, and lets you practice
flirting with fictional characters, then gives feedback.

Built with **Python, python-telegram-bot (async) and the OpenAI API**. English and Ukrainian,
picked automatically from the user's Telegram language.

## Features

| Command | What it does |
|---|---|
| `/profile` | Five quick questions, then a short, specific bio. Buttons: 👍 keep it or 🔁 get another version |
| `/opener` | Tell it about your match and get a first message that refers to something specific about them |
| `/reply` | Paste the last messages of a real chat and get 3 options for your next message or a date invite |
| `/date` | Role-play chat with one of four fictional characters. Get a date within N messages, then receive coaching feedback |
| `/ask` | Free-form questions to the AI |
| `/cancel` | Leave the current mode |

## Engineering notes

- **Per-user state.** Every conversation lives in the user's own `context.user_data`, so any
  number of people can use the bot at once without mixing up their chats.
- **Fully async, users in parallel.** python-telegram-bot handles one update at a time by default,
  so one slow AI call would stall everyone. A custom update processor (`bot/concurrency.py`) runs
  different users' updates concurrently while keeping each user's own messages in order, since
  they share conversation state. `AsyncOpenAI` has timeouts and retries, and a typing indicator
  shows while the AI is working.
- **Cost and abuse control.** Per-user rate limit (30 AI requests per hour by default), capped
  chat history, and a bounded length for practice dates.
- **Graceful failures.** AI errors become a friendly message; a global error handler logs the rest.
  HTTP request logs are silenced so the bot token never ends up in logs.
- **Testable core.** Conversation logic (`bot/coach.py`) is independent of Telegram. Handlers are
  tested end to end with a fake chat and a fake LLM: 23 tests, no network or keys needed. CI also runs ruff and
  mypy in strict mode.
- **Two run modes.** Long polling for local development; webhook with a secret token in production.
  On Render the public URL is detected automatically.
- **Safe content choices.** Characters are fictional, prompts forbid comments about looks, and
  the user's data is kept only in memory by default.
- **Optional persistence.** Set `STATE_FILE` to keep users' conversations across restarts
  (`PicklePersistence`, user data only). It needs a persistent disk; on Render's free plan state
  resets whenever the instance restarts or sleeps.

## Project structure

```
bot/
  main.py       app factory, polling or webhook
  handlers.py   Telegram commands, buttons and text routing
  coach.py      questionnaires, chat log, practice date (no Telegram code)
  prompts.py    system prompts and fictional characters
  i18n.py       English and Ukrainian texts
  llm.py        async OpenAI wrapper behind a small interface
  limits.py     per-user sliding-window rate limiter
  config.py     settings from environment variables
  concurrency.py  parallel across users, ordered per user
tests/          23 tests with a fake chat and a fake LLM
```

## Run locally

1. Create a bot with [@BotFather](https://t.me/BotFather) and copy its token.
2. Then:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e .
cp .env.example .env     # set TELEGRAM_TOKEN and OPENAI_API_KEY, leave WEBHOOK_URL empty
python -m bot.main
```

## Deploy on Render (free)

The repo includes `render.yaml`. In Render choose **New → Blueprint**, pick this repository and
fill in `TELEGRAM_TOKEN` and `OPENAI_API_KEY`. The bot starts in webhook mode at the service URL.
The free plan sleeps after 15 minutes without traffic; the first message after that is answered
in about a minute.

With Docker anywhere else:

```bash
docker build -t wingman-bot .
docker run --env-file .env -p 8080:8080 wingman-bot
```

## Configuration

| Variable | Default | |
|---|---|---|
| `TELEGRAM_TOKEN` | required | From @BotFather |
| `OPENAI_API_KEY` | required | |
| `OPENAI_MODEL` | `gpt-4o-mini` | |
| `WEBHOOK_URL` | empty | Public https URL; empty means long polling (`RENDER_EXTERNAL_URL` is used if set) |
| `WEBHOOK_SECRET` | derived from token | Telegram sends it with every webhook call |
| `PORT` | `8080` | Webhook server port |
| `REQUESTS_PER_HOUR` | `30` | AI calls per user per hour |
| `DATE_TURNS` | `6` | Messages in a practice date |
| `MAX_CONCURRENT_UPDATES` | `64` | Updates handled at once (each user's still in order) |
| `STATE_FILE` | empty | Pickle file for conversations across restarts (needs a persistent disk) |

## Tests

```bash
pip install -e ".[dev]"
pytest
ruff check . && ruff format --check .
mypy
```

## License

MIT
