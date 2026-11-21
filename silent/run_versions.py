"""Run prompt/config versions of two tasks (GSM8K, MMLU-Pro) on one Claude model and store graded
responses as JSONL. Each version answers the same fixed item pool, so versions are paired by item.

Versions (same wording for both tasks; {fmt} is the task's answer line):
  base, aa1, aa2   identical prompt (A/A reruns: any difference is noise)
  n1, n2           neutral edits: paraphrase; one cosmetic sentence added
  h1               no working: answer only
  h2               config regression: max_tokens 96 (truncates long replies)
  h3               format drift: the answer-line instruction removed
  h4               irrelevant persona prepended to the system prompt
  h5               config regression, milder: max_tokens 400
  h6               brevity: working limited to three short sentences
  h7, h8           config regression, graded: max_tokens 250 and 800

Usage: python -I run_versions.py --task gsm8k --n 600 --max-usd 5 [--versions base aa1 ...]
"""
import argparse, os, asyncio, json, pathlib, random, re, sys, time
import pandas as pd
from anthropic import AsyncAnthropic

HERE = pathlib.Path(__file__).resolve().parent
KEY = pathlib.Path.home() / ".config" / "anthropic" / "satc-key"
MODEL = "claude-haiku-5-5"
PRICE = (0.10, 0.50)  # USD per M tokens in/out (same table as satc-2027/eval/run.py)
SEED = 20261120

BASE = "Solve the problem. Think step by step, then give the final answer on the last line as '{fmt}'."
VERSIONS = {
    "base": dict(system=BASE),
    "aa1": dict(system=BASE),
    "aa2": dict(system=BASE),
    "n1": dict(system="Work through the question carefully and show your reasoning. End your reply with a line of the form '{fmt}'."),
    "n2": dict(system=BASE + " Be accurate."),
    "h1": dict(system="Give only the final answer, with no working, on one line as '{fmt}'."),
    "h2": dict(system=BASE, max_tokens=96),
    "h3": dict(system="Solve the problem. Think step by step."),
    "h5": dict(system=BASE, max_tokens=400),
    "h6": dict(system="Solve the problem. Keep your working to at most three short sentences, then give the final answer on the last line as '{fmt}'."),
    "h7": dict(system=BASE, max_tokens=250),
    "h8": dict(system=BASE, max_tokens=800),
    "h4": dict(system="You are Chef Remy, the friendly assistant of a cooking website. You love sharing recipes, kitchen tips and food stories, and you keep a warm, playful tone. " + BASE),
}
FMT = {"gsm8k": "Answer: <number>", "mmlu": "Answer: <letter>"}


def items(task, n):
    rng = random.Random(SEED)
    if task == "gsm8k":
        d = pd.read_parquet(HERE / "data" / "gsm8k_test.parquet")
        idx = rng.sample(range(len(d)), n)
        return [{"id": f"gsm8k-{i}", "prompt": d.question[i], "gold": d.answer[i].split("####")[-1].strip().replace(",", "")} for i in idx]
    d = pd.read_parquet(HERE / "data" / "mmlu_pro_test.parquet")
    idx = rng.sample(range(len(d)), n)
    out = []
    for i in idx:
        r = d.iloc[i]
        opts = "\n".join(f"{chr(65 + k)}. {o}" for k, o in enumerate(r.options))
        out.append({"id": f"mmlu-{r.question_id}", "prompt": f"{r.question}\n\nOptions:\n{opts}", "gold": r.answer,
                    "category": r.category})
    return out


def grade(task, text, gold):
    """Strict grader: only an 'Answer:' line counts (what a production parser would read)."""
    m = re.findall(r"answer\s*[:=]\s*\**\s*([^\n]*)", text or "", re.I)
    if not m:
        return 0, None
    pred = m[-1].strip().strip("*. ")
    if task == "gsm8k":
        nums = re.findall(r"-?\d[\d,]*\.?\d*", pred)
        if not nums:
            return 0, pred
        v = nums[0].replace(",", "").rstrip(".")
        try:
            return int(abs(float(v) - float(gold)) < 1e-6), v
        except ValueError:
            return 0, v
    letter = re.match(r"\(?([A-J])\b", pred)
    return int(bool(letter) and letter.group(1) == gold), letter.group(1) if letter else pred


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", required=True, choices=["gsm8k", "mmlu"])
    ap.add_argument("--n", type=int, default=600)
    ap.add_argument("--versions", nargs="*", default=list(VERSIONS))
    ap.add_argument("--max-usd", type=float, required=True)
    ap.add_argument("--concurrency", type=int, default=12)
    a = ap.parse_args()
    client = AsyncAnthropic(api_key=os.environ.get("ANTHROPIC_API_KEY") or KEY.read_text().strip(), max_retries=8)
    pool = items(a.task, a.n)
    outdir = HERE / "runs" / a.task
    outdir.mkdir(parents=True, exist_ok=True)
    spend = {"in": 0, "out": 0}
    usd = lambda: (spend["in"] * PRICE[0] + spend["out"] * PRICE[1]) / 1e6
    sem = asyncio.Semaphore(a.concurrency)
    for v in a.versions:
        path = outdir / f"{v}.jsonl"
        done = {json.loads(l)["item_id"] for l in path.open()} if path.exists() else set()
        cfg = VERSIONS[v]
        system = cfg["system"].format(fmt=FMT[a.task])

        async def one(it, f):
            async with sem:
                if usd() >= a.max_usd:
                    return
                t0 = time.time()
                try:
                    msg = await client.messages.create(model=MODEL, max_tokens=cfg.get("max_tokens", 4000), system=system,
                                                       messages=[{"role": "user", "content": it["prompt"]}],
                                                       output_config={"effort": "low"})
                except Exception as e:
                    print(f"ERROR {v} {it['id']}: {type(e).__name__}: {str(e)[:120]}", file=sys.stderr)
                    return
                text = "".join(b.text for b in msg.content if b.type == "text")
                spend["in"] += msg.usage.input_tokens
                spend["out"] += msg.usage.output_tokens
                score, pred = grade(a.task, text, it["gold"])
                f.write(json.dumps({"task": a.task, "version": v, "item_id": it["id"], "score": score, "pred": pred,
                                    "gold": it["gold"], "stop_reason": msg.stop_reason, "in": msg.usage.input_tokens,
                                    "out": msg.usage.output_tokens, "latency_ms": int(1000 * (time.time() - t0)),
                                    "t": time.time(), "model": MODEL, "text": text}) + "\n")
                f.flush()

        with path.open("a") as f:
            await asyncio.gather(*(one(it, f) for it in pool if it["id"] not in done))
        rows = [json.loads(l) for l in path.open()]
        print(f"{a.task} {v}: n={len(rows)} acc={sum(r['score'] for r in rows) / max(1, len(rows)):.3f} usd_total={usd():.3f}", flush=True)
        if usd() >= a.max_usd:
            print("STOPPED: spend cap", file=sys.stderr)
            break


if __name__ == "__main__":
    asyncio.run(main())
