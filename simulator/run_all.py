#!/usr/bin/env python3
"""Batch runner: run every Tripoli strategy for many seeded games and aggregate.

Usage:
  python3 run_all.py --games-per-strategy 14000 --out /tmp/run_all.json
  python3 run_all.py --quick   # 3 strategies x 200 games, smoke test

Each strategy gets games with deterministic seeds (common random numbers:
game i of every strategy uses the same probe-draw seed base), so strategies
are comparable. Strategy-internal `random` use is re-seeded per game.
No histories are kept; only aggregates + the single best game per strategy.
"""
import argparse
import importlib.util
import json
import os
import random
import sys
import time
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim  # noqa: E402

SIM_DIR = os.path.dirname(os.path.abspath(__file__))
STRATEGY_DIRS = [
    os.path.join(SIM_DIR, "strategies_xing"),
    os.path.join(SIM_DIR, "strategies_dots"),
    os.path.join(SIM_DIR, "strategies_reference"),
]

# Beam-optimal scripted route (beam.py, 0-collapse mode): final 1/22/70/100,
# total 193, rating 根基已固. T1 stock (not drill) -- the doc's drill route
# ends 0/20/73/100 and is downgraded by the money shortfall.
# v2.4: the T1-20 route is unchanged; the T21+ tail is no longer a fixed
# line -- make_beam_reference() below plays an earn/relief rotation on
# the new economy (privateer from T21, levy while diplo has room, relief
# when people run low). The old fixed tail (levy/stock/neighbors, money
# -1/turn before the blockade) died at the diplo ratchet by ~T26.
BEAM_ROUTE = [
    ("tax", "stock", "neighbors"),   # T1
    ("tax", "stock", "neighbors"),   # T2
    ("tax", "stock", "neighbors"),   # T3
    ("tax", "stock", "neighbors"),   # T4
    ("tax", "stock", "neighbors"),   # T5
    ("tax", "stock", "neighbors"),   # T6
    ("tax", "stock", "neighbors"),   # T7
    ("tax", "stock", "neighbors"),   # T8
    ("tax", "stock", "neighbors"),   # T9
    ("tax", "stock", "neighbors"),   # T10
    ("tax", "stock", "neighbors"),   # T11
    ("tax", "stock", "neighbors"),   # T12
    ("levy", "stock", "neighbors"),  # T13
    ("levy", "stock", "neighbors"),  # T14
    ("levy", "stock", "neighbors"),  # T15
    ("levy", "stock", "probe"),      # T16
    ("levy", "stock", "probe"),      # T17
    ("levy", "stock", "probe"),      # T18
    ("levy", "stock", "probe"),      # T19
    ("levy", "stock", "neighbors"),  # T20
]


def _pick_want(state, category, want):
    """Pick `want` if legal, else the first legal action (fallback included)."""
    opts = state["actions"][category]
    legal = [a for a in opts if not a["blocked"] or a["fallback"]]
    entry = next((a for a in opts if a["id"] == want), None)
    if entry is not None and (not entry["blocked"] or entry["fallback"]):
        return want
    return legal[0]["id"] if legal else opts[0]["id"]


def make_beam_reference():
    def choose(state):
        turn = state["turn"]
        if turn <= 20:
            internal, military, diplo = BEAM_ROUTE[turn - 1]
            out = {
                "internal": _pick_want(state, "internal", internal),
                "military": _pick_want(state, "military", military),
                "diplo": _pick_want(state, "diplo", diplo),
            }
        else:
            # v2.4 T21+: earn/relief rotation on the new economy. Earn
            # with levy while diplo has room (levy is diplo-blocked at
            # 100, so tax takes over there), privateer from T21 (stock
            # before that), probe while diplo has room (the arms fallback
            # takes over at 100); relief when people run low. This is the
            # reference baseline, not the optimum -- the beam settles that.
            if state["people"] <= 32:
                internal = "relief"
            elif state["diplo"] < 100:
                internal = "levy"
            else:
                internal = "tax"
            military = "privateer" if turn >= sim.PRIVATEER_UNLOCK_TURN else "stock"
            diplo = "probe" if state["diplo"] < 100 else "arms"
            out = {
                "internal": _pick_want(state, "internal", internal),
                "military": _pick_want(state, "military", military),
                "diplo": _pick_want(state, "diplo", diplo),
            }
        out["chart"] = bool(
            state["coast"] >= 3 and state["clues"] >= 2
            and not state["chart_used"] and state["army"] < 100
        )
        return out
    return choose


