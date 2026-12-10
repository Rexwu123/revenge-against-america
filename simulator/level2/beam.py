"""Beam search for the Tecumseh level of 《向美国复仇》.

Finds the optimal 73-turn route (beam search, width >= 5000). Reuses the
exact engine in sim.py; the deterministic transition here mirrors
sim.Game.play_turn step by step, with probe collapse handled
deterministically: mode "zero" (probe never collapses) or "expected"
(probe diplo gain replaced by its expected value 1.6).

A self-check cross-validates transition() against sim.Game on random legal
routes (probe forced never to collapse) and aborts on any mismatch.

Cards are branched in stage 0 (before the actions), exactly like the
chart in level 1: the engine plays them at step 0, so a prohibition
taken this turn locks the manual ban action for the same turn, and
muskets/prohibition taken this turn require the alliance already held
at turn start (the engine's validate_choice reads turn-start state --
so alliance + muskets on the SAME turn is illegal, but muskets +
prohibition together, once the alliance is held, is legal). The T12
bribe branches in stage D (accept/refuse), like level 1's T7/T8 event
choices.

The state carries 16 fields -- (money, people, army, diplo, defense,
tribes, alliance, british, prophet, muskets, prohibition,
bribe_refused, rescue_used, alliance_turn, muskets_turn,
alliance_lost). alliance_turn / muskets_turn are needed for the
join-bonus (every 4 turns after the alliance) and the British demands
(every 10 turns after the muskets); both are functions of
(turn - card_turn), so they must ride in the state.

beam_search() also reports the best no-shortfall final state (money >= 1,
the other three >= 20) and the T73 rating lines derived from it
(round(85%) / round(70%) of its total, the same method level 1 used
for its 208/172 and 339/279 lines); sim.grade() is updated to those
lines once the beam lands.

No exact_max_money DP: unlike level 1's 20-turn opening, there is no
cheap exact DP for this 73-turn game with its card-turn state; the
beam settles the optimum.

Standard library only. Run: python3 beam.py [--width N] [--mode zero|expected]
[--objective total|money] [--out PATH] [--verbose]
"""

import argparse
import json
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim

# state: (money, people, army, diplo, defense, tribes, alliance,
# british, prophet, muskets, prohibition, bribe_refused, rescue_used,
# alliance_turn, muskets_turn, alliance_lost)
INITIAL_STATE = (30, 55, 30, 35, 2, 0, False, False, False, False, False,
                 False, False, 0, 0, False)
CATEGORIES = ("internal", "military", "diplo")


# --------------------------------------------------------------------------
# Action tables: per turn, per category: list of (id, dm, dp, da, dd, ddef).
# --------------------------------------------------------------------------
def _build_action_tables():
    tables = {}
    for turn in range(1, sim.NUM_TURNS + 1):
        per_cat = {}
        for cat in CATEGORIES:
            entries = []
            for action in sim.ACTIONS[cat]:
                fx = sim.effective_fx(action["id"], turn)
                entries.append((
                    action["id"],
                    fx.get("money", 0),
                    fx.get("people", 0),
                    fx.get("army", 0),
                    fx.get("diplo", 0),
                    fx.get("defense", 0),
                ))
            per_cat[cat] = entries
        tables[turn] = per_cat
    return tables


ACTION_TABLES = _build_action_tables()


