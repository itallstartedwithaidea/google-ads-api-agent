"""The tool list sent to Claude must match the code, and the chat loop must survive odd replies."""

import inspect
import re
from types import SimpleNamespace as NS

import pytest
from fake_google_ads import ROOT, load_action

from deploy.orchestrator import REFUSED, GoogleAdsAgent
from deploy.tool_schemas import MAIN_AGENT_TOOLS, TOOL_TO_ACTION_FILE


@pytest.mark.parametrize("tool", MAIN_AGENT_TOOLS, ids=lambda t: t["name"])
def test_schema_matches_code(tool, monkeypatch):
    path = TOOL_TO_ACTION_FILE[tool["name"]]
    module, _ = load_action(path.removeprefix("actions/"), monkeypatch)
    params = inspect.signature(module.run).parameters
    schema = tool["input_schema"]
    if not any(p.kind is p.VAR_KEYWORD for p in params.values()):
        assert not set(schema["properties"]) - set(params)
    needed = {n for n, p in params.items() if p.default is p.empty and p.kind is not p.VAR_KEYWORD}
    assert needed <= set(schema.get("required", []))

    source = (ROOT / path).read_text()
    handled = set(re.findall(r"""(?:action|operation) == ["'](\w+)["']""", source))
    offered = set(schema["properties"].get("action", schema["properties"].get("operation", {})).get("enum", []))
    assert handled <= offered
    # list_search_terms is the default path, so the code never compares against it
    assert all(f'"{a}"' in source or f"'{a}'" in source for a in offered - {"list_search_terms"})


def agent_with(*replies):
    agent = GoogleAdsAgent(api_key="test", repo_root=str(ROOT), credentials={})
    replies = iter(replies)
    agent.client = NS(messages=NS(create=lambda **kw: next(replies)))
    agent.executor = NS(execute=lambda name, args: '{"status": "success"}')
    return agent


def text(value):
    return NS(type="text", text=value)


def test_tool_call_then_answer():
    call = NS(type="tool_use", id="1", name="query_planner", input={})
    agent = agent_with(
        NS(stop_reason="tool_use", content=[NS(type="thinking", thinking="x"), call]),
        NS(stop_reason="end_turn", content=[NS(type="thinking", thinking="x"), text("done")]),
    )
    assert agent.chat("hi") == "done"
    assert [m["role"] for m in agent.conversation_history] == ["user", "assistant", "user", "assistant"]


def test_refusal_leaves_no_trace():
    agent = agent_with(NS(stop_reason="refusal", content=[]))
    assert agent.chat("hi") == REFUSED
    assert agent.conversation_history == []


def test_cut_off_reply_keeps_only_text():
    call = NS(type="tool_use", id="1", name="query_planner", input={})
    agent = agent_with(NS(stop_reason="max_tokens", content=[text("partial"), call]))
    assert agent.chat("hi").startswith("partial")
    assert isinstance(agent.conversation_history[-1]["content"], str)
