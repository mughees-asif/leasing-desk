"""The only place that talks to Claude."""

import time
from dataclasses import dataclass
from typing import Literal, Protocol

import anthropic
from pydantic import BaseModel, ValidationError

Purpose = Literal["read", "write"]
MAX_TOKENS = 2_000
TIMEOUT_SECONDS = 30

# Dollars per million tokens (input, output), checked 20 December 2026:
# https://platform.claude.com/docs/en/about-claude/pricing
PRICES = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2, 10),
    "claude-opus-5-5": (4, 20),
}
LONG_PROMPT_TOKENS = 100_000
LONG_PROMPT_PRICES = {"claude-haiku-5-5": (0.50, 2.50)}


class ClaudeError(Exception):
    def __init__(
        self, kind: Literal["unavailable", "refused", "cut_off", "bad_answer", "not_a_sample"]
    ) -> None:
        super().__init__(kind)
        self.kind = kind


@dataclass(frozen=True)
class Usage:
    model: str
    input_tokens: int
    output_tokens: int
    seconds: float
    cost_usd: float | None  # None when the model's price is not in the table


class Claude(Protocol):
    def ask[T: BaseModel](
        self, *, purpose: Purpose, system: str, text: str, answer: type[T]
    ) -> tuple[T, Usage]:
        """Answer `text` in the shape of `answer`. Raises ClaudeError."""


class LiveClaude:
    def __init__(self, client: anthropic.Anthropic, *, read_model: str, write_model: str) -> None:
        self.client = client
        self.models = {"read": read_model, "write": write_model}

    def ask[T: BaseModel](
        self, *, purpose: Purpose, system: str, text: str, answer: type[T]
    ) -> tuple[T, Usage]:
        model, started = self.models[purpose], time.monotonic()
        schema = {"type": "json_schema", "schema": anthropic.transform_schema(answer)}
        try:
            message = self.client.messages.create(
                model=model,
                max_tokens=MAX_TOKENS,
                system=system,
                messages=[{"role": "user", "content": text}],
                output_config={"format": schema},
            )
        except anthropic.APIError as error:
            raise ClaudeError("unavailable") from error

        # Anything but a finished answer may not match the schema.
        if message.stop_reason != "end_turn":
            raise ClaudeError("refused" if message.stop_reason == "refusal" else "cut_off")
        try:
            parsed = answer.model_validate_json(
                "".join(block.text for block in message.content if block.type == "text")
            )
        except ValidationError as error:
            raise ClaudeError("bad_answer") from error

        read, written = message.usage.input_tokens, message.usage.output_tokens
        seconds = round(time.monotonic() - started, 2)
        return parsed, Usage(model, read, written, seconds, _cost(model, read, written))


class SavedClaude:
    """Saved answers for the sample enquiries, so the app can be tried without an API key."""

    def __init__(self, samples: list[dict]) -> None:
        self.samples = samples

    def ask[T: BaseModel](
        self, *, purpose: Purpose, system: str, text: str, answer: type[T]
    ) -> tuple[T, Usage]:
        for sample in self.samples:
            # The browser may have replaced the client's name before sending.
            versions = (sample["text"], sample["text"].replace(sample["name"], "[CLIENT]"))
            if any(version in text for version in versions):
                return answer.model_validate(sample[purpose]), Usage("saved answer", 0, 0, 0.0, 0.0)
        raise ClaudeError("not_a_sample")


def _cost(model: str, read: int, written: int) -> float | None:
    prices = LONG_PROMPT_PRICES.get(model) if read > LONG_PROMPT_TOKENS else None
    prices = prices or PRICES.get(model)
    return prices and (read * prices[0] + written * prices[1]) / 1_000_000
