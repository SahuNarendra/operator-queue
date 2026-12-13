"""Score the pilot operator sessions with the dev thresholds.

  python -m detect.pilot_score runs/pilot1 runs/pilot2
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from sandbox.export import waits  # noqa: E402

from .verdict import decide, features  # noqa: E402

cfg = json.load(open(os.path.join("results", "dev", "cfg.json")))
out = {}
for run in sys.argv[1:]:
    rows = waits(run)
    truth = [json.loads(l) for l in open(os.path.join(run, "truth.jsonl")) if "kind" in l]
    meta = next(t for t in truth if t["kind"] == "run")
    bcast = sum(1 for t in truth if t.get("kind") == "gate" and t.get("broadcast"))
    ag = {}
    for r in rows:
        ag.setdefault(r["agent"], ([], []))
        ag[r["agent"]][0].append(r["open_ms"]); ag[r["agent"]][1].append(r["close_ms"])
    ag = {a: (np.array(o), np.array(c)) for a, (o, c) in ag.items()}
    f = features(ag, cfg)
    w = np.concatenate([(c - o) / 1000 for o, c in ag.values()])
    out[os.path.basename(run)] = {
        "console": meta["condition"], "k": meta["k"], "gates": len(rows), "broadcast_answers": bcast,
        "median_wait_s": round(float(np.median(w)), 1), "max_wait_s": round(float(w.max()), 1),
        "load_z": round(f["zl"], 2), "overlap_z": round(f["zq"], 2), "overlap_O": f["O"], "overlap_E": round(f["E"], 2),
        "verdict": decide(f, cfg)}
json.dump(out, open(os.path.join("results", "pilot_summary.json"), "w"), indent=1)
print(json.dumps(out, indent=1))
