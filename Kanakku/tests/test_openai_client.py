"""The OpenAI (ChatGPT) client plugs into the AutoGen agents correctly. API mocked: no network, no cost."""
import asyncio

from autogen_agentchat.agents import AssistantAgent
from openai.types.chat import ChatCompletion

from app import agents, config


def test_openai_client_with_autogen_agent(monkeypatch):
    monkeypatch.setattr(config, "LLM_MODE", "openai")
    monkeypatch.setattr(config, "OPENAI_API_KEY", "sk-test")
    client = agents.make_client()
    assert type(client).__name__ == "OpenAIChatCompletionClient"
    calls = []

    async def fake_create(*a, **kw):
        calls.append(kw)
        return ChatCompletion.model_validate({
            "id": "x", "object": "chat.completion", "created": 0, "model": config.OPENAI_MODEL,
            "choices": [{"index": 0, "finish_reason": "stop",
                         "message": {"role": "assistant", "content": "1. Group by item"}}],
            "usage": {"prompt_tokens": 120, "completion_tokens": 8, "total_tokens": 128}})

    monkeypatch.setattr(client._client.chat.completions, "create", fake_create)
    agent = AssistantAgent(name="Planner", model_client=client, system_message="You plan.")
    res = asyncio.run(agent.run(task="Top items?"))
    assert res.messages[-1].content == "1. Group by item"
    assert res.messages[-1].models_usage.prompt_tokens == 120
    kw = calls[0]
    assert kw["model"] == config.OPENAI_MODEL and kw["messages"][0]["role"] == "system"
    assert "temperature" not in kw
