#!/usr/bin/env python3
"""Batch runner: run every Tecumseh strategy for many seeded games and aggregate.

Usage:
  python3 run_all.py --games-per-strategy 70000 --out /tmp/run_all.json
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
    os.path.join(SIM_DIR, "strategies"),
]


def _pick_want(state, category, want):
    """Pick `want` if legal, else the first legal action (fallback included)."""
    opts = state["actions"][category]
    legal = [a for a in opts if not a["blocked"] or a["fallback"]]
    entry = next((a for a in opts if a["id"] == want), None)
    if entry is not None and (not entry["blocked"] or entry["fallback"]):
        return want
    return legal[0]["id"] if legal else opts[0]["id"]


def _load_beam_route():
    """The beam-optimal route (beam_w10k.json, falling back to w5k)."""
    for name in ("beam_w10k.json", "beam_w5k.json"):
        path = os.path.join(SIM_DIR, name)
        if os.path.isfile(path):
            with open(path, encoding="utf-8") as handle:
                return json.load(handle)["route"]
    return None


def make_beam_reference():
    route = _load_beam_route()

    def choose(state):
        turn = state["turn"]
        out = {}
        if route is not None and turn <= len(route):
            entry = route[turn - 1]
            out["internal"] = _pick_want(state, "internal", entry["internal"])
            out["military"] = _pick_want(state, "military", entry["military"])
            out["diplo"] = _pick_want(state, "diplo", entry["diplo"])
            if entry.get("choice_alliance"):
                out["alliance"] = True
            if entry.get("choice_muskets"):
                out["muskets"] = True
            if entry.get("choice_prohibition"):
                out["prohibition"] = True
            if turn == sim.BRIBE_TURN and entry.get("bribe"):
                out["bribe"] = entry["bribe"]
        else:
            out["internal"] = _pick_want(state, "internal", "fur")
            out["military"] = _pick_want(state, "military", "raid")
            out["diplo"] = _pick_want(state, "diplo", "probe")
        return out
    return choose


def make_card_reference():
    """The steady rotation: takes every card as soon as it is eligible
    with a small money buffer; refuses the T12 bribe."""
    path = os.path.join(SIM_DIR, "strategies", "steady_rotation.py")
    return sim.load_strategy(path)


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
        "probe_collapse_games": 0, "errors": 0,
        "rescued": 0, "rescued_survived": 0, "rescued_ratings": {},
        "rescued_surv_max_total": -1,
        # level 2: cards, Tippecanoe, bribe, Thames, epilogue, reach.
        "alliance_games": 0, "muskets_games": 0, "prohibition_games": 0,
        "alliance_lost_games": 0,
        "tippecanoe_held": 0, "tippecanoe_burned": 0,
        "bribe_refused": 0, "bribe_accepted": 0,
        "thames_survived": 0,
        "reached_t4": 0, "reached_t12": 0, "reached_t32": 0,
        "reached_t58": 0, "reached_t73": 0,
        "epilogue_batches_kept": {}, "epilogue_bonus_sum": 0,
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
        if len(hist) >= 4:
            agg["reached_t4"] += 1
            if hist[3].get("tippecanoe") == "held":
                agg["tippecanoe_held"] += 1
            elif hist[3].get("tippecanoe") == "burned":
                agg["tippecanoe_burned"] += 1
        if len(hist) >= 12:
            agg["reached_t12"] += 1
            if hist[11].get("bribe") == "refuse":
                agg["bribe_refused"] += 1
            elif hist[11].get("bribe") == "accept":
                agg["bribe_accepted"] += 1
        if len(hist) >= 32:
            agg["reached_t32"] += 1
        if len(hist) >= 58:
            agg["reached_t58"] += 1
        if len(hist) >= 73:
            agg["reached_t73"] += 1
        cards = res.get("cards", {})
        if cards.get("alliance_taken"):
            agg["alliance_games"] += 1
        if cards.get("muskets_taken"):
            agg["muskets_games"] += 1
        if cards.get("prohibition_taken"):
            agg["prohibition_games"] += 1
        if cards.get("alliance_lost"):
            agg["alliance_lost_games"] += 1
        if cards.get("thames_outcome") == "survived":
            agg["thames_survived"] += 1
        epi = res.get("epilogue")
        if epi is not None:
            kept = epi["batches_kept"]
            agg["epilogue_batches_kept"][kept] = \
                agg["epilogue_batches_kept"].get(kept, 0) + 1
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
            if agg["best"] is None or t > agg["best"]["total"]:
                agg["best"] = {
                    "total": t, "rating": res["rating"],
                    "base_rating": res["base_rating"],
                    "final": {k: fin[k] for k in
                              ("money", "people", "army", "diplo", "defense", "tribes")},
                    "seed": seed,
                    "cards": {k: cards[k] for k in
                              ("alliance_taken", "muskets_taken",
                               "prohibition_taken", "tippecanoe_outcome",
                               "thames_outcome")},
                }
        else:
            agg["fail_reasons"][res["fail_reason"]] = agg["fail_reasons"].get(res["fail_reason"], 0) + 1
            agg["fail_turns"][res["fail_turn"]] = agg["fail_turns"].get(res["fail_turn"], 0) + 1
            agg["fail_turn_list"].append(res["fail_turn"])
    fail_turns = sorted(agg["fail_turn_list"])
    agg["fail_turn_median"] = (fail_turns[len(fail_turns) // 2]
                               if fail_turns else None)
    agg["fail_turn_max"] = max(fail_turns) if fail_turns else None
    del agg["fail_turn_list"]
    return agg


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
