"""Generate report and slide figures from analysis/summary.json."""
import json
import pathlib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from matplotlib.colors import LinearSegmentedColormap

ROOT = pathlib.Path(__file__).resolve().parent.parent
FIG = ROOT / "analysis" / "figures"
FIG.mkdir(parents=True, exist_ok=True)
SUMMARY = json.loads((ROOT / "analysis" / "summary.json").read_text(encoding="utf-8"))

SURFACE = "#fcfcfb"
INK = "#0b0b0b"
INK2 = "#52514e"
MUTED = "#898781"
GRID = "#e1e0d9"
AXIS = "#c3c2b7"
BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
BLUE_DARK, BLUE_MID, BLUE_LIGHT = "#184f95", "#3987e5", "#9ec5f4"

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9,
    "text.color": INK, "axes.labelcolor": INK2, "xtick.color": MUTED, "ytick.color": MUTED,
    "axes.edgecolor": AXIS, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.7,
    "axes.axisbelow": True, "figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
    "savefig.facecolor": SURFACE, "savefig.dpi": 300,
})


def clean(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.tick_params(length=0)


def pipeline():
    fig, ax = plt.subplots(figsize=(7.6, 2.3))
    ax.set_xlim(0, 10.6); ax.set_ylim(0, 3); ax.axis("off")
    stages = [
        ("1  Generate", "72 contracts\n2 tiers x 5 tasks", BLUE),
        ("2  Compile", "solc 0.8.24\nbytecode + ABI", BLUE),
        ("3  Static", "Slither\n102 detectors", AQUA),
        ("4  LLM audit", "DeepSeek Flash\nJSON schema", ORANGE),
        ("5  Label", "50 contracts\nSWC checklist", BLUE_DARK),
        ("6  Analyze", "coverage / cost\nexploitability", BLUE_DARK),
    ]
    w, h, gap = 1.5, 0.98, 0.26
    x = 0.18
    for i, (title, sub, color) in enumerate(stages):
        box = FancyBboxPatch((x, 1.22), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                             linewidth=0, facecolor=color)
        ax.add_patch(box)
        ax.text(x + w / 2, 1.22 + h * 0.62, title, ha="center", va="center",
                color="white", fontsize=8.2, fontweight="bold")
        ax.text(x + w / 2, 1.22 + h * 0.24, sub, ha="center", va="center",
                color="white", fontsize=6.3, alpha=0.95)
        if i < len(stages) - 1:
            ax.add_patch(FancyArrowPatch((x + w + 0.03, 1.71), (x + w + gap - 0.03, 1.71),
                                         arrowstyle="-|>", mutation_scale=9, color=MUTED, lw=1))
        x += w + gap
    ax.text(0.18, 0.45, "Corpus: 60 core + 12 prompt-variation contracts, plus a 40-contract SmartBugs human baseline",
            ha="left", va="center", color=INK2, fontsize=7.4)
    fig.tight_layout()
    fig.savefig(FIG / "pipeline.png", bbox_inches="tight")
    plt.close(fig)


def coverage():
    all_cats = SUMMARY["categories"]["hybrid"]
    cats = [c for c in all_cats if all_cats[c]["tp"] + all_cats[c]["fn"] >= 5]
    labels = [all_cats[c]["tp"] + all_cats[c]["fn"] for c in cats]
    order = np.argsort(labels)[::-1]
    cats = [cats[i] for i in order]
    configs = ["static", "llm", "hybrid"]
    data = np.array([[SUMMARY["categories"][cfg][c]["coverage"] if SUMMARY["categories"][cfg][c]["coverage"] is not None else np.nan
                      for cfg in configs] for c in cats])
    cmap = LinearSegmentedColormap.from_list("blue_seq", ["#cde2fb", "#86b6ef", "#3987e5", "#184f95"])
    fig, ax = plt.subplots(figsize=(4.15, 3.45))
    im = ax.imshow(data, cmap=cmap, vmin=0, vmax=1, aspect="auto")
    ax.set_xticks(range(3)); ax.set_xticklabels(["Static", "LLM", "Hybrid"], fontsize=8)
    ax.set_yticks(range(len(cats)))
    ax.set_yticklabels([c.replace("_", " ") for c in cats], fontsize=7.8)
    for i in range(len(cats)):
        for j in range(3):
            v = data[i, j]
            if np.isnan(v):
                ax.text(j, i, "n/a", ha="center", va="center", fontsize=7, color=MUTED)
            else:
                ax.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=7.4,
                        color="white" if v > 0.55 else INK)
    ax.set_xticks(np.arange(-0.5, 3, 1), minor=True)
    ax.set_yticks(np.arange(-0.5, len(cats), 1), minor=True)
    ax.grid(which="minor", color=SURFACE, linewidth=2)
    ax.tick_params(which="minor", length=0)
    ax.grid(which="major", visible=False)
    for s in ax.spines.values():
        s.set_visible(False)
    cb = fig.colorbar(im, ax=ax, fraction=0.04, pad=0.03)
    cb.set_label("coverage (recall)", fontsize=7.2, color=INK2)
    cb.ax.tick_params(labelsize=6.6, length=0)
    cb.outline.set_visible(False)
    fig.tight_layout()
    fig.savefig(FIG / "coverage_heatmap.png", bbox_inches="tight")
    plt.close(fig)


