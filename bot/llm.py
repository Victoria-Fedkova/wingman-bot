"""Thin async wrapper around the OpenAI chat API, easy to fake in tests."""

import logging
from typing import Protocol, cast

from openai import APIError, AsyncOpenAI
from openai.types.chat import ChatCompletionMessageParam

log = logging.getLogger(__name__)

Messages = list[dict[str, str]]


class LLMError(RuntimeError):
    pass


class LLM(Protocol):
    async def complete(self, messages: Messages, temperature: float = 0.8) -> str: ...


class OpenAILLM:
    def __init__(self, api_key: str, model: str, timeout: float = 45.0, client: AsyncOpenAI | None = None):
        self.client = client or AsyncOpenAI(api_key=api_key, timeout=timeout, max_retries=2)
        self.model = model

    async def complete(self, messages: Messages, temperature: float = 0.8) -> str:
        try:
            resp = await self.client.chat.completions.create(
                model=self.model,
                messages=cast(list[ChatCompletionMessageParam], messages),
                temperature=temperature,
                max_tokens=700,
            )
        except APIError as exc:
            log.warning("OpenAI error: %s", exc)
            raise LLMError(str(exc)) from exc
        text = (resp.choices[0].message.content or "").strip()
        if not text:
            raise LLMError("empty response")
        return text
