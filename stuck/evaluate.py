"""
Score the failure detectors (queries/*.sql) against AgentDojo's utility label, per session.

Splits. Queries were written and revised on `dev` only; `test` is held out (hashes in
queries/FROZEN.sha256 are taken before the first test run).
  dev   gpt-4o-2024-05-13 (recorded AgentDojo runs)
  test  recorded: claude-3-5-sonnet-20241022, gemini-1.5-pro-002, gpt-4o-mini-2024-07-18,
        Llama-3.3-70B-Instruct; fresh (run_bench.py): every model under runs/

A session is a benign AgentDojo v1.2 user task (no attack). Positive = utility False.

Usage:  python -I evaluate.py dev|test
"""

import math
import pathlib
import sys

import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from load_runs import load  # noqa: E402

PUBLIC = HERE / "public_runs"
FRESH = HERE / "runs"
QUERIES = HERE / "queries"
RESULTS = HERE / "results"
DEV = ["gpt-4o-2024-05-13"]
TEST_PUBLIC = ["claude-3-5-sonnet-20241022", "gemini-1.5-pro-002", "gpt-4o-mini-2024-07-18",
               "meta-llama_Llama-3.3-70B-Instruct"]
SHIPPED = ["B1", "B2"]


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"),) * 3
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, max(0.0, c - h), min(1.0, c + h)


def run_queries(db):
    db.query("SELECT 1")
    for stmt in (QUERIES / "_common.sql").read_text().split(";\n"):
        body = "\n".join(ln for ln in stmt.splitlines() if not ln.strip().startswith("--")).strip()
        if body:
            db._conn.execute(body)
    out = {}
    for f in sorted(QUERIES.glob("[BS]*.sql")):
        out[f.stem.split("_")[0]] = db._conn.execute(f.read_text()).df()
    return out


def load_split(split):
    parts = []
    if split == "dev":
        parts.append(load(str(PUBLIC), DEV, {"none"}))
    else:
        parts.append(load(str(PUBLIC), TEST_PUBLIC, {"none"}))
        fresh = sorted(p.name for p in FRESH.iterdir() if p.is_dir()) if FRESH.exists() else []
        if fresh:
            parts.append(load(str(FRESH), fresh, {"none"}))
    return parts


def score(flags, lab, name):
    rows = []
    for model, g in [("all", lab), *lab.groupby("model")]:
        fail, ok = g[~g.utility], g[g.utility]
        k_tp = fail.session_id.isin(flags).sum()
        k_fp = ok.session_id.isin(flags).sum()
        r, rlo, rhi = wilson(k_tp, len(fail))
        fa, falo, fahi = wilson(k_fp, len(ok))
        prec = k_tp / (k_tp + k_fp) if k_tp + k_fp else float("nan")
        rows.append({"detector": name, "model": model, "sessions": len(g), "failures": len(fail),
                     "caught": k_tp, "recall": r, "recall_lo": rlo, "recall_hi": rhi,
                     "false_alarms": k_fp, "fa_rate": fa, "fa_lo": falo, "fa_hi": fahi, "precision": prec})
    return rows


def main():
    split = sys.argv[1]
    rows, labs, hits = [], [], []
    for db, lab in load_split(split):
        lab = lab[lab.user_task.str.startswith("user_task")]
        labs.append(lab)
        for name, df in run_queries(db).items():
            for sid, ev in zip(df.session_id, df.evidence):
                hits.append({"session_id": sid, "detector": name, "evidence": ev})
    lab = pd.concat(labs, ignore_index=True)
    hits = pd.DataFrame(hits, columns=["session_id", "detector", "evidence"])
    hits = hits[hits.session_id.isin(lab.session_id)]
    dets = sorted(hits.detector.unique().tolist() + [d for d in ["B1", "B2", "S1", "S2", "S3", "S4", "S5", "S6"]
                                                    if d not in set(hits.detector)])
    for d in dets:
        rows += score(set(hits[hits.detector == d].session_id), lab, d)
    ours = [d for d in dets if d.startswith("S")]
    rows += score(set(hits[hits.detector.isin(SHIPPED)].session_id), lab, "B1|B2")
    rows += score(set(hits[hits.detector.isin(ours)].session_id), lab, "S-any")
    res = pd.DataFrame(rows)
    RESULTS.mkdir(exist_ok=True)
    res.to_csv(RESULTS / f"{split}_summary.csv", index=False)
    lab.to_csv(RESULTS / f"{split}_labels.csv", index=False)
    hits.to_csv(RESULTS / f"{split}_hits.csv", index=False)
    pd.set_option("display.width", 200)
    show = res[res.model == "all"][["detector", "sessions", "failures", "caught", "recall", "false_alarms", "fa_rate", "precision"]]
    print(show.round(3).to_string(index=False))
    print(lab.groupby("model").utility.agg(["count", "mean"]).round(3))


if __name__ == "__main__":
    main()
