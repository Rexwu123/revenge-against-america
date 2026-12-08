"""Verify the width-50k result independently: replay its route through
sim.Game (never-collapse RNG) and check the final state/total, and run
beam_search at width 200k with the collapse fix.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import beam
import sim


class FixedRng:
    def __init__(self, value):
        self.value = value

    def random(self):
        return self.value


def replay_route(route):
    game = sim.Game(rng=FixedRng(0.99))
    for step in route:
        choice = {"chart": step["chart"], "internal": step["internal"],
                  "military": step["military"], "diplo": step["diplo"],
                  "t7_event": step["t7_event"] or "A",
                  "t8_event": step["t8_event"] or "A"}
        game.play_turn(choice)
        if game.over and step["turn"] < 20:
            return game, False
    return game, True


for width in (50000, 200000):
    result = beam.beam_search(width=width, probe_mode="zero", objective="total")
    print(f"width {width}: best_total={result['best_total']} "
          f"best_state={result['best_state']} grade={result['best_grade']['rating']}")
    game, completed = replay_route(result["route"])
    res = game.result()
    print(f"  sim.Game replay: survived={res['survived']} "
          f"total={res['total']} final={res['final']} "
          f"rescue_used={res['rescue_used']} rescue_turn={res['rescue_turn']} "
          f"fail={res['fail_reason']} completed20={completed}")
    print(f"  route: " + " | ".join(
        f"T{s['turn']}:{'C' if s['chart'] else ''}{s['internal']}/{s['military']}/{s['diplo']}"
        for s in result["route"]))
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       f"beam_v22fix2_w{width // 1000}k.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)
    print(f"  saved {out}")
