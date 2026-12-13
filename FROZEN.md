**GENERATOR FREEZE**

1. frozen at 2026-12-12T10:58:27Z (before any detector code exists)
2. calibration uses TraceLab calibration users only (22 of 52, data/user_split.json); the 30 test users have not been used for any cross-session statistic
3. leak_q fitted on calibration users: {"leak_q":0.3,"fit_target_ratio":0.7151,"fit_sim_ratio":0.7414}
4. dev set seed 1001 for building the detector, eval set seed 2002 for reported numbers

**SHA256**

```
29aa6f4a8740d408a6de5970ff86790189ce3b40e084a3836c7dd02d77fdc9c4  gen/generator.py
5c7b359cc0e383ba7c4af34860e011bd2017147d0221325e1b2f3b7ceeda6d48  gen/calibrate.py
e8ca35a63065c780ac5647c497e260a3d59feb5219500ba58dfcffb76549d697  gen/tracelab.py
5c8e42259c023bc77407a87d77ed029423ebee00ca14f9d7bf0b98fecdd6643f  gen/fit_leak.py
c6eb36351514cf460ed8aea154d1d3817b0a4ab73ccb8d819dd943da9566c5f9  gen/extract_tracelab.py
232644011913164ebc471177c0b93a9f040f9797abec3f812a540951814f743b  data/calib.json
e9f8e2f6ce5d482e0f337b2e7d9229e0f1b175783d35101078e9d4796b8d0307  data/gen_params.json
4fd2e6d995c36f77be1be7732e5ba1c2cca0baea0ea3eb7868697141423b4423  data/user_split.json
af2b708b176b70f972b4bb46dbae9c23c5c78668159b7766bdaf7b6045e929af  data/synth_dev.csv.gz
ab81a7f23b99a0a636aa184b3438bd6555ab8230cfc911f8a1ebaf77f24d4d73  data/synth_eval.csv.gz
```

**ADDED AFTER THE FREEZE (declared)**

1. 13 Dec 2026 ~17:03 IST: long sets (120 waits per agent, k = 2, 4, 8), same frozen code and parameters. Generated after a first dev-only sweep of the detector, before any eval set was scored.
2. 13 Dec 2026 ~17:07 IST: primary score changed from the mean of load and overlap to load alone, after the first eval run (see report).
3. 13 Dec 2026 ~18:10 IST: gen/extra_conditions.py (separate humans, handover, approval-only, hijack), a subclass of the frozen generator, added after review.

4. 13 Dec 2026 ~21:40 IST: detect/real_shift_avg.py, the real-data test averaged over 20 time-shift draws per fleet (results/real_v2/shift_avg.json), added after review. Generator unchanged.

```
d788739ac41af07dafc55e6439a35006c42eac323ab2a86946c24d1d2b791b36  data/synth_long_dev.csv.gz
a42ca981d3c043c50ef7cac5649cd9ec62eabe3cf4f11674cf28452df715cd92  data/synth_long_eval.csv.gz
091306f34896dbccd63b2918be872bb42cbee4635bb6e8f50c8cc7e21694fbc5  gen/extra_conditions.py
29aa6f4a8740d408a6de5970ff86790189ce3b40e084a3836c7dd02d77fdc9c4  gen/generator.py
```
