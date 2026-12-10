#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Batch runner: run every Canada strategy for many seeded games and aggregate.

Usage:
  python3 run_all.py --games-per-strategy 9375 --out run_all_5k.json
  python3 run_all.py --quick   # 8 strategies x 200 games, smoke test

Each strategy gets games with deterministic seeds (game i of every
strategy uses seed_base + i), so strategies are comparable.
No histories are kept; only aggregates + the single best game per strategy.

The 8 strategies are the merged set from sim.py: the 6 reasonable
personas + no_cards + random. Reasonable aggregate = 6 reasonable
strategies only (random / no_cards are controls, not in the denominator).
"""
import argparse
import json
import os
import statistics
import sys
import time
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim  # noqa: E402

STRATEGIES = sim.REASONABLE + ["no_cards", "random"]


def run_one(args):
    """Run one strategy for N games. Returns aggregate dict (picklable)."""
    strategy, games, seed_base = args
    agg = {
        "strategy": strategy, "games": games, "survived": 0,
        "fail_reasons": {}, "fail_turns": {},
        "ratings": {}, "total_hist": {}, "total_sum": 0, "total_max": -1,
        "total_min": 10 ** 9, "best": None,
        "surv_final_sum": {"money": 0, "people": 0, "army": 0, "diplo": 0},
        "action_counts": {}, "action_counts_surv": {},
        "errors": 0, "rescued": 0, "rescued_survived": 0,
        "militia_games": 0, "alliance_games": 0, "bluff_games": 0,
        "york_burned_games": 0, "reached_t32": 0, "reached_t92": 0,
        "epilogue_grades": {}, "epilogue_score_sum": 0,
        "fail_turn_list": [], "death_turns": [],
    }
    for i in range(games):
        seed = seed_base + i
        try:
            res = sim.run_game(strategy, seed=seed)
        except Exception:
            agg["errors"] += 1
            continue
        for aid, n in res["actions"].items():
            agg["action_counts"][aid] = agg["action_counts"].get(aid, 0) + n
        if res["cards"].get("militia"):
            agg["militia_games"] += 1
        if res["cards"].get("alliance"):
            agg["alliance_games"] += 1
        if res["cards"].get("bluff"):
            agg["bluff_games"] += 1
        if res.get("death_cause") == "york_burned":
            agg["york_burned_games"] += 1
        if res.get("rescue_used"):
            agg["rescued"] += 1
        if res["survived"]:
            agg["survived"] += 1
            fin = res["final"]
            rating = sim.grade(res["total"], fin["money"], fin["people"],
                               fin["army"], fin["diplo"])
            agg["ratings"][rating] = agg["ratings"].get(rating, 0) + 1
            t = res["total"]
            if res.get("rescue_used"):
                agg["rescued_survived"] += 1
            agg["total_sum"] += t
            agg["total_max"] = max(agg["total_max"], t)
            agg["total_min"] = min(agg["total_min"], t)
            agg["total_hist"][(t // 10) * 10] = agg["total_hist"].get((t // 10) * 10, 0) + 1
            for k in ("money", "people", "army", "diplo"):
                agg["surv_final_sum"][k] += fin[k]
            for aid, n in res["actions"].items():
                agg["action_counts_surv"][aid] = \
                    agg["action_counts_surv"].get(aid, 0) + n
            epi = res.get("epilogue")
            if epi is not None:
                agg["epilogue_grades"][epi["grade"]] = \
                    agg["epilogue_grades"].get(epi["grade"], 0) + 1
                agg["epilogue_score_sum"] += epi["score"]
            if agg["best"] is None or t > agg["best"]["total"]:
                agg["best"] = {
                    "total": t, "rating": rating, "final": fin,
                    "seed": seed,
                    "cards": dict(res["cards"]),
                }
        else:
            agg["fail_reasons"][res["death_cause"]] = \
                agg["fail_reasons"].get(res["death_cause"], 0) + 1
            agg["fail_turns"][res["death_turn"]] = \
                agg["fail_turns"].get(res["death_turn"], 0) + 1
            agg["fail_turn_list"].append(res["death_turn"])
            agg["death_turns"].append(res["death_turn"])
        # Reached-turn counters are derivable from the death turn.
        if res["survived"] or (res.get("death_turn") or 0) > 32:
            agg["reached_t32"] += 1
        if res["survived"]:
            agg["reached_t92"] += 1
    fail_turns = sorted(agg["fail_turn_list"])
    agg["fail_turn_median"] = (fail_turns[len(fail_turns) // 2]
                               if fail_turns else None)
    agg["fail_turn_max"] = max(fail_turns) if fail_turns else None
    del agg["fail_turn_list"]
    del agg["death_turns"]
    return agg


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--games-per-strategy", type=int, default=9375)
    ap.add_argument("--out", default=None)
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--seed-base", type=int, default=0)
    args = ap.parse_args()

    if args.quick:
        paths = STRATEGIES
        gps = 200
    else:
        paths = STRATEGIES
        gps = args.games_per_strategy
    jobs = [(p, gps, args.seed_base) for p in paths]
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

    reasonable = [a for a in results if a["strategy"] in sim.REASONABLE]
    tot_games = sum(a["games"] for a in reasonable)
    tot_surv = sum(a["survived"] for a in reasonable)
    print("reasonable aggregate: %d/%d = %.4f"
          % (tot_surv, tot_games, tot_surv / tot_games), flush=True)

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
