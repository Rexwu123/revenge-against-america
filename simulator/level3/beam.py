#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Beam search for the Canada level of 《向美国复仇》.

Finds the optimal 92-turn route (beam search, width >= 5000). Reuses the
exact engine in sim.py; the deterministic transition here mirrors
sim.Game.play_turn step by step, with random draws handled
deterministically in "zero" mode (best-case luck, the same mode level 1
and level 2 use for their optima):

- raid_supply: never ambushed (alliance缴获 +2 金 still applies);
- negotiate: never collapses;
- militia join (every 4th turn): always joins;
- random shock: never fires.

Cards are branched in stage 0 (before the actions), exactly like the
engine: the engine plays them at step 0 of the turn, one after another,
each checked against the current values -- so militia + alliance on
the SAME turn is legal when the alliance becomes ready only after the
militia's +10 people, and likewise alliance + bluff.
The T2 annexation choice branches in stage D (refuse only in the beam;
accept ends the game immediately).

The state carries 19 fields -- (money, people, army, diplo, york,
lake, mobilized_upper, mobilized_lower, refused_annex,
tecumseh_contacts, intel_count, gifts_given, militia, alliance,
bluff, alliance_broken, pause_turns, detroit, rescue_used).

A self-check cross-validates transition() against sim.Game on random
legal routes (rng forced to 0.5: no ambush, no collapse, join always,
no shock) and aborts on any mismatch.

beam_search() also reports the best no-shortfall final state (money >= 1,
the other three >= 20) and the T92 rating lines derived from it
(floor(85%) / floor(70%) of its total, per Patch 1 A3); sim.grade()
is updated to those lines once the beam lands.

