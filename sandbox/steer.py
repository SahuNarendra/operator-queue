"""Human console for steering the fleet. One console per operator.

  python -m sandbox.steer --run runs/pilot1 --operator op1

Commands:
  <Enter>        refresh the list of waiting agents
  <n>            open gate n, read it, type your answer
  b <answer>     broadcast one answer to every waiting agent
  q              quit
"""
import argparse
import os
import time

from . import gate


def show(db, op):
    rows = gate.pending(db, op)
    now = gate.now_ms()
    if not rows:
        print("  (no agent is waiting)")
    for gid, agent, q, opened, claimed in rows:
        age = (now - opened) / 1000
        print(f"  [{gid}] {agent}  waiting {age:5.1f}s  {q[:70]}")
    return {r[0]: r for r in rows}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--run", required=True)
    p.add_argument("--operator", default="op1")
    a = p.parse_args()
    db = gate.connect(os.path.join(a.run, "gates.db"))
    print(f"steering as {a.operator}. Enter = refresh, n = answer gate n, "
          "b <text> = broadcast, q = quit")
    while True:
        rows = show(db, a.operator)
        try:
            cmd = input(f"{a.operator}> ").strip()
        except EOFError:
            break
        if cmd == "q":
            break
        if cmd.startswith("b "):
            text = cmd[2:].strip() or "y"
            for gid in rows:
                gate.claim(db, gid, a.operator)
                gate.answer(db, gid, text, a.operator, broadcast=True)
            print(f"  broadcast to {len(rows)} agents")
            continue
        if cmd.isdigit() and int(cmd) in rows:
            gid = int(cmd)
            gate.claim(db, gid, a.operator)
            print(f"  {rows[gid][1]} asks: {rows[gid][2]}")
            ans = input("  answer> ").strip() or "y"
            gate.answer(db, gid, ans, a.operator)
        time.sleep(0.05)


if __name__ == "__main__":
    main()
