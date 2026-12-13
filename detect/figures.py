"""Figures for the report. Every number read from results/*/summary.json."""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

B, O, A, GREY, TXT, TXT2 = "#257de0", "#f47230", "#00b894", "#9c9c9c", "#1f1f1f", "#6b6b6b"
plt.rcParams.update({"font.size": 9, "axes.edgecolor": "#c8c8c8", "axes.labelcolor": TXT,
                     "xtick.color": TXT2, "ytick.color": TXT2, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.grid": True, "grid.color": "#ececec",
                     "grid.linewidth": 0.6, "savefig.dpi": 200})
R = lambda p: json.load(open(os.path.join("results", p, "summary.json")))
os.makedirs("figures", exist_ok=True)

# 1. time to attribution (synthetic eval)
t = R("eval")["time_to_attribution"]
n = sorted(int(x) for x in t)
fig, ax = plt.subplots(figsize=(4.6, 2.8))
for key, col, name in [("precision", B, "precision of human calls"),
                       ("recall_steered", O, "one-human fleets caught"),
                       ("refused", GREY, "refused (too little data)")]:
    y = [t[str(i)][key] for i in n]
    ax.plot(n, y, color=col, lw=2, marker="o", ms=4)
    dy = {"precision": -9, "recall_steered": 7}.get(key, 0)
    ax.annotate(name, (n[-1], y[-1]), xytext=(6, dy), textcoords="offset points", va="center", color=col, fontsize=8)
# precision counting the mimic attacker, from the same summary (counts from the verdict table)
vf = R("eval")["verdicts_full"]
n_pos = sum(sum(vf[c].values()) for c in ("human", "broadcast")); n_mim = sum(vf["mimic"].values())
pm = []
for i in n:
    r_ = t[str(i)]; tp = r_["recall_steered"] * n_pos
    fp = tp * (1 / r_["precision"] - 1) if r_["precision"] > 0 else 0
    pm.append(tp / (tp + fp + r_["mimic_passes_as_human"] * n_mim))
ax.plot(n, pm, color=B, lw=1.5, ls="--", marker="o", ms=3, mfc="white")
ax.annotate("precision incl. mimic attacker", (n[-1], pm[-1]), xytext=(6, 0), textcoords="offset points", va="center", color=B, fontsize=8)
ax.set_xscale("log"); ax.set_xticks(n); ax.set_xticklabels(n); ax.minorticks_off()
ax.set_xlabel("waits seen per agent"); ax.set_ylim(0, 1.05); ax.set_xlim(4, 330)
fig.tight_layout(); fig.savefig("figures/fig1_time_to_attribution.png"); plt.close(fig)

# 2. evasion cost, two panels
e = R("evasion")
fig, (a1, a2) = plt.subplots(1, 2, figsize=(6.4, 2.6))
x = [r["throughput_cost"] * 100 for r in e["fake"]]; y = [r["passes_as_human"] for r in e["fake"]]
a1.plot(x, y, color=B, lw=2, marker="o", ms=4)
ad = e["adaptive_fake"]
a1.scatter([r["throughput_cost"] * 100 for r in ad], [r["passes_as_human"] for r in ad], marker="D", s=22,
           facecolor="white", edgecolor=TXT, zorder=3, label="adaptive search")
a1.legend(frameon=False, fontsize=7, loc="center right")
a1.set_xlabel("throughput given up (%)"); a1.set_ylabel("passes as human"); a1.set_ylim(-0.03, 1.05)
a1.set_title("Autonomous fleet faking a human", fontsize=9, color=TXT, loc="left")
x = [r["leak_q"] * 100 for r in e["hide"]]; y = [r["still_called_human"] for r in e["hide"]]
a2.plot(x, y, color=O, lw=2, marker="o", ms=4)
for r in [r for r in e["hide"] if r["leak_q"] in (0.3, 0.5, 0.7, 0.95)]:
    a2.annotate(f'{r["throughput_vs_autonomous"]:.2f}', (r["leak_q"] * 100, r["still_called_human"]), xytext=(16, -13) if r["still_called_human"] > 0.5 else (12, 9),
                textcoords="offset points", fontsize=6.5, color=O, ha="center")
a2.text(0.98, 0.45, "labels: fleet throughput\nrelative to autonomous", transform=a2.transAxes, ha="right", fontsize=6.5, color=TXT2)
a2.set_xlabel("inputs typed ahead (%)"); a2.set_ylabel("still called human"); a2.set_ylim(-0.03, 1.05)
a2.set_title("One human hiding", fontsize=9, color=TXT, loc="left", pad=12)
fig.tight_layout(); fig.savefig("figures/fig2_evasion_cost.png"); plt.close(fig)

# 3. synthetic at matched lengths vs real (fair test), k = 2 like most real fleets
x3 = R("extra"); rv = R("real_v2"); r6 = json.load(open(os.path.join("results", "extra", "review6.json")))
ev = R("eval")["auroc_steered_vs_independent"]
labels = ["synthetic, 120 waits/agent", "synthetic, 30 waits/agent", "synthetic, 20 waits/agent", "synthetic, 10 waits/agent",
          "real, all 180 fleets", "real, 100 overlapping fleets"]
vals = [(ev["2"]["load_only"][0], ev["2"]["load_only"][1]),
        (x3["eval30_load_auroc"]["2"][0], x3["eval30_load_auroc"]["2"][1]),
        tuple(r6["synthetic_short"]["n20_k2"]), tuple(r6["synthetic_short"]["n10_k2"]),
        (rv["auroc_load"], rv["ci_user_cluster"]),
        (rv["overlapping_subset"]["auroc_load"], rv["overlapping_subset"]["ci_user_cluster"])]
fig, ax = plt.subplots(figsize=(5.6, 3.0))
for i, (v, ci) in enumerate(vals):
    col = B if i < 4 else O
    ax.barh(i, v - 0.5, left=0.5, color=col, height=0.55)
    ax.plot(ci, [i, i], color=TXT, lw=1)
    ax.text(max(v, ci[1]) + 0.01, i, f"{v:.2f}", va="center", fontsize=8, color=TXT)
ax.axvline(0.5, color=GREY, lw=1, ls="--")
ax.set_yticks(range(len(labels))); ax.set_yticklabels(labels, fontsize=8); ax.invert_yaxis()
ax.set_xlim(0.45, 1.08); ax.set_xlabel("AUROC of the load score (0.5 = chance; bars start at 0.5)", fontsize=8)
ax.grid(axis="y", visible=False)
fig.tight_layout(); fig.savefig("figures/fig3_synthetic_vs_real.png"); plt.close(fig)
print("ok")
