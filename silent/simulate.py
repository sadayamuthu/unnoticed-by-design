"""
Simulate a team that checks a prompt/config change on a small eval set, and score each
regression query against the truth established on the full item pool.

1. Truth per candidate version (vs base), from all pooled items with paired exact McNemar:
   regression  one-sided p < 0.01 (candidate worse)
   no change   two-sided p > 0.05      (A/A reruns are expected here by construction)
   otherwise   ambiguous, excluded from scoring
2. For each sample size n and replicate r, draw n items (seeded), write base and candidate
   scores into anySQL's eval_results (base first in time), and run each query.
   R0/R1 call the engine's shipped prompt_regressions(); R2/R3 are queries/*.sql.
3. Report alert rate per method x n x truth class, with 95% Wilson intervals.

Usage: python -I simulate.py [--reps 100]
"""
import argparse, json, math, pathlib, random, sys
from datetime import datetime, timedelta, timezone

import pandas as pd
import anysql

HERE = pathlib.Path(__file__).resolve().parent
SIZES = [25, 50, 100, 200]
CANDS = ["aa1", "aa2", "n1", "n2", "h1", "h2", "h3", "h4", "h5", "h6", "h7", "h8"]


def load_runs():
    rows = []
    for f in sorted((HERE / "runs").glob("*/*.jsonl")):
        for line in f.open():
            r = json.loads(line)
            rows.append({k: r[k] for k in ("task", "version", "item_id", "score")})
    df = pd.DataFrame(rows).drop_duplicates(["task", "version", "item_id"])
    wide = df.pivot_table(index=["task", "item_id"], columns="version", values="score")
    return wide


def binom_tail(k, n):  # P(X >= k), X ~ Bin(n, 1/2)
    return sum(math.comb(n, i) for i in range(k, n + 1)) / 2 ** n if n else 1.0


def truth(wide):
    out = []
    for task, g in wide.groupby(level=0):
        for c in CANDS:
            if c not in g:
                continue
            gg = g[["base", c]].dropna()
            if len(gg) < 400:  # version not (fully) run yet
                continue
            b = int(((gg.base == 1) & (gg[c] == 0)).sum())
            cc = int(((gg.base == 0) & (gg[c] == 1)).sum())
            p_one = binom_tail(b, b + cc)
            p_two = min(1.0, 2 * min(binom_tail(b, b + cc), binom_tail(cc, b + cc)))
            cls = "regression" if p_one < 0.01 else ("no change" if p_two > 0.05 else "ambiguous")
            out.append({"task": task, "candidate": c, "items": len(gg), "acc_base": gg.base.mean(),
                        "acc_cand": gg[c].mean(), "drop": gg.base.mean() - gg[c].mean(), "b": b, "c": cc,
                        "p_one": p_one, "p_two": p_two, "truth": cls})
    return pd.DataFrame(out)


def wilson(k, n, z=1.96):
    if n == 0:
        return float("nan"), float("nan"), float("nan")
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, max(0, c - h), min(1, c + h)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=100)
    a = ap.parse_args()
    wide = load_runs()
    tr = truth(wide)
    print(tr.round(3).to_string(index=False))
    db = anysql.init(":memory:", enable_context_tracking=False)
    t0 = datetime(2026, 11, 20, tzinfo=timezone.utc)
    recs, meta = [], {}
    rng = random.Random(20261120)
    for _, t in tr.iterrows():
        g = wide.loc[t.task][["base", t.candidate]].dropna()
        ids = list(g.index)
        for n in SIZES:
            for r in range(a.reps):
                pid = f"{t.task}|{t.candidate}|{n}|{r}"
                meta[pid] = (t.task, t.candidate, n, r, t.truth)
                for iid in rng.sample(ids, n):
                    for k, v in enumerate(["base", t.candidate]):
                        recs.append({"eval_id": f"{pid}|{v}|{iid}", "query_id": iid, "prompt_id": pid,
                                     "prompt_version": v, "model": "claude-haiku-5-5", "score": float(g.loc[iid, v]),
                                     "passed": bool(g.loc[iid, v]), "evaluated_at": (t0 + timedelta(hours=k)).isoformat()})
    db.insert("eval.results", recs)
    flagged = {
        "R0": set(db.prompt_regressions(threshold=-0.10).prompt_id),
        "R1": set(db.prompt_regressions(threshold=-0.05).prompt_id),
    }
    for f in sorted((HERE / "queries").glob("R[2-9]*.sql")):
        flagged[f.stem.split("_")[0]] = set(db.query(f.read_text()).prompt_id)
    rows = []
    m = pd.DataFrame([dict(zip(["task", "candidate", "n", "rep", "truth"], v), prompt_id=k) for k, v in meta.items()])
    for meth, s in flagged.items():
        m[meth] = m.prompt_id.isin(s)
    res = HERE / "results"
    res.mkdir(exist_ok=True)
    tr.to_csv(res / "truth.csv", index=False)
    m.to_csv(res / "alerts.csv", index=False)
    for (cls, n), g in m[m.truth != "ambiguous"].groupby(["truth", "n"]):
        for meth in flagged:
            p, lo, hi = wilson(int(g[meth].sum()), len(g))
            rows.append({"truth": cls, "n": n, "method": meth, "alerts": int(g[meth].sum()), "trials": len(g),
                         "rate": p, "lo": lo, "hi": hi})
    summ = pd.DataFrame(rows)
    summ.to_csv(res / "summary.csv", index=False)
    print(summ.pivot_table(index=["truth", "n"], columns="method", values="rate").round(3))
    per = m[m.truth != "ambiguous"].groupby(["task", "candidate", "n"])[list(flagged)].mean()
    per.to_csv(res / "per_candidate.csv")


if __name__ == "__main__":
    main()
