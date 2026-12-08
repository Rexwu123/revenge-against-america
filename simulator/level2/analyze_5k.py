"""Focused balance analysis for level 2 (complements run_all_5k.json):
per-strategy tallies of Tippecanoe, bribe, Thames, epilogue batches,
card trigger rates, rescue use, and distinct actions in surviving games.
Usage: python3 analyze_5k.py [--games N]"""
import argparse
import collections
import importlib.util
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim
from run_all import make_beam_reference, make_card_reference

_BEAM_FN = make_beam_reference()
_CARDS_FN = make_card_reference()


def load_strategy(path):
    if path == "random":
        return sim._builtin_random_strategy
    spec = importlib.util.spec_from_file_location(
        os.path.splitext(os.path.basename(path))[0], path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.choose


def beam_reference(state):
    return _BEAM_FN(state)


def cards_reference(state):
    return _CARDS_FN(state)


STRATEGIES = sorted(
    os.path.join("strategies", f) for f in os.listdir("strategies")
    if f.endswith(".py"))
STRATEGIES += ["random", "reference_beam", "reference_cards"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--games", type=int, default=2000)
    args = ap.parse_args()

    out = {}
    for path in STRATEGIES:
        name = os.path.basename(path) if path != "random" else "random"
        if path == "reference_beam":
            fn, name = beam_reference, "reference_beam"
        elif path == "reference_cards":
            fn, name = cards_reference, "reference_cards"
        else:
            fn = load_strategy(path)
        agg = {
            "games": args.games, "survived": 0,
            "tippecanoe": collections.Counter(),
            "bribe": collections.Counter(),
            "thames": collections.Counter(),
            "epi_batches": collections.Counter(),
            "epi_kept": collections.Counter(),
            "epi_bonus": collections.Counter(),
            "cards": collections.Counter(),
            "rescued": 0,
            "fail_reasons": collections.Counter(),
            "actions_surv": collections.Counter(),
            "ratings": collections.Counter(),
            "total_sum": 0,
        }
        for i in range(args.games):
            res = sim.run_game(fn, seed=200000 + i)
            cards = res["cards"]
            agg["tippecanoe"][cards["tippecanoe_outcome"]] += 1
            agg["bribe"][cards["bribe_choice"]] += 1
            agg["thames"][cards["thames_outcome"]] += 1
            if cards["alliance_taken"]:
                agg["cards"]["alliance"] += 1
            if cards["muskets_taken"]:
                agg["cards"]["muskets"] += 1
            if cards["prohibition_taken"]:
                agg["cards"]["prohibition"] += 1
            if res.get("rescue_used"):
                agg["rescued"] += 1
            if res["survived"]:
                agg["survived"] += 1
                agg["ratings"][res["rating"]] += 1
                agg["total_sum"] += res["total"]
                epi = res["epilogue"]
                agg["epi_batches"][epi["batches_captured"]] += 1
                agg["epi_kept"][epi["batches_kept"]] += 1
                agg["epi_bonus"][epi["bonus"]] += 1
                for aid, n in res["action_counts"].items():
                    agg["actions_surv"][aid] += n
            else:
                agg["fail_reasons"][res["fail_reason"]] += 1
        agg["mean_total"] = (agg["total_sum"] / agg["survived"]
                             if agg["survived"] else 0)
        for k in ("tippecanoe", "bribe", "thames", "epi_batches",
                  "epi_kept", "epi_bonus", "cards", "fail_reasons",
                  "actions_surv", "ratings"):
            agg[k] = dict(agg[k])
        out[name] = agg
        print("%-20s surv %d/%d mean %.1f tip %s bribe %s thames %s epi_batches %s epi_bonus %s cards %s rescued %d" % (
            name, agg["survived"], args.games, agg["mean_total"],
            agg["tippecanoe"], agg["bribe"], agg["thames"],
            agg["epi_batches"], agg["epi_bonus"], agg["cards"], agg["rescued"]),
            flush=True)
    with open("analyze_5k.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("wrote analyze_5k.json")


if __name__ == "__main__":
    main()
