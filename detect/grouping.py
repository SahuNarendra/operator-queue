"""Group agents by shared operator: pairwise load score, link pairs above
the dev threshold, connected components. Adjusted Rand index vs truth.

  python -m detect.grouping data/synth_long_eval.csv.gz results/grouping
"""
import json
import os
import sys

import numpy as np
import pandas as pd
from sklearn.metrics import adjusted_rand_score

from .queue_stat import load_z


def groups(agents, z_star):
    names = sorted(agents)
    parent = {a: a for a in names}

    def find(a):
        while parent[a] != a:
            a = parent[a]
        return a
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if load_z({a: agents[a], b: agents[b]}) >= z_star:
                parent[find(a)] = find(b)
    return [find(a) for a in names], names


def main():
    data, outdir = sys.argv[1], sys.argv[2]
    os.makedirs(outdir, exist_ok=True)
    z_star = json.load(open(os.path.join(outdir, "..", "dev", "cfg.json")))["z_star"]
    d = pd.read_csv(data, comment="#")
    d = d[d.condition.isin(["multihuman", "mixed", "human", "autonomous"]) & (d.k >= 4)]
    rows = []
    for (ep, cond, k), g in d.groupby(["episode", "condition", "k"]):
        ag = {a: (x.open_ms.values, x.close_ms.values) for a, x in g.groupby("agent")}
        pred, names = groups(ag, z_star)
        op = g.groupby("agent").operator.first()
        truth = [op[a] if op[a] != "none" else f"solo-{a}" for a in names]
        rows.append(dict(cond=cond, k=k, ari=adjusted_rand_score(truth, pred),
                         exact=float(adjusted_rand_score(truth, pred) == 1.0)))
    r = pd.DataFrame(rows)
    res = r.groupby(["cond", "k"]).agg(ari_mean=("ari", "mean"), exact_share=("exact", "mean"),
                                       n=("ari", "size")).round(3).reset_index().to_dict(orient="records")
    json.dump(res, open(os.path.join(outdir, "summary.json"), "w"), indent=1)
    print(pd.DataFrame(res).to_string())


if __name__ == "__main__":
    main()
