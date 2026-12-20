import json

import anthropic
import httpx2
import pytest
from pydantic import BaseModel

from leasing_desk.claude import ClaudeError, LiveClaude, SavedClaude


class Answer(BaseModel):
    word: str


def live(handler):
    client = anthropic.Anthropic(
        api_key="not-a-key",
        http_client=httpx2.Client(transport=httpx2.MockTransport(handler)),
        max_retries=1,
        timeout=30,
    )
    return LiveClaude(client, read_model="claude-haiku-5-5", write_model="claude-sonnet-5-5")


def reply(text, stop_reason="end_turn"):
    return httpx2.Response(
        200,
        json={
            "id": "msg",
            "type": "message",
            "role": "assistant",
            "model": "claude-haiku-5-5",
            "content": [{"type": "text", "text": text}] if text else [],
            "stop_reason": stop_reason,
            "stop_sequence": None,
            "usage": {"input_tokens": 2_000_000, "output_tokens": 100_000},
        },
    )


def ask(claude, purpose="read"):
    return claude.ask(purpose=purpose, system="Rules", text="Hello", answer=Answer)


def test_sends_rules_and_text_apart_and_asks_for_the_schema():
    sent = []

    def handler(request):
        sent.append(json.loads(request.content))
        return reply('{"word": "yes"}')

    answer, _ = ask(live(handler))
    assert answer == Answer(word="yes")
    assert sent[0]["system"] == "Rules"
    assert sent[0]["messages"] == [{"role": "user", "content": "Hello"}]
    assert sent[0]["output_config"]["format"]["type"] == "json_schema"


def test_each_purpose_uses_its_model_and_price():
    claude = live(lambda request: reply('{"word": "yes"}'))
    read, write = ask(claude, "read")[1], ask(claude, "write")[1]
    assert (read.model, write.model) == ("claude-haiku-5-5", "claude-sonnet-5-5")
    assert (read.input_tokens, read.output_tokens) == (2_000_000, 100_000)
    # Sonnet: 2 million in at $2 and 0.1 million out at $10.
    assert write.cost_usd == pytest.approx(5.0)
    # Haiku costs more for prompts over 100,000 tokens: $0.50 and $2.50.
    assert read.cost_usd == pytest.approx(1.25)


@pytest.mark.parametrize(
    "response,kind",
    [
        (lambda: reply(None, "refusal"), "refused"),
        (lambda: reply("I cannot help", "refusal"), "refused"),
        (lambda: reply('{"wor', "max_tokens"), "cut_off"),
        (lambda: reply('{"other": 1}'), "unavailable"),
        (lambda: httpx2.Response(401, json={"error": {"message": "bad key"}}), "unavailable"),
    ],
)
def test_failed_answers_say_what_went_wrong(response, kind):
    with pytest.raises(ClaudeError) as error:
        ask(live(lambda request: response()))
    assert error.value.kind == kind


def test_timeout_is_tried_twice_then_unavailable():
    calls = []

    def handler(request):
        calls.append(1)
        raise httpx2.ReadTimeout("slow", request=request)

    with pytest.raises(ClaudeError) as error:
        ask(live(handler))
    assert error.value.kind == "unavailable"
    assert len(calls) == 2


SAMPLE = {"name": "Sara", "text": "Sara here, 2 bed", "read": {"word": "r"}, "write": {"word": "w"}}


@pytest.mark.parametrize("text", ["Sara here, 2 bed", "[CLIENT] here, 2 bed"])
def test_saved_answers_match_the_sample_with_or_without_the_name(text):
    claude = SavedClaude([SAMPLE])
    read = claude.ask(purpose="read", system="", text=f"<enquiry>{text}</enquiry>", answer=Answer)
    write = claude.ask(purpose="write", system="", text=f"x {text} y", answer=Answer)
    assert (read[0].word, write[0].word) == ("r", "w")
    assert read[1].cost_usd == 0


def test_saved_answers_refuse_anything_else():
    with pytest.raises(ClaudeError) as error:
        ask(SavedClaude([SAMPLE]))
    assert error.value.kind == "not_a_sample"
