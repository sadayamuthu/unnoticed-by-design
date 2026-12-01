"""Figure: per model, the failed sessions split into caught by S-any, caught only by the shipped
checks, and missed by both. Writes out/fig-coverage.pdf.  python -I make_figure.py"""
import pathlib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "out"  # artifact repo: tables and figures go to <study>/out/
OUT.mkdir(exist_ok=True)
lab = pd.read_csv(HERE / "results" / "test_labels.csv")
hits = pd.read_csv(HERE / "results" / "test_hits.csv")
s_ids = set(hits[hits.detector.str.startswith("S")].session_id)
b_ids = set(hits[hits.detector.isin(["B1", "B2"])].session_id)
NAMES = {"claude-sonnet-5-5_effort-medium": "Claude Sonnet 5.5", "claude-opus-5-5_effort-medium": "Claude Opus 5.5",
         "claude-haiku-5-5_effort-medium": "Claude Haiku 5.5", "claude-3-5-sonnet-20241022": "Claude 3.5 Sonnet",
         "gpt-4o-mini-2024-07-18": "GPT-4o-mini", "gemini-1.5-pro-002": "Gemini 1.5 Pro",
         "meta-llama_Llama-3.3-70B-Instruct": "Llama 3.3 70B", "qwen2.5-coder-14b": "Qwen2.5-Coder 14B",
         "qwen2.5-coder-7b": "Qwen2.5-Coder 7B"}
rows = []
for m, g in lab.groupby("model"):
    f = g[~g.utility]
    s = f.session_id.isin(s_ids)
    b = f.session_id.isin(b_ids) & ~s
    rows.append({"model": NAMES[m], "n": len(f), "succ": g.utility.mean(), "S": s.mean(), "Bonly": b.mean(),
                 "miss": 1 - s.mean() - b.mean()})
d = pd.DataFrame(rows).sort_values("succ")  # weakest at the bottom
# Reference palette slots 1-2 for the two caught groups; a neutral for "missed" (not a series hue).
COL = {"S": "#2a78d6", "Bonly": "#eb6834", "miss": "#d4d3ce"}
LAB = {"S": "Caught by S-any", "Bonly": "Caught only by B-any", "miss": "Missed by both"}
TEXT, MUTED = "#0b0b0b", "#52514e"
plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Times", "DejaVu Serif"],
                     "font.size": 7, "axes.edgecolor": MUTED, "xtick.color": MUTED, "ytick.color": TEXT,
                     "pdf.fonttype": 42})
fig, ax = plt.subplots(figsize=(3.5, 2.35))
y = range(len(d))
left = [0.0] * len(d)
for k in ["S", "Bonly", "miss"]:
    vals = (100 * d[k]).tolist()
    ax.barh(list(y), vals, left=left, color=COL[k], height=0.62, edgecolor="#ffffff", linewidth=1.0, label=LAB[k])
    left = [a + b for a, b in zip(left, vals)]
for i, (_, r) in enumerate(d.iterrows()):
    if r.S >= 0.12:
        ax.text(100 * r.S / 2, i, f"{100 * r.S:.0f}%", ha="center", va="center", fontsize=6, color="#ffffff")
ax.set_yticks(list(y))
ax.set_yticklabels([f"{r.model} ({r.n})" for _, r in d.iterrows()])
ax.set_xlim(0, 100); ax.set_xticks([0, 25, 50, 75, 100])
ax.set_xlabel("Share of failed sessions (%)")
for sp in ("top", "right", "left"):
    ax.spines[sp].set_visible(False)
ax.tick_params(axis="y", length=0)
ax.legend(loc="lower center", bbox_to_anchor=(0.42, 1.0), ncol=3, frameon=False, fontsize=6, handlelength=1.2,
          columnspacing=0.9)
fig.subplots_adjust(left=0.33, right=0.98, bottom=0.17, top=0.9)
fig.savefig(OUT / "fig-coverage.pdf")
fig.savefig(OUT / "fig-coverage.png", dpi=200)
print(d.round(3).to_string(index=False))
