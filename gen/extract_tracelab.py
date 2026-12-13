"""Reduce the TraceLab corpus (CC BY 4.0) to a timing table.

One row per timing event: user, session, provider, store, round, event, ts_ms.
No text content exists in the corpus; none is kept here.

  python gen/extract_tracelab.py syfi_coding_trace.jsonl.gz data/tracelab_events.csv.gz
"""
import csv
import gzip
import json
import sys
from datetime import datetime


def ms(s):
    return int(datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp() * 1000)


src, out = sys.argv[1], sys.argv[2]
with gzip.open(src, "rt") as f, gzip.open(out, "wt", newline="") as g:
    w = csv.writer(g)
    w.writerow(["user", "session", "provider", "store", "project", "round", "event", "ts_ms"])
    for line in f:
        r = json.loads(line)
        for e in r["timing_events"]:
            w.writerow([r["user"], r["session_id"], r["provider"], r.get("store"),
                        r.get("project"), r["round_index"], e["event_type"], ms(e["timestamp"])])
