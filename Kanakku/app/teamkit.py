"""Shared AutoGen building blocks: a main agent (Manager) that decides every step of a group chat.

Every Kanakku team is an AutoGen SelectorGroupChat:
  * the Manager is an LLM agent and speaks first;
  * after the Manager speaks, the agent it names on its "NEXT: <Agent>" line works next;
  * after any sub-agent speaks, control always returns to the Manager (every handover goes through it);
  * the chat ends when the Manager writes "FINAL: {json}", or when the message limit is reached.
A guard function can overrule an unsafe choice (for example running code that hasn't been written yet).
"""
import json
import re
from typing import Awaitable, Callable, Sequence

from autogen_agentchat.agents import BaseChatAgent
from autogen_agentchat.base import Response
from autogen_agentchat.conditions import MaxMessageTermination, TextMentionTermination
from autogen_agentchat.messages import BaseChatMessage, TextMessage
from autogen_agentchat.teams import SelectorGroupChat
from autogen_core import CancellationToken
from autogen_core.models import ModelFamily

from . import config

MODEL_INFO = {"vision": False, "function_calling": False, "json_output": False,
              "family": ModelFamily.UNKNOWN, "structured_output": False, "multiple_system_messages": False}

NEXT_RE = re.compile(r"NEXT:\s*([A-Za-z]+)")


def make_client(script: list[str] | None = None):
    """The real OpenAI client, or (tests / QA only) a scripted client that replays fixed replies."""
    if config.LLM_MODE == "fake" and config.APP_ENV != "production":
        from autogen_ext.models.replay import ReplayChatCompletionClient
        return ReplayChatCompletionClient(script or ["{}"], model_info=MODEL_INFO)
    from autogen_ext.models.openai import OpenAIChatCompletionClient
    return OpenAIChatCompletionClient(model=config.OPENAI_MODEL, api_key=config.OPENAI_API_KEY,
                                      max_tokens=1500, model_info=MODEL_INFO)


def extract_json(text: str) -> dict:
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        return {}
    try:
        v = json.loads(m.group(0))
        return v if isinstance(v, dict) else {}
    except json.JSONDecodeError:
        return {}


class ToolAgent(BaseChatAgent):
    """A sub-agent that runs Python instead of calling the AI (e.g. the Executor)."""

    def __init__(self, name: str, description: str, work: Callable[[list[BaseChatMessage]], Awaitable[str]]):
        super().__init__(name, description=description)
        self._work = work
        self._seen: list[BaseChatMessage] = []

    @property
    def produced_message_types(self):
        return (TextMessage,)

    async def on_messages(self, messages: Sequence[BaseChatMessage], cancellation_token: CancellationToken) -> Response:
        self._seen.extend(messages)
        text = await self._work(self._seen)
        return Response(chat_message=TextMessage(content=text, source=self.name))

    async def on_reset(self, cancellation_token: CancellationToken) -> None:
        self._seen = []


async def run_managed(client, manager, workers: list, task: str, *, max_messages: int,
                      guard: Callable[[str, list], str] | None = None,
                      on_message: Callable[[str, str], None] | None = None) -> dict:
    """Runs the group chat. Returns {"final": dict|None, "messages": [...], "tokens_in": n, "tokens_out": n}."""
    names = [w.name for w in workers]
    history: list[BaseChatMessage] = []

    def selector(messages):
        last = messages[-1]
        if last.source != "Manager":
            return "Manager"
        m = NEXT_RE.search(str(getattr(last, "content", "")))
        choice = m.group(1) if m else ""
        choice = next((n for n in names if n.lower() == choice.lower()), names[0])
        return guard(choice, list(messages)) if guard else choice

    team = SelectorGroupChat(
        [manager] + workers, model_client=client, selector_func=selector, allow_repeated_speaker=True,
        termination_condition=TextMentionTermination("FINAL:", sources=["Manager"]) | MaxMessageTermination(max_messages),
    )
    tin = tout = 0
    final = None
    async for item in team.run_stream(task=task):
        if not isinstance(item, BaseChatMessage):
            continue
        history.append(item)
        u = getattr(item, "models_usage", None)
        if u:
            tin += u.prompt_tokens or 0
            tout += u.completion_tokens or 0
        content = str(getattr(item, "content", ""))
        if item.source == "Manager" and "FINAL:" in content:
            final = extract_json(content.split("FINAL:", 1)[1])
        if on_message and item.source != "user":
            on_message(item.source, content)
    return {"final": final, "messages": history, "tokens_in": tin, "tokens_out": tout}