def _legality(category, turn, fa, fd, prohibition):
    """Legal entries for a category: list of (id, fx_tuple, blocked, fallback).

    fa/fd = whether army/diplo was already >= 100 at turn start (pre-card).
    Blocked iff the action has a positive gain on a capped stat. If every
    action in the category is blocked, exactly one is the fallback: smallest
    capped loss (sum of capped positive gains), tie -> largest other-gain
    score (sum of other positive gains), tie -> first in listed order.
    The manual ban is not offered once the prohibition card is active.
    """
    entries = []
    for action in ACTION_TABLES[turn][category]:
        # Turn/flag gates live in sim.action_unlocked (ban locked once
        # the prohibition card is active; ambush T26-37 only; raid
        # locked T30-33). Beam and sim must offer the same list.
        if not sim.action_unlocked(action[0], turn, prohibition):
            continue
        _id, dm, dp, da, dd, ddef = action
        blocked = (da > 0 and fa) or (dd > 0 and fd)
        entries.append([_id, action[1:], blocked, False])
    if entries and all(e[2] for e in entries):
        best = None
        for idx, entry in enumerate(entries):
            _id, (_dm, _dp, da, dd, _ddef) = entry[0], entry[1]
            fx = entry[1]
            capped_loss = (fx[2] if (fa and fx[2] > 0) else 0) \
                + (fx[3] if (fd and fx[3] > 0) else 0)
            other_gain = 0
            for k, v in enumerate(fx):
                if v <= 0:
                    continue
                if k == 2 and fa:
                    continue
                if k == 3 and fd:
                    continue
                other_gain += v
            # Level-2 fallback rule (see sim.compute_category_state):
            # largest other-gain first, tie -> smallest capped loss.
            key = (-other_gain, capped_loss, idx)
            if best is None or key < best[0]:
                best = (key, entry)
        best[1][3] = True
    return [(e[0], e[1], e[2], e[3]) for e in entries]


