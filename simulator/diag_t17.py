"""Diagnose where the 243 route's prefix is lost in beam_search(width=50000).

Replays the known 243 route (from beam_v22_w200k.json) through
beam.transition() to get the expected per-turn end states, then runs
beam_search(50000) with _prune / _prune_working monkeypatched to log
whether each expected prefix is present before/after every prune.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import beam
import sim

ROUTE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "beam_v22_w200k.json")

with open(ROUTE_PATH, encoding="utf-8") as fh:
    data = json.load(fh)

# Expected end states per turn, via transition().
state = beam.INITIAL_STATE
end_states = []
for step in data["route"]:
    choice = {"chart": step["chart"], "internal": step["internal"],
              "military": step["military"], "diplo": step["diplo"],
              "t7_event": step["t7_event"] or "A",
              "t8_event": step["t8_event"] or "A"}
    state = beam.transition(state, step["turn"], choice, "zero")
    end_states.append(state)
print("replayed final:", end_states[-1],
      "total:", sum(end_states[-1][:4]))
assert sum(end_states[-1][:4]) == 243

# Expected mid-turn working keys on turn 17.
# T16 end: (29,42,66,88,2,3,False,False,False). T17: levy/fort/neighbors.
t16 = end_states[15]
assert t16 == (29, 42, 66, 88, 2, 3, False, False, False), t16
# stage 0 key (no chart): (m,p,a,d,coast,clues,cu,fa,fd,t7b,ru)
s0 = (29, 42, 66, 88, 2, 3, False, False, False, False, False)
# stage A (internal levy: +6m,-3p,+2d): (35,39,66,90,...)
sA = (35, 39, 66, 90, 2, 3, False, False, False, False, False)
# stage B (military fort: -6m,+5a,+1 coast): (29,39,71,90,3,...)
sB = (29, 39, 71, 90, 3, 3, False, False, False, False, False)
# stage C (diplo neighbors: -3m,+2p,+4d): (26,41,71,94,3,...)
sC = (26, 41, 71, 94, 3, 3, False, False, False, False, False)
t17_mid = {0: s0, 1: sA, 2: sB, 3: sC}

orig_prune = beam._prune
orig_prune_working = beam._prune_working
prune_calls = {"n": 0}
working_calls = {"n": 0}


def traced_prune(b, width, objective):
    prune_calls["n"] += 1
    turn = prune_calls["n"]
    target = end_states[turn - 1]
    before = target in b
    out = orig_prune(b, width, objective)
    after = target in out
    print(f"[end-of-turn prune T{turn}] size in={len(b)} out={len(out)} "
          f"target_present before={before} after={after} "
          f"target_total={sum(target[:4])}")
    return out


def traced_prune_working(working, cap, objective):
    working_calls["n"] += 1
    n = working_calls["n"]
    turn = (n - 1) // 3 + 1
    stage = (n - 1) % 3 + 1  # 1=A, 2=B, 3=C
    out = orig_prune_working(working, cap, objective)
    if turn == 17:
        target = t17_mid[stage]
        before = target in working
        after = target in out
        print(f"[T17 stage {'ABC'[stage-1]}] size in={len(working)} "
              f"out={len(out)} cap={cap} target_present "
              f"before={before} after={after} "
              f"target_total={sum(target[:4])} money={target[0]}")
    return out


beam._prune = traced_prune
beam._prune_working = traced_prune_working

result = beam.beam_search(width=50000, probe_mode="zero", objective="total")
print("width 50k best_total:", result["best_total"],
      "best_state:", result["best_state"])