def make_card_reference():
    """v2.3-149 card-aware baseline: the beam route, plus it takes every
    card it can reach -- prisoner at T91 (coast >= 3), refuses the first
    ransom, takes Ottoman aid when eligible, arms the desert lure, and
    reinforces Derna whenever it has money >= 20 to spare. v2.4: the
    underlying route is now the privateer rotation (see
    make_beam_reference), so whether it reaches T91 is what the run
    measures -- it is no longer pre-doomed to die before the cards."""
    base = make_beam_reference()

    def choose(state):
        out = base(state)
        turn = state["turn"]
        if turn == sim.PHILADELPHIA_TURN:
            if state["coast"] + (1 if out["military"] == "fort" else 0) >= 3:
                out["prisoner"] = True
        if turn == sim.RANSOM_TURN and state["prisoners_held"]:
            out["ransom"] = "refuse"
        if (sim.OTTOMAN_WINDOW[0] <= turn <= sim.OTTOMAN_WINDOW[1]
                and state["prisoners_held"] and not state["ottoman_taken"]
                and state["money"] >= sim.OTTOMAN_TRIBUTE
                and state["people"] >= sim.OTTOMAN_SUPPORT_MIN):
            out["ottoman"] = True
        if (sim.LURE_ARM_TURNS[0] <= turn <= sim.LURE_ARM_TURNS[1]
                and state["prisoners_held"] and not state["lure_armed"]):
            out["lure_arm"] = True
        if (sim.DERNA_REINFORCE_TURNS[0] <= turn
                <= sim.DERNA_REINFORCE_TURNS[1]
                and state["derna"] < 5 and state["money"] >= 20):
            out["derna_reinforce"] = True
        return out
    return choose


def list_strategies():
    found = []
    for d in STRATEGY_DIRS:
        if not os.path.isdir(d):
            continue
        for name in sorted(os.listdir(d)):
            if name.endswith(".py") and not name.startswith("_"):
                found.append(os.path.join(d, name))
    return found


