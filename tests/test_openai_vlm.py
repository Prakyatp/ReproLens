"""The OpenAI-compatible vision backend, against a fake server.

No network: httpx's MockTransport stands in for OpenAI, LM Studio, vLLM or
Ollama's ``/v1``, which all answer the same chat-completions request.
"""

from __future__ import annotations

import json

import httpx
import pytest

from reprolens.extraction import vlm

READING = {"figure_type": "workflow", "workflow_steps": ["FASTQ", "STAR"], "tools_named": ["STAR"]}


def server(*answers, seen=None):
    """A fake server that answers each request with the next of ``answers``."""
    queue = list(answers)

    def handle(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": []})
        if seen is not None:
            seen.append(json.loads(request.content))
        status, body = queue.pop(0)
        return httpx.Response(status, json=body)

    return httpx.MockTransport(handle)


def reply(text: str, finish: str = "stop") -> tuple[int, dict]:
    return 200, {"choices": [{"message": {"content": text}, "finish_reason": finish}]}


@pytest.fixture(autouse=True)
def no_env(monkeypatch):
    for name in ("OPENAI_API_KEY", "OPENAI_BASE_URL", "REPROLENS_VLM_MODEL"):
        monkeypatch.delenv(name, raising=False)


class TestReading:
    def test_the_image_and_schema_are_sent(self):
        seen: list = []
        backend = vlm.OpenAIVlm(
            "local-vl", "http://local/v1", transport=server(reply(json.dumps(READING)), seen=seen)
        )
        contents = backend.read(b"png", "read this")
        assert contents.workflow_steps == ["FASTQ", "STAR"]
        sent = seen[0]
        assert sent["model"] == "local-vl"
        assert sent["response_format"]["type"] == "json_schema"
        image = sent["messages"][0]["content"][1]["image_url"]["url"]
        assert image.startswith("data:image/png;base64,")

    def test_a_server_without_json_schema_is_asked_for_plain_json(self):
        seen: list = []
        transport = server((400, {"error": "unsupported"}), reply(json.dumps(READING)), seen=seen)
        contents = vlm.OpenAIVlm("m", "http://local/v1", transport=transport).read(b"png", "p")
        assert contents.tools_named == ["STAR"]
        assert seen[1]["response_format"] == {"type": "json_object"}

    def test_a_fenced_answer_is_unwrapped(self):
        fenced = "```json\n" + json.dumps(READING) + "\n```"
        backend = vlm.OpenAIVlm("m", "http://local/v1", transport=server(reply(fenced)))
        assert backend.read(b"png", "p").figure_type == "workflow"

    def test_a_truncated_answer_is_discarded_not_trusted(self):
        backend = vlm.OpenAIVlm("m", "http://local/v1", transport=server(reply('{"to', "length")))
        with pytest.raises(ValueError, match="truncated"):
            backend.read(b"png", "p")


class TestAvailability:
    def test_a_model_must_be_named(self):
        assert "--vlm-model" in vlm.OpenAIVlm(None, "http://local/v1").unavailable()

    def test_openai_itself_needs_a_key(self):
        assert "OPENAI_API_KEY" in vlm.OpenAIVlm("m").unavailable()

    def test_a_local_server_needs_no_key(self):
        assert vlm.OpenAIVlm("m", "http://local/v1", transport=server()).unavailable() is None

    def test_it_is_a_known_backend(self):
        assert vlm.get_backend("openai", "m").name == "openai"
