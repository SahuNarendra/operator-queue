"""Checks asked for in review round 6 (all on existing data; writes results/extra/review6.json).
1. synthetic AUROC at 10 and 20 waits for k = 2 and 4, with bootstrap CIs
2. precision of human calls at 120 waits including the mimic attacker
3. planner fleets found as a shared controller (human or machine call)
4. hijack rule false alarms on handover, separate and autonomous fleets
   (rule written after the pairwise analysis, before this test)
5. exploratory, post hoc: coefficient of variation of waits, human vs mimic
6. calibration numbers saved for traceability
"""
import json, os, sys
import numpy as np, pandas as pd
from sklearn.metrics import roc_auc_score
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(ROOT, "gen"))
import generator as g, extra_conditions as xc
from .evaluate import boot_ci
from .hijack_fa import flagged, cal, p

out = {}
sc = pd.read_csv(os.path.join(ROOT, "results", "eval", "scores.csv.gz"))
pos, neg = {"human", "broadcast"}, {"autonomous", "jitter", "prescript"}
out["synthetic_short"] = {}
for n in (10, 20):
    for k in (2, 4):
        m = sc[(sc.n == n) & (sc.k == k) & sc.cond.isin(pos | neg)]
        y = m.cond.isin(pos).values
        out["synthetic_short"][f"n{n}_k{k}"] = [round(roc_auc_score(y, m.z), 3), [round(v, 3) for v in boot_ci(y, m.z.values)]]
v = json.load(open(os.path.join(ROOT, "results", "eval", "summary.json")))["verdicts_full"]
hc = lambda c: v[c].get("human_shared", 0) + v[c].get("human_broadcast", 0)
tp = hc("human") + hc("broadcast"); fp_honest = hc("autonomous") + hc("jitter") + hc("prescript"); fp_mimic = hc("mimic")
out["precision_120"] = {"true_human_calls": tp, "false_honest": fp_honest, "false_mimic": fp_mimic,
                        "precision_honest_only": round(tp / (tp + fp_honest), 3),
                        "precision_with_mimic": round(tp / (tp + fp_honest + fp_mimic), 3)}
pl = v["planner"]; out["planner_shared_controller_rate"] = round((pl.get("machine_shared", 0) + hc("planner")) / sum(pl.values()), 3)
fa = {}
for cond in ("handover", "separate"):
    for k in (2, 4, 8):
        r = [any(flagged(xc.run(cond, k, [9191, k, e], cal, p, 120)[0], k)) for e in range(100)]
        fa[f"{cond}_k{k}"] = round(float(np.mean(r)), 2)
for k in (2, 4, 8):
    r = [any(flagged(g.Episode("autonomous", k, np.random.default_rng([9292, k, e]), cal, p, 120).run(), k)) for e in range(100)]
    fa[f"autonomous_k{k}"] = round(float(np.mean(r)), 2)
out["hijack_rule_false_alarms_other_fleets"] = fa
cv = {}
for n in (5, 20, 120):
    m = sc[(sc.n == n) & sc.cond.isin({"human", "mimic"})]
    cv[f"n{n}"] = round(roc_auc_score((m.cond == "human").values, m["cov"]), 3)
out["exploratory_cov_human_vs_mimic"] = cv
pilot = json.load(open(os.path.join(ROOT, "results", "pilot_summary.json"))) if os.path.exists(os.path.join(ROOT, "results", "pilot_summary.json")) else {}
c = json.load(open(os.path.join(ROOT, "data", "calib.json")))
gp = json.load(open(os.path.join(ROOT, "data", "gen_params.json")))
out["calibration"] = {"share_turns_with_other_live_session": round(c["share_turns_with_other_live_session"], 3),
                      "collision_ratio_1s": gp["fit_target_ratio"], "observed": 92, "null_mean_approx": round(92 / gp["fit_target_ratio"], 1),
                      "note": "observed and ratio from gen/fit_leak.py output (12 Dec); null mean = observed / ratio"}
json.dump(out, open(os.path.join(ROOT, "results", "extra", "review6.json"), "w"), indent=1)
print(json.dumps(out, indent=1))
