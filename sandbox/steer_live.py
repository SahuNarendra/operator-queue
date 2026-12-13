"""Live console: new questions print (with a beep) as soon as an agent asks.
No refresh needed.

  python -m sandbox.steer_live --run runs/pilot2 --operator op1

Commands:
  <n>            answer gate n
  b <answer>     broadcast one answer to every waiting agent
  l              list who is waiting now
  q              quit
"""
import argparse
import os
import threading
import time

from . import gate


def watcher(db_path, op, seen, stop, lock):
    db = gate.connect(db_path)
    while not stop.is_set():
        for gid, agent, q, opened, claimed in gate.pending(db, op):
            if gid not in seen:
                seen.add(gid)
                with lock:
                    print(f"\a\n  NEW [{gid}] {agent}: {q}\n{op}> ", end="", flush=True)
        time.sleep(0.2)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--run", required=True)
    p.add_argument("--operator", default="op1")
    a = p.parse_args()
    db_path = os.path.join(a.run, "gates.db")
    db = gate.connect(db_path)
    seen, stop, lock = set(), threading.Event(), threading.Lock()
    threading.Thread(target=watcher, args=(db_path, a.operator, seen, stop, lock),
                     daemon=True).start()
    print(f"live console as {a.operator}. Questions appear by themselves. "
          "n = answer gate n, b <text> = broadcast, l = list, q = quit")
    try:
        while True:
            cmd = input(f"{a.operator}> ").strip()
            rows = {r[0]: r for r in gate.pending(db, a.operator)}
            if cmd == "q":
                break
            if cmd == "l":
                for gid, agent, q, opened, _ in rows.values():
                    print(f"  [{gid}] {agent}  waiting {(gate.now_ms() - opened) / 1000:5.1f}s  {q[:60]}")
                continue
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
            elif cmd:
                print("  not waiting or unknown command; l lists who is waiting")
    except (EOFError, KeyboardInterrupt):
        pass
    stop.set()


if __name__ == "__main__":
    main()
