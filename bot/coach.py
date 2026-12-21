"""Conversation logic, independent of Telegram so it can be unit-tested."""

from dataclasses import dataclass, field

from . import prompts
from .i18n import LANGUAGES
from .llm import LLM, Messages

PROFILE_QUESTIONS = [
    ("name_age", "q_name_age"),
    ("occupation", "q_occupation"),
    ("hobbies", "q_hobbies"),
    ("dislikes", "q_dislikes"),
    ("goal", "q_goal"),
]
OPENER_QUESTIONS = [
    ("name", "q_match_name"),
    ("age", "q_match_age"),
    ("occupation", "q_match_occupation"),
    ("details", "q_match_details"),
    ("goal", "q_match_goal"),
]

FACT_LABELS = {
    "name_age": "Name and age",
    "occupation": "Occupation",
    "hobbies": "Hobbies",
    "dislikes": "Dealbreakers",
    "goal": "Looking for",
    "name": "Name",
    "age": "Age",
    "details": "Profile details",
}


def format_facts(answers: dict[str, str]) -> str:
    return "\n".join(f"{FACT_LABELS.get(k, k)}: {v}" for k, v in answers.items())


@dataclass
class Questionnaire:
    """Asks a fixed list of questions one by one and collects the answers."""

    questions: list[tuple[str, str]]
    answers: dict[str, str] = field(default_factory=dict)

    @property
    def done(self) -> bool:
        return len(self.answers) >= len(self.questions)

    def next_question_key(self) -> str | None:
        return None if self.done else self.questions[len(self.answers)][1]

    def answer(self, text: str) -> None:
        if not self.done:
            self.answers[self.questions[len(self.answers)][0]] = text.strip()


@dataclass
class ChatLog:
    """Messages pasted by the user from a real chat (for /reply)."""

    lines: list[str] = field(default_factory=list)
    max_chars: int = 6000

    def add(self, text: str) -> None:
        self.lines.append(text.strip())
        while len(self.lines) > 1 and len("\n".join(self.lines)) > self.max_chars:
            self.lines.pop(0)  # keep the most recent part of the chat

    def text(self) -> str:
        return "\n".join(self.lines)


@dataclass
class PracticeDate:
    """A role-play chat with a fictional character, limited to `turns` user messages."""

    character_id: str
    language: str
    turns: int
    history: Messages = field(default_factory=list)
    max_chars: int = 6000

    @property
    def user_turns(self) -> int:
        return sum(1 for m in self.history if m["role"] == "user")

    @property
    def finished(self) -> bool:
        return self.user_turns >= self.turns

    def messages(self) -> Messages:
        system = {"role": "system", "content": prompts.date_prompt(self.character_id, LANGUAGES[self.language])}
        history = list(self.history)
        while len(history) > 2 and sum(len(m["content"]) for m in history) > self.max_chars:
            history = history[2:]  # drop the oldest exchange
        return [system, *history]

    async def say(self, llm: LLM, text: str) -> str:
        self.history.append({"role": "user", "content": text})
        try:
            reply = await llm.complete(self.messages(), temperature=0.9)
        except Exception:
            self.history.pop()  # don't count a turn that got no answer
            raise
        self.history.append({"role": "assistant", "content": reply})
        return reply

    async def feedback(self, llm: LLM) -> str:
        name = prompts.CHARACTERS[self.character_id]["name"]
        transcript = "\n".join(f"{'User' if m['role'] == 'user' else name}: {m['content']}" for m in self.history)
        system = prompts.with_language(prompts.DATE_FEEDBACK.format(name=name), LANGUAGES[self.language])
        return await llm.complete(
            [{"role": "system", "content": system}, {"role": "user", "content": transcript}], temperature=0.4
        )


async def generate(llm: LLM, system_prompt: str, user_text: str, language: str) -> str:
    return await llm.complete(
        [
            {"role": "system", "content": prompts.with_language(system_prompt, LANGUAGES[language])},
            {"role": "user", "content": user_text},
        ]
    )