# --------------------------------------------------------------------------
# Deterministic transition (mirrors sim.Game.play_turn exactly).
# --------------------------------------------------------------------------
def transition(state, turn, choice, probe_mode="zero"):
    """Apply one turn deterministically.

    state: the 16-field tuple at turn start (clamped values). choice:
    {"internal": id, "military": id, "diplo": id, "alliance": bool,
    "muskets": bool, "prohibition": bool, "bribe": "accept"/"refuse",
    "epilogue": "capture"/"release"} (card choices default to decline;
    the epilogue is only read on the final turn). Returns the end-of-turn
    state tuple, or None if the turn ends in failure.
    probe_mode: "zero" (probe never collapses) or "expected" (probe diplo
    gain = 1.6). Mirrors sim.Game.play_turn step by step, including the
    three cards, the whiskey step, Tippecanoe / bribe / Thames, the
    join-bonus, the British demands and the alliance collapse.
    """
    (money, people, army, diplo, defense, tribes, alliance, british,
     prophet, muskets, prohibition, bribe_refused, rescue_used,
     alliance_turn, muskets_turn, alliance_lost) = state
    fa = army >= 100
    fd = diplo >= 100

    # 0. card plays (step-0 spends; muskets/prohibition need the alliance
    # already held at turn start, so alliance + muskets on the same turn
    # is illegal -- exactly as sim.validate_choice enforces).
    if choice.get("alliance"):
        if alliance or alliance_lost or tribes < 3 or people < 50 \
                or not bribe_refused or money < sim.ALLIANCE_COST:
            raise ValueError("alliance not allowed on turn %d" % turn)
        money -= sim.ALLIANCE_COST
        army += sim.ALLIANCE_ARMY
        people += sim.ALLIANCE_PEOPLE
        alliance = True
        alliance_turn = turn
    if choice.get("muskets"):
        if muskets or not alliance or not british \
                or money < sim.MUSKETS_COST or people < 50:
            raise ValueError("muskets not allowed on turn %d" % turn)
        money -= sim.MUSKETS_COST
        diplo -= sim.MUSKETS_DIPLO_COST
        army += sim.MUSKETS_ARMY
        muskets = True
        muskets_turn = turn
    if choice.get("prohibition"):
        if prohibition or not alliance or not prophet \
                or money < sim.PROHIBITION_COST or people < 55:
            raise ValueError("prohibition not allowed on turn %d" % turn)
        money -= sim.PROHIBITION_COST
        prohibition = True

    # 1. three actions, internal -> military -> diplo.
    ban_this_turn = False
    for category in CATEGORIES:
        action_id = choice[category]
        entry = None
        for cand in _legality(category, turn, fa, fd, prohibition):
            if cand[0] == action_id:
                entry = cand
                break
        if entry is None:
            raise ValueError("unknown %s action %r" % (category, action_id))
        _id, (dm, dp, da, dd, ddef), blocked, fallback = entry
        if blocked and not fallback:
            raise ValueError("action %r is blocked on turn %d" % (action_id, turn))
        if fallback:
            if fa:
                da = 0
            if fd:
                dd = 0
        elif action_id == "probe" and probe_mode == "expected":
            dd = 1.6
        overflow = False
        if not fallback:
            if (da > 0 and army + da > 100) or (dd > 0 and diplo + dd > 100):
                overflow = True
        money += dm
        people += dp
        army += da
        diplo += dd
        defense += ddef
        if overflow:
            people += 1  # raw, unclamped; clamped in step 5
        if action_id == "ban":
            ban_this_turn = True
        if action_id == "tribe":
            tribes += 1
        if action_id == "british":
            british = True
        if action_id == "prophet":
            prophet = True

    # 2. whiskey: white traders sell whiskey every turn.
    if prohibition:
        people += 3
        money -= sim.PROHIBITION_MAINTENANCE
    elif not ban_this_turn:
        people -= 3
        army -= 1

    # 3. fixed event.
    event = sim.EVENTS[turn - 1]
    thames_defeat = False
    if event["fx"] == "tippecanoe":
        if defense >= sim.TIPPECANOE_HOLD:
            army -= 3
            people -= 2
        else:
            army -= 6
            people -= 6
            defense -= 1
    elif event["fx"] == "bribe":
        if choice.get("bribe", "refuse") == "accept":
            money += 8
            people -= 5
        else:
            people += 2
            bribe_refused = True
    elif event["fx"] == "detroit_eve":
        if army >= 45:
            people += 3
            army += 1
        else:
            army -= 2
            people -= 2
    elif event["fx"] == "meigs":
        if army >= 50:
            people += 2
            army += 1
        else:
            army -= 2
            people -= 2
    elif event["fx"] == "thames":
        if army >= sim.THAMES_ARMY or (
                alliance and army >= sim.THAMES_ARMY_ALLIANCE):
            army -= 5
            people -= 3
        else:
            thames_defeat = True
    else:
        for key, value in event["fx"].items():
            if key == "money":
                money += value
            elif key == "people":
                people += value
            elif key == "army":
                army += value
            elif key == "diplo":
                diplo += value
    # Alliance join-bonus: every 4th turn after the alliance.
    if (alliance and alliance_turn and turn > alliance_turn
            and (turn - alliance_turn) % sim.ALLIANCE_JOIN_EVERY == 0):
        army += sim.ALLIANCE_JOIN_ARMY
        people += sim.ALLIANCE_JOIN_PEOPLE
    # British demands: every 10th turn after the muskets.
    if (muskets and muskets_turn and turn > muskets_turn
            and (turn - muskets_turn) % sim.MUSKETS_DEMAND_EVERY == 0):
        diplo -= sim.MUSKETS_DEMAND_DIPLO
    # Alliance collapse: people at or below the break line.
    if alliance and people <= sim.ALLIANCE_BREAK_PEOPLE:
        alliance = False
        alliance_lost = True
        army -= sim.ALLIANCE_BREAK_ARMY
        people -= sim.ALLIANCE_BREAK_PEOPLE_HIT

    # 4. failure check on raw, unclamped values, in fixed order, with the
    # once-per-game rescue intercepting a money/people collapse
    # (army/diplo collapse is not rescuable, nor is Thames defeat).
    # No rescue on the final turn (T73) -- a final-turn collapse ends
    # the game directly.
    if thames_defeat or money < 0 or people <= 0 or army < 0 or diplo < 0:
        if not thames_defeat and (money < 0 or people <= 0) \
                and army >= 0 and diplo >= 0 \
                and not rescue_used and turn < sim.NUM_TURNS:
            rescued = {"money": money, "people": people}
            sim.apply_rescue(rescued)
            money, people = rescued["money"], rescued["people"]
            rescue_used = True
        else:
            return None

    # 5. clamp.
    money = max(0, min(100, money))
    people = max(0, min(100, people))
    army = max(0, min(100, army))
    diplo = max(0, min(100, diplo))
    defense = max(0, min(5, defense))
    return (money, people, army, diplo, defense, tribes, alliance,
            british, prophet, muskets, prohibition, bribe_refused,
            rescue_used, alliance_turn, muskets_turn, alliance_lost)