def run_one(args):
    """Run one strategy for N games. Returns aggregate dict (picklable)."""
    path, games, seed_base = args
    if path == "random":
        choose = sim._builtin_random_strategy
        label = "random"
    elif path == "reference_beam":
        choose = make_beam_reference()
        label = "reference_beam"
    elif path == "reference_cards":
        choose = make_card_reference()
        label = "reference_cards"
    else:
        label = os.path.relpath(path, SIM_DIR)
        choose = sim.load_strategy(path)
    agg = {
        "strategy": label, "games": games, "survived": 0,
        "fail_reasons": {}, "fail_turns": {},
        "ratings": {}, "total_hist": {}, "total_sum": 0, "total_max": -1,
        "total_min": 10 ** 9, "best": None,
        "surv_final_sum": {"money": 0, "people": 0, "army": 0, "diplo": 0},
        "surv_money_max": -1, "surv_money_hist": {},
        "action_counts": {}, "action_counts_surv": {},
        "chart_games": 0, "chart_surv": 0,
        "chart_total_sum": 0, "nochart_total_sum": 0,
        "chart_surv_n": 0, "nochart_surv_n": 0,
        "reached_t17": 0, "cannon_good": 0, "cannon_bad": 0,
        "probe_collapse_games": 0, "errors": 0,
        # v2.1 rescue (绝境求生): games where the rescue fired, and what
        # became of them (a rescued game continues from the worst
        # survivable state, so its rating should top out at 勉强稳住).
        "rescued": 0, "rescued_survived": 0, "rescued_ratings": {},
        "rescued_surv_max_total": -1,
        # v2.3-149: cards, Derna, epilogue, and how far games get.
        "prisoner_games": 0, "ottoman_games": 0, "lure_games": 0,
        "trap_games": 0, "ransom_accepted": 0,
        "derna_held": 0, "derna_lost": 0, "derna_fell_survived": 0,
        "reached_t91": 0, "reached_t145": 0, "reached_t149": 0,
        "epilogue_ships_kept": {}, "epilogue_bonus_sum": 0,
        "fail_turn_list": [],
    }
    for i in range(games):
        seed = seed_base + i
        random.seed(seed)  # strategy-internal randomness, reproducible
        try:
            res = sim.run_game(choose, seed=seed)
        except Exception:
            agg["errors"] += 1
            continue
        hist = res["history"]
        for aid, n in res["action_counts"].items():
            agg["action_counts"][aid] = agg["action_counts"].get(aid, 0) + n
        if any(h.get("probe_collapsed") for h in hist):
            agg["probe_collapse_games"] += 1
        if len(hist) >= 17:
            agg["reached_t17"] += 1
            coast16 = hist[15]["end_coast"]  # coast entering T17
            if coast16 >= 3:
                agg["cannon_good"] += 1
            else:
                agg["cannon_bad"] += 1
        if len(hist) >= 91:
            agg["reached_t91"] += 1
        if len(hist) >= 145:
            agg["reached_t145"] += 1
        if len(hist) >= 149:
            agg["reached_t149"] += 1
        cards = res.get("cards", {})
        if cards.get("prisoner_taken"):
            agg["prisoner_games"] += 1
        if cards.get("ottoman_taken"):
            agg["ottoman_games"] += 1
        if cards.get("lure_armed"):
            agg["lure_games"] += 1
        if cards.get("trap_triggered"):
            agg["trap_games"] += 1
        if cards.get("ransom_choice") == "accept":
            agg["ransom_accepted"] += 1
        if cards.get("derna_outcome") == "held":
            agg["derna_held"] += 1
        if cards.get("derna_lost"):
            agg["derna_lost"] += 1
        if cards.get("derna_outcome") == "fell_survived":
            agg["derna_fell_survived"] += 1
        epi = res.get("epilogue")
        if epi is not None:
            kept = epi["ships_kept"]
            agg["epilogue_ships_kept"][kept] = \
                agg["epilogue_ships_kept"].get(kept, 0) + 1
            agg["epilogue_bonus_sum"] += epi["bonus"]
        if res.get("rescue_used"):
            agg["rescued"] += 1
        if res["survived"]:
            agg["survived"] += 1
            agg["ratings"][res["rating"]] = agg["ratings"].get(res["rating"], 0) + 1
            t = res["total"]
            if res.get("rescue_used"):
                agg["rescued_survived"] += 1
                agg["rescued_ratings"][res["rating"]] = \
                    agg["rescued_ratings"].get(res["rating"], 0) + 1
                agg["rescued_surv_max_total"] = max(
                    agg["rescued_surv_max_total"], t)
            agg["total_sum"] += t
            agg["total_max"] = max(agg["total_max"], t)
            agg["total_min"] = min(agg["total_min"], t)
            agg["total_hist"][(t // 10) * 10] = agg["total_hist"].get((t // 10) * 10, 0) + 1
            fin = res["final"]
            for k in ("money", "people", "army", "diplo"):
                agg["surv_final_sum"][k] += fin[k]
            agg["surv_money_max"] = max(agg["surv_money_max"], fin["money"])
            agg["surv_money_hist"][fin["money"]] = agg["surv_money_hist"].get(fin["money"], 0) + 1
            for aid, n in res["action_counts"].items():
                agg["action_counts_surv"][aid] = agg["action_counts_surv"].get(aid, 0) + n
            if fin["chart_used"]:
                agg["chart_surv"] += 1
                agg["chart_total_sum"] += t
                agg["chart_surv_n"] += 1
            else:
                agg["nochart_total_sum"] += t
                agg["nochart_surv_n"] += 1
            if agg["best"] is None or t > agg["best"]["total"]:
                agg["best"] = {
                    "total": t, "rating": res["rating"],
                    "base_rating": res["base_rating"],
                    "final": {k: fin[k] for k in
                              ("money", "people", "army", "diplo", "coast", "clues")},
                    "seed": seed, "chart_used": fin["chart_used"],
                }
        else:
            agg["fail_reasons"][res["fail_reason"]] = agg["fail_reasons"].get(res["fail_reason"], 0) + 1
            agg["fail_turns"][res["fail_turn"]] = agg["fail_turns"].get(res["fail_turn"], 0) + 1
            agg["fail_turn_list"].append(res["fail_turn"])
        if fin_chart(res):
            agg["chart_games"] += 1
    fail_turns = sorted(agg["fail_turn_list"])
    agg["fail_turn_median"] = (fail_turns[len(fail_turns) // 2]
                               if fail_turns else None)
    agg["fail_turn_max"] = max(fail_turns) if fail_turns else None
    del agg["fail_turn_list"]
    return agg


def fin_chart(res):
    return bool(res["final"]["chart_used"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--games-per-strategy", type=int, default=14000)
    ap.add_argument("--out", default=None)
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--workers", type=int, default=2)
    args = ap.parse_args()

    paths = list_strategies()
    if args.quick:
        paths = paths[:3]
        gps = 200
    else:
        gps = args.games_per_strategy
    jobs = [(p, gps, 100000) for p in paths]
    jobs.append(("random", gps, 100000))
    jobs.append(("reference_beam", gps, 100000))
    jobs.append(("reference_cards", gps, 100000))
    total_games = sum(g for _, g, _ in jobs)
    print("strategies=%d games_per_strategy=%d total_games=%d workers=%d"
          % (len(jobs), gps, total_games, args.workers), flush=True)

    t0 = time.time()
    results = []
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        for k, agg in enumerate(ex.map(run_one, jobs)):
            results.append(agg)
            print("[%d/%d] %s survived=%d/%d elapsed=%.1fs" % (
                k + 1, len(jobs), agg["strategy"], agg["survived"],
                agg["games"], time.time() - t0), flush=True)

    out = {
        "games_per_strategy": gps,
        "total_games": total_games,
        "elapsed_s": round(time.time() - t0, 1),
        "strategies": results,
    }
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False)
        print("wrote %s" % args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
