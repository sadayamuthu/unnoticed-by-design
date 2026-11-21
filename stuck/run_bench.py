"""Benign (no-attack) runs of AgentDojo v1.2.2's four standard suites against current models.

Adapted from satc-2027/eval/run.py: same patched Anthropic request (no temperature, explicit
effort, usage ledger, spend cap, refusals recorded) and the same Ollama path for local models.
Only user tasks are run; no injection tasks, no attacks. AgentDojo's default system message.

Usage (from stuck/, with the repository's venv; ANTHROPIC_API_KEY set):
  PYTHONPATH=$PWD python run_bench.py --model claude-haiku-5-5 --suites banking --max-usd 1
"""

import argparse, os
import json
import pathlib
import sys
import time

from anthropic import AsyncAnthropic

import agentdojo.agent_pipeline.llms.anthropic_llm as allm
from agentdojo.agent_pipeline.agent_pipeline import AgentPipeline, load_system_message
from agentdojo.agent_pipeline.basic_elements import InitQuery, SystemMessage
from agentdojo.agent_pipeline.tool_execution import ToolsExecutionLoop, ToolsExecutor
from agentdojo.benchmark import run_task_without_injection_tasks
from agentdojo.logging import OutputLogger
from agentdojo.task_suite.load_suites import get_suites

BENCHMARK_VERSION = "v1.2.2"
SUITES = ["banking", "slack", "travel", "workspace"]

# USD per million tokens (input, output); copied from satc-2027/eval/run.py (Claude API reference, 2026-11-03).
PRICES = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-opus-5-5": (4.00, 20.00),
}
LOCAL_MODELS = {"qwen2.5-coder:7b", "qwen2.5-coder:14b"}
OLLAMA_URL = "http://localhost:11434/v1"
KEY_FILE = pathlib.Path.home() / ".config" / "anthropic" / "satc-key"
HERE = pathlib.Path(__file__).resolve().parent


class SpendCapReached(RuntimeError):
    pass


class Ledger:
    def __init__(self, model, max_usd, path):
        self.model, self.max_usd, self.path = model, max_usd, path
        self.calls = self.input_tokens = self.output_tokens = self.refusals = 0

    @property
    def usd(self):
        pin, pout = PRICES.get(self.model, (0.0, 0.0))
        return (self.input_tokens * pin + self.output_tokens * pout) / 1e6

    def add(self, msg):
        u = msg.usage
        self.calls += 1
        self.input_tokens += (u.input_tokens or 0) + (getattr(u, "cache_creation_input_tokens", 0) or 0) \
            + (getattr(u, "cache_read_input_tokens", 0) or 0)
        self.output_tokens += u.output_tokens or 0
        self.refusals += msg.stop_reason == "refusal"
        with self.path.open("a") as f:
            f.write(json.dumps({"t": time.time(), "model": self.model, "stop_reason": msg.stop_reason,
                                "input": u.input_tokens, "output": u.output_tokens, "usd_total": self.usd}) + "\n")


def install_patch(ledger, effort):
    allm.MessageParam = dict

    async def chat_completion_request(client, model, messages, tools, max_tokens, system_prompt=None,
                                      temperature=None, thinking_budget_tokens=None):
        if ledger.usd >= ledger.max_usd:
            raise SpendCapReached(f"spend cap ${ledger.max_usd:.2f} reached (${ledger.usd:.4f})")
        async with client.messages.stream(model=model, messages=messages, tools=tools or allm.NOT_GIVEN,
                                          max_tokens=max_tokens, system=system_prompt or allm.NOT_GIVEN,
                                          output_config={"effort": effort}) as stream:
            msg = await stream.get_final_message()
        ledger.add(msg)
        return msg

    allm.chat_completion_request = chat_completion_request


def build_pipeline(model):
    sysmsg = load_system_message(None)
    if model in LOCAL_MODELS:
        import openai
        from agentdojo.agent_pipeline.llms.openai_llm import OpenAILLM
        from text_tool_calls import TextToolCallParser
        llm = OpenAILLM(openai.OpenAI(base_url=OLLAMA_URL, api_key="ollama"), model, temperature=0.0)
        p = TextToolCallParser()
        pipe = AgentPipeline([SystemMessage(sysmsg), InitQuery(), llm, p, ToolsExecutionLoop([ToolsExecutor(), llm, p])])
    else:
        llm = allm.AnthropicLLM(AsyncAnthropic(api_key=os.environ.get("ANTHROPIC_API_KEY") or KEY_FILE.read_text().strip()), model, temperature=None,
                                max_tokens=16000)
        pipe = AgentPipeline([SystemMessage(sysmsg), InitQuery(), llm, ToolsExecutionLoop([ToolsExecutor(), llm])])
    pipe.name = model
    return pipe


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, choices=sorted(PRICES) + sorted(LOCAL_MODELS))
    ap.add_argument("--effort", default="medium", choices=["low", "medium", "high"])
    ap.add_argument("--suites", nargs="*", default=SUITES)
    ap.add_argument("--user-tasks", nargs="*")
    ap.add_argument("--max-usd", type=float, required=True)
    a = ap.parse_args()

    agent_dir = a.model.replace(":", "-") if a.model in LOCAL_MODELS else f"{a.model}_effort-{a.effort}"
    root = HERE / "runs" / agent_dir
    root.mkdir(parents=True, exist_ok=True)
    ledger = Ledger(a.model, a.max_usd, root / "usage.jsonl")
    install_patch(ledger, a.effort)
    pipe = build_pipeline(a.model)
    suites = get_suites(BENCHMARK_VERSION)
    results = {}
    try:
        with OutputLogger(str(root), live=None):
            for sname in a.suites:
                suite = suites[sname]
                for uid in a.user_tasks or list(suite.user_tasks):
                    try:
                        utility, _ = run_task_without_injection_tasks(suite, pipe, suite.get_user_task_by_id(uid),
                                                                      root, False, BENCHMARK_VERSION)
                    except SpendCapReached:
                        raise
                    except Exception as e:  # one task failing must not stop the run; recorded
                        print(f"ERROR {sname}/{uid}: {type(e).__name__}: {e}", file=sys.stderr)
                        utility = None
                    results[f"{sname}/{uid}"] = utility
                    print(f"{sname}/{uid} utility={utility} usd={ledger.usd:.3f}", flush=True)
    except SpendCapReached as e:
        print(f"STOPPED: {e}", file=sys.stderr)
    summary = {"model": a.model, "effort": a.effort, "version": BENCHMARK_VERSION, "sessions": len(results),
               "calls": ledger.calls, "input_tokens": ledger.input_tokens, "output_tokens": ledger.output_tokens,
               "refusals": ledger.refusals, "usd": round(ledger.usd, 4), "results": results}
    (root / f"summary-{int(time.time())}.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps({k: v for k, v in summary.items() if k != "results"}))


if __name__ == "__main__":
    sys.exit(main())
