"""Post-freeze conditions, added 13 Dec 2026 after the first review round.
Declared as such in the report. Uses the frozen generator unchanged
(subclass only); calibration and parameters are the frozen ones.

  separate     one human per agent, each with own breaks (fair negative)
  handover     human h1 serves all agents for the first half of each
               agent's waits, then h2 takes over (shift change)
  approval     one human signs off only risky stages: each wait goes to the
               human with probability 0.25, otherwise machine-fed
  hijack       one human steers all agents; agent a1 is taken over half way
               and from then on gets machine-fed input (no longer queues)
"""
import numpy as np

import generator as g

EXTRA = ["separate", "handover", "approval", "hijack"]
ACTOR = {"separate": 5, "handover": 5, "approval": 4, "hijack": 5}


class ExtraEpisode(g.Episode):
    def __init__(self, cond, k, rng, cal, p, n_waits):
        super().__init__("human", k, rng, cal, p, n_waits)
        self.cond = cond
        if cond == "separate":
            self.owner = {a: f"h{a + 1}" for a in range(k)}

    def open_wait(self, t, a):
        half = self.done[a] >= self.n_waits // 2
        if self.cond == "handover":
            self.owner[a] = "h2" if half else "h1"
        elif self.cond == "approval":
            self.owner[a] = "h1" if self.rng.random() < 0.25 else None
        elif self.cond == "hijack" and a == 0 and half:
            self.owner[a] = None
        elif self.cond == "hijack":
            self.owner[a] = "h1"
        super().open_wait(t, a)


def run(cond, k, seed, cal, p, n_waits):
    ep = ExtraEpisode(cond, k, np.random.default_rng(seed), cal, p, n_waits)
    rows = ep.run()
    return rows, ep