# --------------------------------------------------------------------------
# Self-check: transition() vs sim.Game on random legal routes.
# --------------------------------------------------------------------------
class _NeverCollapseRng:
    def random(self):
        return 0.99


def self_check(trials=200, seed=12345):
    """Cross-validate transition() against the engine. Raises on mismatch.

    The random choices also exercise the cards -- alliance when eligible,
    muskets/prohibition once the alliance is held, and a random bribe
    choice at T12. The compared state is the full 16-field tuple.
    """
    rng = random.Random(seed)
    for trial in range(trials):
        game = sim.Game(rng=_NeverCollapseRng())
        state = INITIAL_STATE
        for turn in range(1, sim.NUM_TURNS + 1):
            st = game.state_for_strategy()
            choice = {}
            for cat in CATEGORIES:
                options = [a for a in st["actions"][cat]
                           if not a["blocked"] or a["fallback"]]
                choice[cat] = rng.choice(options)["id"]
            # Cards, only when legal (mirrors sim.validate_choice).
            if (st["tribes"] >= 3 and st["people"] >= 50
                    and st["bribe_refused"] and not st["alliance"]
                    and not st["alliance_lost"]
                    and st["money"] >= sim.ALLIANCE_COST
                    and rng.random() < 0.5):
                choice["alliance"] = True
            if (st["alliance"] and st["british"] and not st["muskets"]
                    and st["money"] >= sim.MUSKETS_COST
                    and st["people"] >= 50 and rng.random() < 0.5):
                choice["muskets"] = True
            if (st["alliance"] and st["prophet"] and not st["prohibition"]
                    and st["money"] >= sim.PROHIBITION_COST
                    and st["people"] >= 55 and rng.random() < 0.5):
                choice["prohibition"] = True
            if turn == sim.BRIBE_TURN:
                choice["bribe"] = ("accept" if rng.random() < 0.5
                                   else "refuse")
            if turn == sim.NUM_TURNS:
                choice["epilogue"] = ("release" if rng.random() < 0.5
                                      else "capture")
            game.play_turn(choice)
            nxt = transition(state, turn, choice, "zero")
            if game.fail_reason is not None:
                if nxt is not None:
                    raise AssertionError(
                        "trial %d turn %d: engine failed (%s) but transition "
                        "survived: %r" % (trial, turn, game.fail_reason, nxt))
                break
            got = (game.money, game.people, game.army, game.diplo,
                   game.defense, game.tribes, game.alliance, game.british,
                   game.prophet, game.muskets, game.prohibition,
                   game.bribe_refused, game.rescue_used,
                   game.alliance_turn or 0, game.muskets_turn or 0,
                   game.alliance_lost)
            if nxt != got:
                raise AssertionError(
                    "trial %d turn %d choice %r: engine %r != transition %r"
                    % (trial, turn, choice, got, nxt))
            state = nxt
            if game.over:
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
    events, same rescue availability, same overflow behaviour) and ends
    with a total at least as high. Dropping the dominated entry therefore
    loses no optimal route.
    """
    best = {}
    for key, value in d.items():
        group = key[1:]
        if group not in best or key[0] > best[group][0][0]:
            best[group] = (key, value)
    return {key: value for key, value in best.values()}


def _prune(beam, width, objective):
    """beam: dict state -> value. Keep top `width` by objective score.

    Pure total-score pruning is fatal here: it fills the beam with states
    that burned all their money on people/army/diplo, and they all die of
    money failure a few turns later. So for objective "total" we reserve
    20% of the beam for the highest-money states; for objective "money"
    we reserve 20% for highest total. Money-dominated near-duplicates
    are collapsed first, so the ranking runs on genuinely different states.
    """
    beam = _collapse_max_money(beam)
    if len(beam) <= width:
        return beam
    items = list(beam.items())
    n_reserve = max(1, width // 5)
    if objective == "money":
        main = sorted(items, key=lambda kv: (-kv[0][0], -_score_total(kv[0]), kv[0]))
        reserve = sorted(items, key=lambda kv: (-_score_total(kv[0]), -kv[0][0], kv[0]))
    else:
        main = sorted(items, key=lambda kv: (-_score_total(kv[0]), -kv[0][0], kv[0]))
        reserve = sorted(items, key=lambda kv: (-kv[0][0], -_score_total(kv[0]), kv[0]))
    keep = {}
    for kv in main[:width - n_reserve]:
        keep[kv[0]] = kv[1]
    for kv in reserve[:n_reserve]:
        keep[kv[0]] = kv[1]
    return keep


def _prune_working(working, cap, objective):
    """Mid-turn prune with the same money-diversity reserve as _prune."""
    working = _collapse_max_money(working)
    if len(working) <= cap:
        return working
    items = list(working.items())
    n_reserve = max(1, cap // 5)
    if objective == "money":
        main = sorted(items, key=lambda kv: (-kv[0][0], -_score_total(kv[0][:4]), kv[0]))
        reserve = sorted(items, key=lambda kv: (-_score_total(kv[0][:4]), -kv[0][0], kv[0]))
    else:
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
def beam_search(width=5000, probe_mode="zero", objective="total", verbose=False):
    """Beam search over 73 turns. Returns a report dict.

    The state is the 16-field tuple (see INITIAL_STATE). The working key
    carries the same fields plus turn-start capped flags (fa, fd).
    Cards are branched in stage 0 (before the actions): no card /
    alliance / muskets / prohibition / muskets+prohibition -- each only
    when legal on turn-start values (alliance + muskets on the same turn
    is illegal, see transition()). The T12 bribe branches in stage D
    (accept/refuse). If the beam empties before T73 (no route survives
    that far), best_total is None and the report records how far the
    beam got.
    """
    beam = {INITIAL_STATE: None}  # state -> placeholder
    parents = []  # per turn: {end_state: (parent_state, choice)}
    survivors = []
    stage_cap = max(width * 4, 1000)
    for turn in range(1, sim.NUM_TURNS + 1):
        # Stage 0: card branches. Working key carries turn-start capped
        # flags (fa, fd): legality for the whole turn depends only on
        # them, and two states with the same post-card tuple but different
        # flags have different futures, so they must stay distinct.
        working = {}
        for state in beam:
            (money, people, army, diplo, defense, tribes, alliance,
             british, prophet, muskets, prohibition, bribe_refused, ru,
             alliance_turn, muskets_turn, alliance_lost) = state
            fa = army >= 100
            fd = diplo >= 100
            # Card branch options: (alliance?, muskets?, prohibition?).
            card_options = [(False, False, False)]
            if (tribes >= 3 and people >= 50 and bribe_refused
                    and not alliance and not alliance_lost
                    and money >= sim.ALLIANCE_COST):
                card_options.append((True, False, False))
            if alliance:
                if (british and not muskets
                        and money >= sim.MUSKETS_COST and people >= 50):
                    card_options.append((False, True, False))
                if (prophet and not prohibition
                        and money >= sim.PROHIBITION_COST and people >= 55):
                    card_options.append((False, False, True))
                if (british and not muskets and prophet and not prohibition
                        and money >= sim.MUSKETS_COST + sim.PROHIBITION_COST
                        and people >= 55):
                    card_options.append((False, True, True))
            for (use_all, use_mus, use_pro) in card_options:
                m2, p2, a2, d2 = money, people, army, diplo
                al2, alt2 = alliance, alliance_turn
                mu2, mut2 = muskets, muskets_turn
                pro2 = prohibition
                if use_all:
                    m2 -= sim.ALLIANCE_COST
                    a2 += sim.ALLIANCE_ARMY
                    p2 += sim.ALLIANCE_PEOPLE
                    al2, alt2 = True, turn
                if use_mus:
                    m2 -= sim.MUSKETS_COST
                    d2 -= sim.MUSKETS_DIPLO_COST
                    a2 += sim.MUSKETS_ARMY
                    mu2, mut2 = True, turn
                if use_pro:
                    m2 -= sim.PROHIBITION_COST
                    pro2 = True
                key = (m2, p2, a2, d2, defense, tribes, al2, british,
                       prophet, mu2, pro2, bribe_refused, fa, fd, ru,
                       alt2, mut2, alliance_lost)
                if key not in working:
                    working[key] = (state, (use_all, use_mus, use_pro,
                                            None, None, None))
        # Stages A-C: one category each; value carries (parent, choice tuple).
        for ci, category in enumerate(CATEGORIES):
            leg_cache = {}
            nxt = {}
            for key, (parent, partial) in working.items():
                (m, p, a, d, defense, tribes, al, br, pr, mu, pro,
                 bref, fa, fd, ru, alt, mut, alost) = key
                cache_key = (fa, fd, pro)
                if cache_key not in leg_cache:
                    leg_cache[cache_key] = _legality(category, turn, fa, fd, pro)
                for _id, (dm, dp, da, dd, ddef), blocked, fallback in leg_cache[cache_key]:
                    if blocked and not fallback:
                        continue
                    fdm, fdp, fda, fdd, fddef = dm, dp, da, dd, ddef
                    if fallback:
                        if fa:
                            fda = 0
                        if fd:
                            fdd = 0
                    elif _id == "probe" and probe_mode == "expected":
                        fdd = 1.6
                    overflow = False
                    if not fallback:
                        if (fda > 0 and a + fda > 100) or (fdd > 0 and d + fdd > 100):
                            overflow = True
                    m2 = m + fdm
                    p2 = p + fdp + (1 if overflow else 0)
                    a2 = a + fda
                    d2 = d + fdd
                    def2 = defense + fddef
                    # Diplo flags change with the action itself (the
                    # engine sets them in step 1): tribe counts contacts,
                    # british/prophet set their flags. Without this the
                    # beam would never see tribes grow or the flags flip.
                    tribes2, br2, pr2 = tribes, br, pr
                    if category == "diplo":
                        if _id == "tribe":
                            tribes2 = tribes + 1
                        elif _id == "british":
                            br2 = True
                        elif _id == "prophet":
                            pr2 = True
                    new_partial = list(partial)
                    new_partial[ci + 3] = _id
                    new_key = (m2, p2, a2, d2, def2, tribes2, al, br2, pr2,
                               mu, pro, bref, fa, fd, ru, alt, mut, alost)
                    if new_key not in nxt:
                        nxt[new_key] = (parent, tuple(new_partial))
            working = _prune_working(nxt, stage_cap, objective)
        # Stage D: whiskey + event (+ bribe branch at T12) + failure
        # (+ rescue) + clamp -> next beam.
        new_beam = {}
        turn_parents = {}
        for key, (parent, partial) in working.items():
            (m, p, a, d, defense, tribes, al, br, pr, mu, pro,
             bref, fa, fd, ru, alt, mut, alost) = key
            use_all, use_mus, use_pro = partial[0], partial[1], partial[2]
            # -- whiskey (step 2). The ban action was chosen in stage A;
            # recover it from the partial choice.
            mm, pp, aa, dd, df = m, p, a, d, defense
            if pro:
                pp += 3
                mm -= sim.PROHIBITION_MAINTENANCE
            elif partial[3] != "ban":
                pp -= 3
                aa -= 1
            # -- event (step 3). Bribe branches at T12; the variants are
            # built AFTER the event fx lands, so they carry it.
            event = sim.EVENTS[turn - 1]
            thames_defeat = False
            m3, p3, a3, d3, df3 = mm, pp, aa, dd, df
            if event["fx"] == "tippecanoe":
                if df3 >= sim.TIPPECANOE_HOLD:
                    a3 -= 3
                    p3 -= 2
                else:
                    a3 -= 6
                    p3 -= 6
                    df3 -= 1
            elif event["fx"] == "bribe":
                pass  # branched below, on the whiskey-adjusted values
            elif event["fx"] == "detroit_eve":
                if a3 >= 45:
                    p3 += 3
                    a3 += 1
                else:
                    a3 -= 2
                    p3 -= 2
            elif event["fx"] == "meigs":
                if a3 >= 50:
                    p3 += 2
                    a3 += 1
                else:
                    a3 -= 2
                    p3 -= 2
            elif event["fx"] == "thames":
                if a3 >= sim.THAMES_ARMY or (
                        al and a3 >= sim.THAMES_ARMY_ALLIANCE):
                    a3 -= 5
                    p3 -= 3
                else:
                    thames_defeat = True
            else:
                for k2, v2 in event["fx"].items():
                    if k2 == "money":
                        m3 += v2
                    elif k2 == "people":
                        p3 += v2
                    elif k2 == "army":
                        a3 += v2
                    elif k2 == "diplo":
                        d3 += v2
            if event["fx"] == "bribe":
                bribe_variants = [("refuse", m3, p3 + 2, a3, d3, df3, True),
                                  ("accept", m3 + 8, p3 - 5, a3, d3, df3, bref)]
            else:
                bribe_variants = [("refuse", m3, p3, a3, d3, df3, bref)]
            for (bribe_c, m3, p3, a3, d3, df3, bref3) in bribe_variants:
                # Join-bonus / demands / collapse (after the event).
                a4, p4, d4 = a3, p3, d3
                al4, alost4 = al, alost
                if (al and alt and turn > alt
                        and (turn - alt) % sim.ALLIANCE_JOIN_EVERY == 0):
                    a4 += sim.ALLIANCE_JOIN_ARMY
                    p4 += sim.ALLIANCE_JOIN_PEOPLE
                if (mu and mut and turn > mut
                        and (turn - mut) % sim.MUSKETS_DEMAND_EVERY == 0):
                    d4 -= sim.MUSKETS_DEMAND_DIPLO
                if al and p4 <= sim.ALLIANCE_BREAK_PEOPLE:
                    al4, alost4 = False, True
                    a4 -= sim.ALLIANCE_BREAK_ARMY
                    p4 -= sim.ALLIANCE_BREAK_PEOPLE_HIT
                # -- failure check (step 4) + rescue (banned on T73).
                m5, p5, a5, d5, df5, ru2 = m3, p4, a4, d4, df3, ru
                if thames_defeat or m5 < 0 or p5 <= 0 or a5 < 0 or d5 < 0:
                    if not thames_defeat and (m5 < 0 or p5 <= 0) \
                            and a5 >= 0 and d5 >= 0 and not ru \
                            and turn < sim.NUM_TURNS:
                        rescued = {"money": m5, "people": p5}
                        sim.apply_rescue(rescued)
                        m5, p5 = rescued["money"], rescued["people"]
                        ru2 = True
                    else:
                        continue
                m5 = max(0, min(100, m5))
                p5 = max(0, min(100, p5))
                a5 = max(0, min(100, a5))
                d5 = max(0, min(100, d5))
                df5 = max(0, min(5, df5))
                end_state = (m5, p5, a5, d5, df5, tribes, al4, br, pr, mu,
                             pro, bref3, ru2, alt, mut, alost4)
                if end_state not in new_beam:
                    choice = {"alliance": use_all, "muskets": use_mus,
                              "prohibition": use_pro,
                              "internal": partial[3],
                              "military": partial[4],
                              "diplo": partial[5],
                              "bribe": bribe_c}
                    new_beam[end_state] = None
                    turn_parents[end_state] = (parent, choice)
        beam = _prune(new_beam, width, objective)
        parents.append({s: turn_parents[s] for s in beam})
        survivors.append(len(beam))
        if verbose:
            print("turn %d: beam %d" % (turn, len(beam)), file=sys.stderr)
        if not beam:
            break
    if not beam:
        return {"probe_mode": probe_mode, "objective": objective,
                "width": width, "best_total": None, "best_money": None,
                "best_state": None, "best_grade": None, "route": [],
                "survivors_per_turn": survivors, "final_beam_size": 0,
                "last_turn_reached": len(survivors),
                "epilogue": None, "best_no_shortfall_total": None,
                "best_no_shortfall_state": None, "t73_rating_lines": None}
    if objective == "money":
        best_state = max(beam, key=lambda s: (s[0], _score_total(s), s[1], s[5]))
    else:
        best_state = max(beam, key=lambda s: (_score_total(s), s[0], s[1], s[5]))
    route = _reconstruct(parents, best_state, probe_mode)
    # Consistency check: the replayed route must land exactly on best_state.
    if route:
        last = route[-1]
        replayed = (last["end_money"], last["end_people"], last["end_army"],
                    last["end_diplo"], last["end_defense"],
                    last["end_tribes"], last["alliance"], last["british"],
                    last["prophet"], last["muskets"], last["prohibition"],
                    last["bribe_refused"], last["rescue_used"],
                    last["alliance_turn"] or 0, last["muskets_turn"] or 0,
                    last["alliance_lost"])
        if tuple(replayed) != tuple(best_state):
            raise AssertionError(
                "beam route replay %r != best_state %r" % (replayed, best_state))
    grade = sim.grade(best_state[0], best_state[1], best_state[2], best_state[3])
    # The best final state with NO shortfall (money >= 1, the other
    # three >= 20) -- the base for the T73 rating lines, set by the same
    # 85%/70% method as level 1's lines (floor, per Patch 1 A3:
    # floor(0.85 x total) / floor(0.70 x total)). sim.grade() uses
    # these same lines (RATING_SOLID / RATING_STEADY in sim.py).
    no_shortfall = [s for s in beam
                    if s[0] >= 1 and s[1] >= 20 and s[2] >= 20 and s[3] >= 20]
    if no_shortfall:
        best_ns = max(no_shortfall,
                      key=lambda s: (_score_total(s), s[0], s[1], s[5]))
        ns_total = _score_total(best_ns)
        t73_lines = {"base_total": ns_total,
                     "solid": math.floor(0.85 * ns_total),
                     "steady": math.floor(0.70 * ns_total)}
    else:
        best_ns = None
        ns_total = None
        t73_lines = None
    # The epilogue (T73, capture by default) does not change the state;
    # report it from the best final army/diplo.
    epilogue = sim.epilogue_outcome(best_state[2], best_state[3], "capture")
    return {"probe_mode": probe_mode, "objective": objective,
            "width": width, "best_total": _score_total(best_state),
            "best_money": best_state[0],
            "best_state": list(best_state), "best_grade": grade,
            "route": route, "survivors_per_turn": survivors,
            "final_beam_size": len(beam),
            "last_turn_reached": len(survivors), "epilogue": epilogue,
            "best_no_shortfall_total": ns_total,
            "best_no_shortfall_state": (list(best_ns) if best_ns else None),
            "t73_rating_lines": t73_lines}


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
                      "choice_alliance": choice.get("alliance", False),
                      "choice_muskets": choice.get("muskets", False),
                      "choice_prohibition": choice.get("prohibition", False),
                      "internal": choice["internal"],
                      "military": choice["military"],
                      "diplo": choice["diplo"],
                      "bribe": choice.get("bribe", "refuse") if turn == sim.BRIBE_TURN else None,
                      "end_money": state[0], "end_people": state[1],
                      "end_army": state[2], "end_diplo": state[3],
                      "end_defense": state[4], "end_tribes": state[5],
                      "alliance": state[6], "british": state[7],
                      "prophet": state[8], "muskets": state[9],
                      "prohibition": state[10],
                      "bribe_refused": state[11],
                      "rescue_used": state[12],
                      "alliance_turn": state[13] or None,
                      "muskets_turn": state[14] or None,
                      "alliance_lost": state[15]})
    return route


def _cli(argv=None):
    parser = argparse.ArgumentParser(
        description="Tecumseh-level beam search for 《向美国复仇》"
    )
    parser.add_argument("--width", type=int, default=5000)
    parser.add_argument("--mode", choices=["zero", "expected"], default="zero")
    parser.add_argument("--objective", choices=["total", "money"], default="total")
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
                         objective=args.objective, verbose=args.verbose)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            json.dump(report, handle, ensure_ascii=False, indent=2)
        print("wrote %s" % args.out)
    summary = {k: report[k] for k in
               ("probe_mode", "objective", "width", "best_total",
                "best_money", "best_state", "best_grade", "epilogue",
                "best_no_shortfall_total", "best_no_shortfall_state",
                "t73_rating_lines", "final_beam_size", "last_turn_reached")}
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(_cli())
