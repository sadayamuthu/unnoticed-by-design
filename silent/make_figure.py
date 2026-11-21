"""Figure: detection of moderate regressions and false-alarm rate vs items per check.
Writes out/fig-alerts.pdf. Needs matplotlib (run with any Python that has it):  python -I make_figure.py"""
import pathlib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "out"  # artefact repo: tables and figures go to <study>/out/
OUT.mkdir(exist_ok=True)
al = pd.read_csv(HERE / "results" / "alerts.csv").merge(
    pd.read_csv(HERE / "results" / "truth.csv")[["task", "candidate", "drop"]], on=["task", "candidate"])
mod = al[(al.truth == "regression") & (al["drop"] <= 0.15)].groupby("n")[["R0", "R1", "R2", "R3"]].mean()
null = al[al.truth == "no change"].groupby("n")[["R0", "R1", "R2", "R3"]].mean()

# Reference palette, categorical slots 1-4 (validated light mode); marker + dash as secondary encoding.
S = {"R3": ("R3 paired", "#2a78d6", "o", "-"), "R1": ("R1 thr. 0.05", "#eb6834", "s", "--"),
     "R2": ("R2 unpaired", "#1baf7a", "^", "-."), "R0": ("R0 thr. 0.10", "#eda100", "D", ":")}
TEXT, MUTED, GRID = "#0b0b0b", "#52514e", "#e4e3df"
plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Times", "DejaVu Serif"],
                     "font.size": 7, "axes.edgecolor": MUTED, "axes.labelcolor": TEXT,
                     "xtick.color": MUTED, "ytick.color": MUTED, "pdf.fonttype": 42})
fig, axes = plt.subplots(1, 2, figsize=(3.5, 1.95), sharey=True)
for ax, df, title in [(axes[0], mod, "(a) Moderate regressions caught"), (axes[1], null, "(b) False alarms, no change")]:
    for m, (lab, col, mk, ls) in S.items():
        ax.plot(df.index, 100 * df[m], color=col, marker=mk, ls=ls, lw=1.2, ms=3.2, label=lab, clip_on=False)
    ax.set_xscale("log", base=2)
    ax.set_xticks([25, 50, 100, 200]); ax.set_xticklabels(["25", "50", "100", "200"])
    ax.minorticks_off()
    ax.set_ylim(0, 100); ax.set_yticks([0, 25, 50, 75, 100])
    ax.grid(axis="y", color=GRID, lw=0.5); ax.set_axisbelow(True)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.set_title(title, fontsize=7, color=TEXT, pad=3)
    ax.set_xlabel("Items per check ($n$)")
axes[0].set_ylabel("Share of checks (%)")
# direct labels at the right end of panel (a)
ends = sorted(((100 * mod[m].iloc[-1], m) for m in S), reverse=True)
last = None
for y, m in ends:
    yy = y if last is None or last - y > 7 else last - 7
    axes[0].annotate(S[m][0].split()[0], (200, y), xytext=(4, yy - y), textcoords="offset points",
                     fontsize=6, color=TEXT, va="center")
    last = yy
handles, labels = axes[0].get_legend_handles_labels()
fig.legend(handles, labels, loc="upper center", ncol=4, frameon=False, fontsize=6, bbox_to_anchor=(0.5, 1.0),
           handlelength=2.2, columnspacing=0.8)
fig.subplots_adjust(left=0.12, right=0.97, bottom=0.2, top=0.78, wspace=0.18)
fig.savefig(OUT / "fig-alerts.pdf")
fig.savefig(OUT / "fig-alerts.png", dpi=200)
print(mod.round(3)); print(null.round(3))
