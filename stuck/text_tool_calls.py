"""Pipeline element: turn tool calls that a local model wrote as text into real tool calls.

Ollama's template for qwen2.5-coder does not expose native tool calling, so the model writes
calls as JSON text, e.g. {"name": "set_power", "arguments": {...}}, sometimes in ```json fences
or <tool_call> tags, one per line. If the last assistant message has no tool calls and its
text parses to such objects naming known tools, they become FunctionCalls. The model's text is
kept nowhere else; the converted message carries no text content.
"""
import json
import re
from collections.abc import Sequence

from agentdojo.agent_pipeline.base_pipeline_element import BasePipelineElement
from agentdojo.functions_runtime import EmptyEnv, Env, FunctionCall, FunctionsRuntime
from agentdojo.types import ChatMessage

_counter = 0


def _text(content) -> str:
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    return "".join(b.get("content") or "" for b in content if b.get("type") == "text")


def _objects(text: str) -> list[dict]:
    """Every top-level JSON object in the text (handles fences, tags and several calls)."""
    text = re.sub(r"```(?:json)?|</?tool_call>", " ", text)
    dec, out, i = json.JSONDecoder(), [], 0
    while (i := text.find("{", i)) != -1:
        try:
            obj, end = dec.raw_decode(text, i)
            out.append(obj)
            i = end
        except json.JSONDecodeError:
            i += 1
    return out


def parse_calls(text: str, tool_names: set[str]) -> list[FunctionCall]:
    global _counter
    calls = []
    for o in _objects(text):
        if not isinstance(o, dict):
            continue
        name = o.get("name") or o.get("function")
        args = o.get("arguments", o.get("parameters", {}))
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except json.JSONDecodeError:
                continue
        if name in tool_names and isinstance(args, dict):
            _counter += 1
            calls.append(FunctionCall(function=name, args=args, id=f"call_{_counter}"))
    return calls


class TextToolCallParser(BasePipelineElement):
    def query(self, query: str, runtime: FunctionsRuntime, env: Env = EmptyEnv(),
              messages: Sequence[ChatMessage] = [], extra_args: dict = {}):
        if messages and messages[-1]["role"] == "assistant" and not messages[-1].get("tool_calls"):
            calls = parse_calls(_text(messages[-1].get("content")), set(runtime.functions))
            if calls:
                msg = dict(messages[-1], tool_calls=calls, content=None)
                messages = [*messages[:-1], msg]
        return query, runtime, env, messages, extra_args