def cost_frontier():
    cfg = SUMMARY["configs"]; cost = SUMMARY["cost"]
    names = ["static", "llm", "hybrid"]
    colors = {"static": BLUE, "llm": ORANGE, "hybrid": AQUA}
    fig, axes = plt.subplots(1, 2, figsize=(7.0, 2.55))
    for ax, xkey, xlabel in ((axes[0], "mean_wall_s", "mean wall-clock seconds per contract"),
                             (axes[1], "mean_usd", "mean USD per contract")):
        for n in names:
            x = cost[n][xkey]; y = cfg[n]["f1"]
            ax.scatter([x], [y], s=70, color=colors[n], zorder=3, edgecolor=SURFACE, linewidth=2)
            if xkey == "mean_usd":
                if n == "llm":
                    dx, dy, ha = -8, -14, "right"
                elif n == "hybrid":
                    dx, dy, ha = 8, 8, "left"
                else:
                    dx, dy, ha = 4, -14, "left"
            else:
                if n == "llm":
                    dx, dy, ha = 8, -14, "left"
                else:
                    dx, dy, ha = 8, 5, "left"
            ax.annotate(f"{n}\nF1 {y:.2f}", (x, y), xytext=(dx, dy), textcoords="offset points",
                        fontsize=7, color=INK2, ha=ha, va="bottom")
        ax.set_xlabel(xlabel, fontsize=7.6)
        ax.set_ylabel("F1 (finding level)", fontsize=7.6)
        ax.set_ylim(0, 1.02)
        clean(ax)
        ax.tick_params(labelsize=7)
    fig.tight_layout()
    fig.savefig(FIG / "cost_frontier.png", bbox_inches="tight")
    plt.close(fig)


def exploitability():
    gen = SUMMARY["exploitability"]["generated"]
    human = SUMMARY["exploitability"]["human"]["all"]
    groups = [("all generated", gen["all"]), ("Flash-generated", gen.get("flash", {})),
              ("Pro-generated", gen.get("pro", {})), ("human baseline", human)]
    groups = [(n, v) for n, v in groups if v]
    fig, ax = plt.subplots(figsize=(6.2, 2.35))
    y = np.arange(len(groups))
    left = np.zeros(len(groups))
    for key, color in (("E1", BLUE_DARK), ("E2", BLUE_MID), ("E3", BLUE_LIGHT)):
        vals = np.array([v[key] for _, v in groups])
        ax.barh(y, vals, left=left, color=color, height=0.62, edgecolor=SURFACE, linewidth=2, label=key)
        for i, v in enumerate(vals):
            if v:
                ax.text(left[i] + v / 2, y[i], str(v), ha="center", va="center", fontsize=7,
                        color="white" if key != "E3" else INK)
        left += vals
    ax.set_yticks(y)
    ax.set_yticklabels([f"{n}  ({(v['E1']+v['E2'])/max(1,v['n'])*100:.0f}% exploitable)"
                        for n, v in groups], fontsize=7.6)
    ax.set_xlabel("confirmed issues by exploitability level", fontsize=7.6)
    ax.set_xlim(0, max(left) * 1.18)
    ax.legend(frameon=False, ncol=3, fontsize=7, loc="lower right")
    clean(ax)
    ax.tick_params(labelsize=7)
    fig.tight_layout()
    fig.savefig(FIG / "exploitability.png", bbox_inches="tight")
    plt.close(fig)


def sensitivity():
    sens = SUMMARY["sensitivity"]
    models = ["flash", "pro"]
    variants = ["base", "secaware"]
    x = np.arange(len(models))
    width = 0.34
    fig, ax = plt.subplots(figsize=(3.6, 2.5))
    for i, variant in enumerate(variants):
        vals = [sens[f"{m}/{variant}"]["mean_llm_findings"] for m in models]
        bars = ax.bar(x + (i - 0.5) * width, vals, width=width * 0.92,
                      color=[BLUE, ORANGE][i], label=variant, edgecolor=SURFACE, linewidth=1)
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, v + 0.05, f"{v:.1f}", ha="center", va="bottom",
                    fontsize=7, color=INK2)
    ax.set_xticks(x); ax.set_xticklabels(["Flash", "Pro"], fontsize=8)
    ax.set_ylabel("mean LLM findings / contract", fontsize=7.6)
    ax.set_ylim(0, max(sens[f"{m}/{v}"]["mean_llm_findings"] for m in models for v in variants) * 1.3 + 0.3)
    ax.legend(frameon=False, fontsize=7, loc="upper right")
    clean(ax)
    ax.tick_params(labelsize=7)
    fig.tight_layout()
    fig.savefig(FIG / "sensitivity.png", bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    pipeline()
    coverage()
    cost_frontier()
    exploitability()
    sensitivity()
    print("figures written to", FIG)