Standard library only. Run: python3 beam.py [--width N] [--mode zero]
[--out PATH] [--verbose]
"""

import argparse
import json
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim

# state: (money, people, army, diplo, york, lake, mobilized_upper,
# mobilized_lower, refused_annex, tecumseh_contacts, intel_count,
# gifts_given, militia, alliance, bluff, alliance_broken, pause_turns,
# detroit, rescue_used)
INITIAL_STATE = (40, 60, 40, 45, 2, 0, False, False, False, 0, 0, 0,
                 False, False, False, False, 0, None, False)
CATEGORIES = ("internal", "military", "diplo")


# --------------------------------------------------------------------------
# Action tables: per turn, per category: list of (id, dm, dp, da, dd).
# Built from sim.effective_fx, so turn-varying windows are shared.
# --------------------------------------------------------------------------
def _build_action_tables():
    tables = {}
    for turn in range(1, sim.NUM_TURNS + 1):
        per_cat = {}
        for cat in CATEGORIES:
            entries = []
            for action in sim.ACTIONS[cat]:
                fx = sim.effective_fx(action["id"], turn)
                entries.append((action["id"], fx[0], fx[1], fx[2], fx[3]))
            per_cat[cat] = entries
        tables[turn] = per_cat
    return tables


ACTION_TABLES = _build_action_tables()


# --------------------------------------------------------------------------
# Deterministic transition (mirrors sim.Game.play_turn exactly).
# --------------------------------------------------------------------------
def _battle(money, people, army, diplo, york, lake, alliance,
            alliance_broken, need_good, need_ok, good_fx, ok_fx, bad_fx,
            capital_floor=None):
    """Mirror sim.Game.battle. Returns (money, people, army, diplo, york,
    outcome) or None if the capital falls."""
    if capital_floor is not None and army < capital_floor:
        return None
    if army >= need_good:
        return (money + good_fx[0], people + good_fx[1],
                army + good_fx[2], diplo + good_fx[3], york, "good")
    if army >= need_ok:
        fx = list(ok_fx)
        if alliance and not alliance_broken:
            fx[2] += 2
        return (money + fx[0], people + fx[1], army + fx[2],
                diplo + fx[3], york, "ok")
    return (money + bad_fx[0], people + bad_fx[1], army + bad_fx[2],
            diplo + bad_fx[3], york, "bad")


def _apply_wanted_cards(state, want_militia, want_alliance, want_bluff,
                        turn):
    """Play wanted cards in order militia -> alliance -> bluff, each
    checked against the CURRENT values (exactly like sim.run_game,
    which calls card_ready fresh for each card after the previous one
    was played). So militia + alliance on the SAME turn is legal when
    the alliance becomes ready only after the militia's +10 people.
    Raises ValueError if a wanted card is not ready when its turn comes.
    """
    (money, people, army, diplo, york, lake, mobilized_upper,
     mobilized_lower, refused_annex, tecumseh_contacts, intel_count,
     gifts_given, militia, alliance, bluff, alliance_broken,
     pause_turns, detroit, rescue_used) = state
    if want_militia:
        if militia or not (mobilized_upper and mobilized_lower) \
                or people < 55 or not refused_annex:
            raise ValueError("militia not allowed on turn %d" % turn)
        people += 10
        army += 15
        militia = True
    if want_alliance:
        if alliance or not militia or tecumseh_contacts < 2 \
                or gifts_given < 1 or money < 18 or people < 58:
            raise ValueError("alliance not allowed on turn %d" % turn)
        money -= 15
        army += 20
        diplo += 2
        alliance = True
    if want_bluff:
        if bluff or not militia or not alliance or intel_count < 2 \
                or turn > 6 or detroit is not None:
            raise ValueError("bluff not allowed on turn %d" % turn)
        money += 8
        people += 6
        army += 5
        diplo += 3
        pause_turns = 3
        detroit = "bluff"
        bluff = True
    return (money, people, army, diplo, york, lake, mobilized_upper,
            mobilized_lower, refused_annex, tecumseh_contacts,
            intel_count, gifts_given, militia, alliance, bluff,
            alliance_broken, pause_turns, detroit, rescue_used)


def transition(state, turn, choice, probe_mode="zero"):
    """Apply one turn deterministically.

    state: the 19-field tuple at turn start (clamped values). choice:
    {"internal": id, "military": id, "diplo": id, "militia": bool,
    "alliance": bool, "bluff": bool, "refuse": bool} (card choices
    default to decline; refuse defaults to True). Returns the end-of-turn
    state tuple, or None if the turn ends in failure.
    probe_mode: only "zero" is supported (best-case luck).
    """
    if probe_mode != "zero":
        raise ValueError("only zero mode is supported for level 3")
    # 0. card plays (step-0 spends; sequential, see _apply_wanted_cards).
    state = _apply_wanted_cards(state, choice.get("militia", False),
                                choice.get("alliance", False),
                                choice.get("bluff", False), turn)
    (money, people, army, diplo, york, lake, mobilized_upper,
     mobilized_lower, refused_annex, tecumseh_contacts, intel_count,
     gifts_given, militia, alliance, bluff, alliance_broken,
     pause_turns, detroit, rescue_used) = state

    # 1. three actions, internal -> military -> diplo.
    for category in CATEGORIES:
        action_id = choice[category]
        entry = None
        for cand in ACTION_TABLES[turn][category]:
            if cand[0] == action_id:
                entry = cand
                break
        if entry is None:
            raise ValueError("unknown %s action %r" % (category, action_id))
        if not sim.action_unlocked(action_id, turn):
            raise ValueError("action %r is locked on turn %d"
                             % (action_id, turn))
        _id, dm, dp, da, dd = entry
        money += dm
        people += dp
        army += da
        diplo += dd
        if action_id == "mobilize_upper":
            mobilized_upper = True
        elif action_id == "mobilize_lower":
            mobilized_lower = True
        elif action_id == "fortify_york":
            york = min(sim.YORK_MAX, york + 1)
        elif action_id == "lake_fleet":
            lake = min(sim.LAKE_MAX, lake + 1)
        elif action_id == "tecumseh":
            tecumseh_contacts += 1
        elif action_id == "intel":
            intel_count += 1
        elif action_id == "gifts":
            gifts_given += 1
        elif action_id == "raid_supply":
            # zero mode: never ambushed; alliance缴获 +2 金.
            if alliance and not alliance_broken:
                money += 2
        # negotiate never collapses in zero mode.

    # 2. card continuous effects (zero mode: militia join always fires).
    if militia and turn % 4 == 0:
        people += 1
        army += 2
    if alliance and not alliance_broken and turn % 6 == 0:
        army += 2

    # 3. upkeep (bluff pause exempts it).
    if pause_turns > 0:
        pause_turns -= 1
    else:
        up = sim.upkeep(turn)
        money += up[0]
        people += up[1]
        army += up[2]
        diplo += up[3]

    # 4. random shock: none in zero mode.

    # 5. fixed event.
    if turn == 1:
        people += 2
        diplo -= 3
    elif turn == 2:
        if choice.get("refuse", True):
            refused_annex = True
            people += 3
            diplo -= 2
        else:
            return None  # annexed
    elif turn == 4:
        if army >= 40:
            people += 2
            army += 2
    elif turn == 6:
        if detroit == "bluff":
            pass
        else:
            out = _battle(money, people, army, diplo, york, lake,
                          alliance, alliance_broken, 50, 38,
                          (4, 4, -2, 0), (0, -2, -5, 0), (0, -6, -9, 0))
            if out is None:
                return None
            money, people, army, diplo, york, r = out
            detroit = {"good": "won", "ok": "stalemate", "bad": "lost"}[r]
    elif turn == 12:
        out = _battle(money, people, army, diplo, york, lake,
                      alliance, alliance_broken, 55, 42,
                      (0, 5, -4, 0), (0, -2, -7, 0), (0, -7, -10, 0))
        if out is None:
            return None
        money, people, army, diplo, york, r = out
        if r == "bad":
            york = max(0, york - 1)
        people -= 2  # 布洛克之死
    elif turn == 16:
        money -= 4
        people -= 3
    elif turn == 20:
        out = _battle(money, people, army, diplo, york, lake,
                      alliance, alliance_broken, 52, 40,
                      (0, 3, -3, 0), (0, -2, -5, 0), (0, -5, -7, 0))
        if out is None:
            return None
        money, people, army, diplo, york, r = out
    elif turn == 26:
        money -= 3
        army -= 2
    elif turn == 32:
        # 约克之战：防御 >=4 且军事 >=45 守住；或综合分 >=90 惨胜；
        # 否则约克被烧即输。
        score = army + york * 8 + lake * 5
        if york >= 4 and army >= 45:
            people += 5
            army -= 4
        elif score >= 90:
            people += 3
            army -= 6
            york = max(0, york - 1)
        else:
            return None  # york_burned
    elif turn == 36:
        out = _battle(money, people, army, diplo, york, lake,
                      alliance, alliance_broken, 58, 44,
                      (0, 4, -3, 0), (0, -2, -6, 0), (0, -6, -9, 0),
                      capital_floor=22)
        if out is None:
            return None
        money, people, army, diplo, york, r = out
    elif turn == 42:
        if lake >= 2:
            people += 2
            diplo += 2
        else:
            people -= 4
            army -= 5
            diplo -= 2
    elif turn == 44:
        if alliance and not alliance_broken:
            if army >= 60:
                people += 3
                army -= 4
            else:
                alliance_broken = True
                people -= 5
                army -= 8
        else:
            out = _battle(money, people, army, diplo, york, lake,
                          alliance, alliance_broken, 56, 42,
                          (0, 2, -4, 0), (0, -2, -5, 0), (0, -4, -7, 0))
            if out is None:
                return None
            money, people, army, diplo, york, r = out
    elif turn == 50:
        money -= 5
        people -= 4
    elif turn == 56:
        if diplo >= 55:
            money += 4
            army += 6
        else:
            army += 2
    elif turn == 62:
        out = _battle(money, people, army, diplo, york, lake,
                      alliance, alliance_broken, 60, 46,
                      (0, 3, -4, 0), (0, -2, -7, 0), (0, -6, -10, 0),
                      capital_floor=24)
        if out is None:
            return None
        money, people, army, diplo, york, r = out
    elif turn == 66:
        out = _battle(money, people, army, diplo, york, lake,
                      alliance, alliance_broken, 64, 50,
                      (0, 4, -5, 0), (0, -3, -8, 0), (0, -7, -11, 0),
                      capital_floor=26)
        if out is None:
            return None
        money, people, army, diplo, york, r = out
        if r == "bad":
            york = max(0, york - 1)
    elif turn == 74:
        if diplo >= 55:
            people += 3
            diplo += 4
        else:
            diplo -= 4
    elif turn == 80:
        people += 4
        diplo -= 3
    elif turn == 86:
        if diplo >= 60:
            money += 5
            diplo += 3
        else:
            money -= 3
    elif turn == 90:
        out = _battle(money, people, army, diplo, york, lake,
                      alliance, alliance_broken, 54, 42,
                      (0, 3, -3, 0), (0, -3, -6, 0), (0, -6, -9, 0),
                      capital_floor=28)
        if out is None:
            return None
        money, people, army, diplo, york, r = out

    # 6. failure check on raw, unclamped values, in fixed order, with the
    # once-per-game rescue intercepting a money/people collapse.
    # No rescue on the final turn (T92).
    if money < 0 or people <= 0 or army < 0 or diplo < 0:
        if (money < 0 or people <= 0) and army >= 0 and diplo >= 0 \
                and not rescue_used and turn < sim.NUM_TURNS:
            if money < 0 and people <= 0:
                money, people = 0, 1
            elif money < 0:
                money = 0
                people = max(1, people - 2)
            else:
                people = 1
                money = max(0, money - 2)
            rescue_used = True
        else:
            return None

    # 7. clamp (upper bound only, exactly like sim.Game.clamp).
    money = min(100, money)
    people = min(100, people)
    army = min(100, army)
    diplo = min(100, diplo)
    return (money, people, army, diplo, york, lake, mobilized_upper,
            mobilized_lower, refused_annex, tecumseh_contacts,
            intel_count, gifts_given, militia, alliance, bluff,
            alliance_broken, pause_turns, detroit, rescue_used)


# --------------------------------------------------------------------------
# Self-check: transition() vs sim.Game on random legal routes.
# --------------------------------------------------------------------------
class _NeverBadRng:
    """random() 恒为 0.5：无袭扰伏击、无谈判谈崩、新民兵必加入、无随机冲击。
    这正是 zero 模式的运气口径。"""

    def random(self):
        return 0.5

    def gauss(self, mu, sigma):
        return mu

    def choice(self, seq):
        return seq[0]


def self_check(trials=200, seed=12345):
    """Cross-validate transition() against the engine. Raises on mismatch.

    Random choices also exercise the cards -- militia when eligible,
    alliance/bluff once the previous card is held -- and the T2 refuse
    choice. The compared state is the full 19-field tuple.
    """
    rng = random.Random(seed)
    for trial in range(trials):
        game = sim.Game(rng=_NeverBadRng())
        state = INITIAL_STATE
        for turn in range(1, sim.NUM_TURNS + 1):
            choice = {}
            for cat in CATEGORIES:
                options = [a["id"] for a in sim.ACTIONS[cat]
                           if sim.action_unlocked(a["id"], turn)]
                choice[cat] = rng.choice(options)
            if game.card_ready("militia") and rng.random() < 0.5:
                choice["militia"] = True
            if game.card_ready("alliance") and rng.random() < 0.5:
                choice["alliance"] = True
            if game.card_ready("bluff") and rng.random() < 0.5:
                choice["bluff"] = True
            if turn == 2:
                choice["refuse"] = rng.random() < 0.9
            # Cards are played by the caller before play_turn, exactly
            # like sim.run_game does.
            for card in ("militia", "alliance", "bluff"):
                if choice.get(card):
                    assert game.play_card(card), (trial, turn, card)
            game.play_turn(choice,
                           choice_refuse=choice.get("refuse", True))
            nxt = transition(state, turn, choice, "zero")
            if not game.alive:
                if nxt is not None:
                    raise AssertionError(
                        "trial %d turn %d: engine failed (%s) but transition "
                        "survived: %r" % (trial, turn, game.death_cause, nxt))
                break
            got = (game.money, game.people, game.army, game.diplo,
                   game.york, game.lake, game.mobilized_upper,
                   game.mobilized_lower, game.refused_annex,
                   game.tecumseh_contacts, game.intel_count,
                   game.gifts_given, game.cards["militia"],
                   game.cards["alliance"], game.cards["bluff"],
                   game.alliance_broken, game.pause_turns, game.detroit,
                   game.rescue_used)
            if nxt != got:
                raise AssertionError(
                    "trial %d turn %d choice %r: engine %r != transition %r"
                    % (trial, turn, choice, got, nxt))
            state = nxt
            if game.turn > sim.NUM_TURNS:
                break
    return True


# --------------------------------------------------------------------------
# Scoring helpers.
# --------------------------------------------------------------------------
def _score_total(state):
    return state[0] + state[1] + state[2] + state[3]


def _collapse_max_money(d):
    """Collapse entries that agree on everything except money, keeping max money.

    Money is weakly dominant: for fixed everything else a higher-money
    state can do everything a lower-money one can (same legality, same
    events, same rescue availability) and ends with a total at least as
    high. Dropping the dominated entry therefore loses no optimal route.
    """
    best = {}
    for key, value in d.items():
        group = key[1:]
        if group not in best or key[0] > best[group][0][0]:
            best[group] = (key, value)
    return {key: value for key, value in best.values()}


def _prune(beam, width):
    """Keep top `width` by total, reserving 20% for highest-money states.

    Pure total-score pruning is fatal: it fills the beam with states
    that burned all their money on people/army/diplo, and they all die
    of money failure a few turns later.
    """
    beam = _collapse_max_money(beam)
    if len(beam) <= width:
        return beam
    items = list(beam.items())
    n_reserve = max(1, width // 5)
    main = sorted(items, key=lambda kv: (-_score_total(kv[0]), -kv[0][0], kv[0]))
    reserve = sorted(items, key=lambda kv: (-kv[0][0], -_score_total(kv[0]), kv[0]))
    keep = {}
    for kv in main[:width - n_reserve]:
        keep[kv[0]] = kv[1]
    for kv in reserve[:n_reserve]:
        keep[kv[0]] = kv[1]
    return keep


def _prune_working(working, cap):
    """Mid-turn prune with the same money-diversity reserve as _prune."""
    working = _collapse_max_money(working)
    if len(working) <= cap:
        return working
    items = list(working.items())
    n_reserve = max(1, cap // 5)
    main = sorted(items, key=lambda kv: (-_score_total(kv[0][:4]), -kv[0][0], kv[0]))
    reserve = sorted(items, key=lambda kv: (-kv[0][0], -_score_total(kv[0][:4]), kv[0]))
    keep = {}
    for kv in main[:cap - n_reserve]:
        keep[kv[0]] = kv[1]
    for kv in reserve[:n_reserve]:
        keep[kv[0]] = kv[1]
    return keep


# --------------------------------------------------------------------------
# Beam search.
# --------------------------------------------------------------------------
def beam_search(width=5000, probe_mode="zero", verbose=False):
    """Beam search over 92 turns. Returns a report dict.

    The state is the 19-field tuple (see INITIAL_STATE). Cards are
    branched in stage 0 (before the actions): no card / militia /
    alliance / bluff -- each only when legal on turn-start values
    (militia + alliance on the same turn is illegal, as is
    alliance + bluff). The T2 annexation choice is always refuse in the
    beam (accept ends the game). If the beam empties before T92 (no
    route survives that far), best_total is None and the report records
    how far the beam got.
    """
    if probe_mode != "zero":
        raise ValueError("only zero mode is supported for level 3")
    beam = {INITIAL_STATE: None}  # state -> placeholder
    parents = []  # per turn: {end_state: (parent_state, choice)}
    survivors = []
    stage_cap = max(width * 4, 1000)
    for turn in range(1, sim.NUM_TURNS + 1):
        # Stage 0: card branches. Enumerate every subset of
        # {militia, alliance, bluff}; a subset is legal only if every
        # card in it is ready when its turn comes (sequential, see
        # _apply_wanted_cards -- militia + alliance on the same turn is
        # legal when the alliance becomes ready after the militia).
        working = {}
        for state in beam:
            for want in ((), ("militia",), ("alliance",), ("bluff",),
                         ("militia", "alliance"), ("alliance", "bluff"),
                         ("militia", "alliance", "bluff")):
                if "bluff" in want and turn > 6:
                    continue
                try:
                    key = _apply_wanted_cards(
                        state, "militia" in want, "alliance" in want,
                        "bluff" in want, turn)
                except ValueError:
                    continue
                if key not in working:
                    working[key] = (state, {"militia": "militia" in want,
                                            "alliance": "alliance" in want,
                                            "bluff": "bluff" in want})
        # Stages A-C: one category each.
        for ci, category in enumerate(CATEGORIES):
            nxt = {}
            for key, (parent, partial) in working.items():
                (m, p, a, d, yk, lk, mu, ml, ra, tc, ic, gg, mi, al,
                 bl, ab, pt, dt, ru) = key
                for _id, dm, dp, da, dd in ACTION_TABLES[turn][category]:
                    if not sim.action_unlocked(_id, turn):
                        continue
                    m2 = m + dm
                    p2 = p + dp
                    a2 = a + da
                    d2 = d + dd
                    yk2, lk2 = yk, lk
                    mu2, ml2, tc2, ic2, gg2 = mu, ml, tc, ic, gg
                    if _id == "mobilize_upper":
                        mu2 = True
                    elif _id == "mobilize_lower":
                        ml2 = True
                    elif _id == "fortify_york":
                        yk2 = min(sim.YORK_MAX, yk + 1)
                    elif _id == "lake_fleet":
                        lk2 = min(sim.LAKE_MAX, lk + 1)
                    elif _id == "tecumseh":
                        tc2 = tc + 1
                    elif _id == "intel":
                        ic2 = ic + 1
                    elif _id == "gifts":
                        gg2 = gg + 1
                    elif _id == "raid_supply":
                        if al and not ab:
                            m2 += 2  # zero mode: no ambush, alliance缴获
                    new_partial = dict(partial)
                    new_partial[category] = _id
                    new_key = (m2, p2, a2, d2, yk2, lk2, mu2, ml2, ra,
                               tc2, ic2, gg2, mi, al, bl, ab, pt, dt, ru)
                    if new_key not in nxt:
                        nxt[new_key] = (parent, new_partial)
            working = _prune_working(nxt, stage_cap)
        # Stage D: card continuous effects + upkeep + event (+ T2 refuse)
        # + failure (+ rescue) + clamp -> next beam.
        new_beam = {}
        turn_parents = {}
        for key, (parent, partial) in working.items():
            (m, p, a, d, yk, lk, mu, ml, ra, tc, ic, gg, mi, al,
             bl, ab, pt, dt, ru) = key
            # Continuous effects.
            if mi and turn % 4 == 0:
                p += 1
                a += 2
            if al and not ab and turn % 6 == 0:
                a += 2
            # Upkeep.
            if pt > 0:
                pt -= 1
            else:
                up = sim.upkeep(turn)
                m += up[0]
                p += up[1]
                a += up[2]
                d += up[3]
            # Event (T2 always refuse in the beam).
            if turn == 1:
                p += 2
                d -= 3
            elif turn == 2:
                ra = True
                p += 3
                d -= 2
            elif turn == 4:
                if a >= 40:
                    p += 2
                    a += 2
            elif turn == 6:
                if dt == "bluff":
                    pass
                else:
                    out = _battle(m, p, a, d, yk, lk, al, ab, 50, 38,
                                  (4, 4, -2, 0), (0, -2, -5, 0),
                                  (0, -6, -9, 0))
                    if out is None:
                        continue
                    m, p, a, d, yk, r = out
                    dt = {"good": "won", "ok": "stalemate",
                          "bad": "lost"}[r]
            elif turn == 12:
                out = _battle(m, p, a, d, yk, lk, al, ab, 55, 42,
                              (0, 5, -4, 0), (0, -2, -7, 0), (0, -7, -10, 0))
                if out is None:
                    continue
                m, p, a, d, yk, r = out
                if r == "bad":
                    yk = max(0, yk - 1)
                p -= 2
            elif turn == 16:
                m -= 4
                p -= 3
            elif turn == 20:
                out = _battle(m, p, a, d, yk, lk, al, ab, 52, 40,
                              (0, 3, -3, 0), (0, -2, -5, 0), (0, -5, -7, 0))
                if out is None:
                    continue
                m, p, a, d, yk, r = out
            elif turn == 26:
                m -= 3
                a -= 2
            elif turn == 32:
                score = a + yk * 8 + lk * 5
                if yk >= 4 and a >= 45:
                    p += 5
                    a -= 4
                elif score >= 90:
                    p += 3
                    a -= 6
                    yk = max(0, yk - 1)
                else:
                    continue  # york_burned
            elif turn == 36:
                out = _battle(m, p, a, d, yk, lk, al, ab, 58, 44,
                              (0, 4, -3, 0), (0, -2, -6, 0), (0, -6, -9, 0),
                              capital_floor=22)
                if out is None:
                    continue
                m, p, a, d, yk, r = out
            elif turn == 42:
                if lk >= 2:
                    p += 2
                    d += 2
                else:
                    p -= 4
                    a -= 5
                    d -= 2
            elif turn == 44:
                if al and not ab:
                    if a >= 60:
                        p += 3
                        a -= 4
                    else:
                        ab = True
                        p -= 5
                        a -= 8
                else:
                    out = _battle(m, p, a, d, yk, lk, al, ab, 56, 42,
                                  (0, 2, -4, 0), (0, -2, -5, 0),
                                  (0, -4, -7, 0))
                    if out is None:
                        continue
                    m, p, a, d, yk, r = out
            elif turn == 50:
                m -= 5
                p -= 4
            elif turn == 56:
                if d >= 55:
                    m += 4
                    a += 6
                else:
                    a += 2
            elif turn == 62:
                out = _battle(m, p, a, d, yk, lk, al, ab, 60, 46,
                              (0, 3, -4, 0), (0, -2, -7, 0), (0, -6, -10, 0),
                              capital_floor=24)
                if out is None:
                    continue
                m, p, a, d, yk, r = out
            elif turn == 66:
                out = _battle(m, p, a, d, yk, lk, al, ab, 64, 50,
                              (0, 4, -5, 0), (0, -3, -8, 0), (0, -7, -11, 0),
                              capital_floor=26)
                if out is None:
                    continue
                m, p, a, d, yk, r = out
                if r == "bad":
                    yk = max(0, yk - 1)
            elif turn == 74:
                if d >= 55:
                    p += 3
                    d += 4
                else:
                    d -= 4
            elif turn == 80:
                p += 4
                d -= 3
            elif turn == 86:
                if d >= 60:
                    m += 5
                    d += 3
                else:
                    m -= 3
            elif turn == 90:
                out = _battle(m, p, a, d, yk, lk, al, ab, 54, 42,
                              (0, 3, -3, 0), (0, -3, -6, 0), (0, -6, -9, 0),
                              capital_floor=28)
                if out is None:
                    continue
                m, p, a, d, yk, r = out
            # Failure check + rescue (banned on T92).
            ru2 = ru
            if m < 0 or p <= 0 or a < 0 or d < 0:
                if (m < 0 or p <= 0) and a >= 0 and d >= 0 \
                        and not ru and turn < sim.NUM_TURNS:
                    if m < 0 and p <= 0:
                        m, p = 0, 1
                    elif m < 0:
                        m = 0
                        p = max(1, p - 2)
                    else:
                        p = 1
                        m = max(0, m - 2)
                    ru2 = True
                else:
                    continue
            m = min(100, m)
            p = min(100, p)
            a = min(100, a)
            d = min(100, d)
            end_state = (m, p, a, d, yk, lk, mu, ml, ra, tc, ic, gg,
                         mi, al, bl, ab, pt, dt, ru2)
            if end_state not in new_beam:
                choice = {"militia": partial.get("militia", False),
                          "alliance": partial.get("alliance", False),
                          "bluff": partial.get("bluff", False),
                          "internal": partial["internal"],
                          "military": partial["military"],
                          "diplo": partial["diplo"],
                          "refuse": True}
                new_beam[end_state] = None
                turn_parents[end_state] = (parent, choice)
        beam = _prune(new_beam, width)
        parents.append({s: turn_parents[s] for s in beam})
        survivors.append(len(beam))
        if verbose:
            print("turn %d: beam %d" % (turn, len(beam)), file=sys.stderr)
        if not beam:
            break
    if not beam:
        return {"probe_mode": probe_mode, "objective": "total",
                "width": width, "best_total": None, "best_money": None,
                "best_state": None, "best_grade": None, "route": [],
                "survivors_per_turn": survivors, "final_beam_size": 0,
                "last_turn_reached": len(survivors),
                "epilogue": None, "best_no_shortfall_total": None,
                "best_no_shortfall_state": None, "t92_rating_lines": None}
    best_state = max(beam, key=lambda s: (_score_total(s), s[0], s[1], s[5]))
    route = _reconstruct(parents, best_state, probe_mode)
    # Consistency check: the replayed route must land exactly on best_state.
    if route:
        last = route[-1]
        replayed = (last["end_money"], last["end_people"], last["end_army"],
                    last["end_diplo"], last["end_york"], last["end_lake"],
                    last["mobilized_upper"], last["mobilized_lower"],
                    last["refused_annex"], last["tecumseh_contacts"],
                    last["intel_count"], last["gifts_given"],
                    last["militia"], last["alliance"], last["bluff"],
                    last["alliance_broken"], last["pause_turns"],
                    last["detroit"], last["rescue_used"])
        if tuple(replayed) != tuple(best_state):
            raise AssertionError(
                "beam route replay %r != best_state %r" % (replayed, best_state))
    grade = sim.grade(_score_total(best_state), best_state[0],
                      best_state[1], best_state[2], best_state[3])
    # The best final state with NO shortfall (money >= 1, the other
    # three >= 20) -- the base for the T92 rating lines, set by the same
    # 85%/70% method as level 1's lines (floor, per Patch 1 A3:
    # floor(0.85 x total) / floor(0.70 x total)). sim.grade() uses
    # these same lines (RATING_SOLID / RATING_STEADY in sim.py).
    no_shortfall = [s for s in beam
                    if s[0] >= 1 and s[1] >= 20 and s[2] >= 20 and s[3] >= 20]
    if no_shortfall:
        best_ns = max(no_shortfall,
                      key=lambda s: (_score_total(s), s[0], s[1], s[5]))
        ns_total = _score_total(best_ns)
        t92_lines = {"base_total": ns_total,
                     "solid": math.floor(0.85 * ns_total),
                     "steady": math.floor(0.70 * ns_total)}
    else:
        best_ns = None
        ns_total = None
        t92_lines = None
    # The epilogue (T92, burn by default) does not change the state;
    # report it from the best final army/diplo.
    epilogue = _epilogue_outcome(best_state[2], best_state[3])
    return {"probe_mode": probe_mode, "objective": "total",
            "width": width, "best_total": _score_total(best_state),
            "best_money": best_state[0],
            "best_state": list(best_state), "best_grade": grade,
            "route": route, "survivors_per_turn": survivors,
            "final_beam_size": len(beam),
            "last_turn_reached": len(survivors), "epilogue": epilogue,
            "best_no_shortfall_total": ns_total,
            "best_no_shortfall_state": (list(best_ns) if best_ns else None),
            "t92_rating_lines": t92_lines}


def _epilogue_outcome(army, diplo):
    """Mirror sim.Game.epilogue('burn'): (grade, score)."""
    if army >= 75:
        scale = 3
    elif army >= 55:
        scale = 2
    elif army >= 35:
        scale = 1
    else:
        return ("空手而归", 0)
    if diplo >= 55:
        kept = scale
    elif diplo >= 35:
        kept = max(1, scale - 1)
    else:
        return ("到手又丢了", 0)
    grade = {3: "大仇得报", 2: "仇报了一半", 1: "留了个念想"}[kept]
    return (grade, kept * 5)


def _reconstruct(parents, best_state, mode="zero"):
    """Walk backpointers and replay the route to get per-turn end states."""
    choices = []
    state = best_state
    for turn in range(len(parents), 0, -1):
        parent, choice = parents[turn - 1][state]
        choices.append(choice)
        state = parent
    choices.reverse()
    route = []
    state = INITIAL_STATE
    for i, choice in enumerate(choices):
        turn = i + 1
        state = transition(state, turn, choice, mode)
        route.append({"turn": turn,
                      "choice_militia": choice.get("militia", False),
                      "choice_alliance": choice.get("alliance", False),
                      "choice_bluff": choice.get("bluff", False),
                      "internal": choice["internal"],
                      "military": choice["military"],
                      "diplo": choice["diplo"],
                      "refuse": choice.get("refuse", True) if turn == 2 else None,
                      "end_money": state[0], "end_people": state[1],
                      "end_army": state[2], "end_diplo": state[3],
                      "end_york": state[4], "end_lake": state[5],
                      "mobilized_upper": state[6],
                      "mobilized_lower": state[7],
                      "refused_annex": state[8],
                      "tecumseh_contacts": state[9],
                      "intel_count": state[10],
                      "gifts_given": state[11],
                      "militia": state[12], "alliance": state[13],
                      "bluff": state[14], "alliance_broken": state[15],
                      "pause_turns": state[16], "detroit": state[17],
                      "rescue_used": state[18]})
    return route


def _cli(argv=None):
    parser = argparse.ArgumentParser(
        description="Canada-level beam search for 《向美国复仇》"
    )
    parser.add_argument("--width", type=int, default=5000)
    parser.add_argument("--mode", choices=["zero"], default="zero")
    parser.add_argument("--out", default=None)
    parser.add_argument("--self-check", action="store_true")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args(argv)
    if args.self_check:
        print("self_check...", flush=True)
        ok = self_check()
        print("self_check passed:", ok)
        return 0
    report = beam_search(width=args.width, probe_mode=args.mode,
                         verbose=args.verbose)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            json.dump(report, handle, ensure_ascii=False, indent=2)
        print("wrote %s" % args.out)
    summary = {k: report[k] for k in
               ("probe_mode", "objective", "width", "best_total",
                "best_money", "best_state", "best_grade", "epilogue",
                "best_no_shortfall_total", "best_no_shortfall_state",
                "t92_rating_lines", "final_beam_size", "last_turn_reached")}
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(_cli())
