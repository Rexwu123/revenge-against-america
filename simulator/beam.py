"""Beam search + exact max-money DP for the Tripoli level of 《向美国复仇》.

Finds the optimal 20-turn route (beam search, width >= 50000) and settles
whether a surviving route with final money >= 10 exists (exact DP + an
arithmetic bound). Reuses the exact engine in sim.py; the deterministic
transition here mirrors sim.Game.play_turn step by step, with probe collapse
handled deterministically: mode "zero" (probe never collapses) or "expected"
(probe diplo gain replaced by its expected value 1.6).

A self-check cross-validates transition() against sim.Game on random legal
routes (probe forced never to collapse) and aborts on any mismatch.

v2.1: the state carries two extra flags -- t7b (the T7 event choice B was
taken, which bans the T8 choice B) and rescue_used (the once-per-game
rescue has been spent). Both the event choices and the rescue are explored
in the search, so the reported optimum is the optimum under the v2.1 rules,
not under the old rules. On a total tie the route with more clues wins
(clues are weakly useful -- they gate the chart -- so this prefers the
T8 choice A over B, which otherwise ties the optimum).

v2.2: the rescue is banned on turn 20 in transition(), beam_search() and
exact_max_money() alike -- a T20 collapse ends the route directly.

Beam-search fix (v2.2 search, no rule change): the mid-turn working
prune used to drop genuinely different states because the working dicts
were full of money-dominated near-duplicates (same people/army/diplo/
coast/clues/flags, different money). _prune() and _prune_working() now
collapse those to the max-money member first -- exact, same as
exact_max_money() -- and the mid-turn working cap is width x 4 (was x 2).
Note: the old width-200k "optimum" 243 was itself a pruning artefact of
that search; with the fix the search finds genuine better routes (see
beam_v22fix_*.json), so 243 is a floor, not the optimum.

v2.3-149 (full game, NUM_TURNS = 149): the state carries five more
fields -- derna (0-5), prisoners (Philadelphia crew held), ottoman_left
(turns of blockade relief remaining), lure_armed (desert-lure trap
armed), trap_triggered (the trap fired at T145). The rescue ban moves to
the final turn, T149. The three cards are optional branches in stage D:
prisoner at T91 (coast >= 3), ransom accept/refuse at T95, Ottoman aid
T92-96 (turn-start money >= 15, people >= 40, prisoners held), lure
arming T92-144, Derna reinforcement T21-144. The step-0 spends (Ottoman
tribute, lure cost, Derna reinforcement) are applied in stage D, after
the actions -- exactly equivalent to the engine's step-0 order, because
they touch only money/people/Derna/flags (all additive; the chart, the
one clamped step-0 spend, stays in stage 0 in both). Ottoman eligibility
is judged on turn-start money/people, so it is carried in the working key
as ott_elig (computed at stage 0). exact_max_money() and
analytic_money_bound() stay scoped to the first 20 turns; the beam
itself runs all 149 turns and reports an empty beam if no route survives
that far.

v2.4 (rules A+B, Kurt-approved 2026-12-08): the blockade follows the
calendar (sim.blockade_fx) in transition() and in beam_search() stage D,
and the privateer action (sim.ACTIONS, unlocked T21) is filtered out of
_legality() before T21, exactly as sim.compute_category_state() filters
it out of the engine's action lists -- so transition() and sim.Game
agree, and self_check() locks that in. beam_search() also reports the
best no-shortfall final state (money >= 1, people/army/diplo >= 20) and
the T149 rating lines derived from it (round(85%) / round(70%) of its
total, the same method v2.3 used for the T20 208/172 lines); sim.grade()
itself still uses the T20 lines and is NOT changed.

v2.4-p21 (Kurt-approved 2026-12-08): the privateer unlock moves from T36
to T21 (sim.PRIVATEER_UNLOCK_TURN 36 -> 21). No other change: _legality(),
transition() and beam_search() stage D all read the constant, so they
follow the new unlock automatically.

Standard library only. Run: python3 beam.py [--width N] [--mode zero|expected]
[--objective total|money] [--max-money] [--out PATH] [--verbose]
"""

import argparse
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim

# state: (money, people, army, diplo, coast, clues, chart_used, t7b,
# rescue_used, derna, prisoners, ottoman_left, lure_armed, trap_triggered)
INITIAL_STATE = (50, 65, 35, 20, 2, 0, False, False, False, 2, False, 0, False, False)
CATEGORIES = ("internal", "military", "diplo")
MAX_EXACT_STATES = 3_000_000


# --------------------------------------------------------------------------
# Action tables: per turn, per category: list of (id, dm, dp, da, dd, dc).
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
                    fx.get("coast", 0),
                ))
            per_cat[cat] = entries
        tables[turn] = per_cat
    return tables


ACTION_TABLES = _build_action_tables()


def _legality(category, turn, fa, fd):
    """Legal entries for a category: list of (id, fx_tuple, blocked, fallback).

    fa/fd = whether army/diplo was already >= 100 at turn start (pre-chart).
    Blocked iff the action has a positive gain on a capped stat. If every
    action in the category is blocked, exactly one is the fallback: smallest
    capped loss (sum of capped positive gains), tie -> largest other-gain
    score (sum of other positive gains), tie -> first in listed order.
    """
    entries = []
    for action in ACTION_TABLES[turn][category]:
        # v2.4 rule B: the privateer is not offered before its T21 unlock
        # (v2.4-p21 moved it from T36; mirrors sim.compute_category_state
        # filtering it out of the engine's action lists); the fallback
        # tie-break order of the remaining actions is unchanged.
        if action[0] == "privateer" and turn < sim.PRIVATEER_UNLOCK_TURN:
            continue
        _id, dm, dp, da, dd, dc = action
        blocked = (da > 0 and fa) or (dd > 0 and fd)
        entries.append([_id, action[1:], blocked, False])
    if entries and all(e[2] for e in entries):
        best = None
        for idx, entry in enumerate(entries):
            _id, (_dm, _dp, da, dd, _dc) = entry[0], entry[1]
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
            key = (capped_loss, -other_gain, idx)
            if best is None or key < best[0]:
                best = (key, entry)
        best[1][3] = True
    return [(e[0], e[1], e[2], e[3]) for e in entries]


# --------------------------------------------------------------------------
# Deterministic transition (mirrors sim.Game.play_turn exactly).
# --------------------------------------------------------------------------
def transition(state, turn, choice, probe_mode="zero"):
    """Apply one turn deterministically.

    state: (money, people, army, diplo, coast, clues, chart_used, t7b,
    rescue_used, derna, prisoners, ottoman_left, lure_armed,
    trap_triggered) at turn start (clamped values). choice: {"chart": bool,
    "internal": id, "military": id, "diplo": id, "t7_event": "A"/"B",
    "t8_event": "A"/"B", "prisoner": bool, "ransom": "accept"/"refuse",
    "ottoman": bool, "lure_arm": bool, "derna_reinforce": bool,
    "epilogue": "capture"/"release"} (card choices default to decline;
    the epilogue is only read on the treaty turn). Returns the end-of-turn
    state tuple, or None if the turn ends in failure.
    probe_mode: "zero" (probe never collapses) or "expected" (probe diplo
    gain = 1.6). Mirrors sim.Game.play_turn step by step, including the
    v2.3-149 cards, Derna and treaty (the epilogue does not change the
    state, so it is not carried here -- see beam_search()).
    """
    (money, people, army, diplo, coast, clues, chart_used, t7b,
     rescue_used, derna, prisoners, ottoman_left, lure_armed,
     trap_triggered) = state
    fa = army >= 100
    fd = diplo >= 100

    # 0. chart card (clamps immediately, unlike turn actions).
    if choice.get("chart"):
        if not (coast >= 3 and clues >= 2 and not chart_used and army < 100):
            raise ValueError("chart not allowed on turn %d" % turn)
        money -= 2  # v1.6: chart costs 2 money for surveying
        if army + sim.CHART_ARMY_GAIN > 100:
            army = 100
            people = min(100, people + 1)
        else:
            army = army + sim.CHART_ARMY_GAIN
        chart_used = True

    # 0b. Ottoman aid (T92-96; prerequisites judged on turn-start money/
    # people -- the caller must have checked them, as sim.validate_choice
    # does; the payment itself is applied here, after the chart).
    if choice.get("ottoman"):
        if not (sim.OTTOMAN_WINDOW[0] <= turn <= sim.OTTOMAN_WINDOW[1]):
            raise ValueError("ottoman only on turns %d-%d" % sim.OTTOMAN_WINDOW)
        if not prisoners:
            raise ValueError("ottoman needs prisoners")
        if ottoman_left > 0:
            raise ValueError("ottoman already active")
        money -= sim.OTTOMAN_TRIBUTE
        people -= 5
        derna = min(5, derna + 2)
        ottoman_left = sim.OTTOMAN_RELIEF_TURNS

    # 0c. Desert-lure arming (T92-144).
    if choice.get("lure_arm"):
        if not (sim.LURE_ARM_TURNS[0] <= turn <= sim.LURE_ARM_TURNS[1]):
            raise ValueError("lure_arm only on turns %d-%d" % sim.LURE_ARM_TURNS)
        if not prisoners or lure_armed:
            raise ValueError("lure_arm needs prisoners and must be unarmed")
        money -= sim.LURE_COST
        lure_armed = True

    # 0d. Derna reinforcement (T21-144).
    if choice.get("derna_reinforce"):
        if not (sim.DERNA_REINFORCE_TURNS[0] <= turn
                <= sim.DERNA_REINFORCE_TURNS[1]):
            raise ValueError("derna_reinforce only on turns %d-%d"
                             % sim.DERNA_REINFORCE_TURNS)
        if derna >= 5:
            raise ValueError("derna_reinforce needs Derna defense < 5")
        money -= sim.DERNA_REINFORCE_COST
        derna = min(5, derna + 1)

    # 1. three actions, internal -> military -> diplo.
    for category in CATEGORIES:
        action_id = choice[category]
        entry = None
        for cand in _legality(category, turn, fa, fd):
            if cand[0] == action_id:
                entry = cand
                break
        if entry is None:
            raise ValueError("unknown %s action %r" % (category, action_id))
        _id, (dm, dp, da, dd, dc), blocked, fallback = entry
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
        coast += dc
        if overflow:
            people += 1  # raw, unclamped; clamped in step 5

    # 2. blockade (v2.4 rule A calendar; skipped while Ottoman relief
    # lasts), plus prisoner upkeep while prisoners are held.
    if ottoman_left == 0:
        bmoney, bpeople = sim.blockade_fx(turn)
        money += bmoney
        people += bpeople
    if prisoners:
        money -= sim.PRISONER_UPKEEP

    # 3. fixed event. The prisoner pause (T92-93, prisoners held) skips
    # the whole event fx.
    event = sim.EVENTS[turn - 1]
    paused = turn in (92, 93) and prisoners
    derna_defeat = False
    if paused:
        pass
    elif event["fx"] == "cannon":
        if coast >= 3:
            _cg = sim.cannon_good_fx(coast)  # v1.8: staged by coast tier
            people += _cg["people"]
            army += _cg["army"]
        else:
            army -= 4
            people -= 3
            coast -= 1
    elif event["fx"] == "bombard":
        if coast >= 3:
            army -= 1
            people -= 1
        else:
            army -= 3
            people -= 3
    elif event["fx"] == "philadelphia":
        # Grounding uses the POST-ACTION coast (== predicted coast at T91:
        # fort is the only coast change and the T17 cannon is long past).
        if coast >= 3:
            if choice.get("prisoner"):
                prisoners = True
        else:
            army -= 2
    elif event["fx"] == "derna":
        if derna >= sim.DERNA_HOLD:
            people += 2
        else:
            if lure_armed:
                people += 5
                army += 3
                diplo += 5
                trap_triggered = True
            elif army >= sim.DERNA_ARMY_SURVIVE:
                people -= 8
                army -= 5
            else:
                derna_defeat = True
    elif event["fx"] == "treaty":
        if prisoners:
            money += sim.RANSOM_TREATY
        if trap_triggered:
            money += sim.FAVORABLE_TREATY_MONEY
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
    # Capital threatened (Derna fell, army held the capital): Hamet
    # advances, extra -2 people per turn T146-148. Derivable from the
    # state: Derna fell iff derna < 4 after T145, and the trap did not fire.
    if turn in (146, 147, 148) and derna < 4 and not trap_triggered:
        people -= 2
    # v2.1 event choices (event layer only; base event fx above settles as
    # usual in both branches). T7 B: -3 money / +2 people, needs money >= 3
    # at event time; T8 B: no clue, banned after a T7 B.
    if turn == 7:
        if choice.get("t7_event", "A") == "B":
            if money < 3:
                raise ValueError("T7 event choice 'B' needs money >= 3")
            money -= 3
            people += 2
            t7b = True
    elif turn == 8:
        if choice.get("t8_event", "A") == "B" and t7b:
            raise ValueError("T8 event choice 'B' is not available after T7 'B'")
    if event["clue"] and not (turn == 8 and choice.get("t8_event", "A") == "B"):
        clues = min(4, clues + 1)
    # v2.3-149: first ransom offer at T95.
    if turn == sim.RANSOM_TURN and prisoners:
        if choice.get("ransom", "refuse") == "accept":
            money += sim.RANSOM_FIRST
            prisoners = False

    # 4. failure check on raw, unclamped values, in fixed order, with the
    # v2.1 once-per-game rescue intercepting a money/people collapse
    # (army/diplo collapse is not rescuable, nor is Derna defeat).
    # v2.2/v2.3-149: no rescue on the final turn (now T149) -- a
    # final-turn collapse ends the game directly.
    if derna_defeat or money < 0 or people <= 0 or army < 0 or diplo < 0:
        if not derna_defeat and (money < 0 or people <= 0) \
                and army >= 0 and diplo >= 0 \
                and not rescue_used and turn < sim.NUM_TURNS:
            rescued = {"money": money, "people": people}
            sim.apply_rescue(rescued)
            money, people = rescued["money"], rescued["people"]
            rescue_used = True
        else:
            return None

    # 5. clamp, decrement Ottoman relief.
    money = max(0, min(100, money))
    people = max(0, min(100, people))
    army = max(0, min(100, army))
    diplo = max(0, min(100, diplo))
    coast = max(0, min(5, coast))
    if ottoman_left > 0:
        ottoman_left -= 1
    return (money, people, army, diplo, coast, clues, chart_used, t7b,
            rescue_used, derna, prisoners, ottoman_left, lure_armed,
            trap_triggered)


# --------------------------------------------------------------------------
# Self-check: transition() vs sim.Game on random legal routes.
# --------------------------------------------------------------------------
class _NeverCollapseRng:
    def random(self):
        return 0.99


def self_check(trials=200, seed=12345):
    """Cross-validate transition() against the engine. Raises on mismatch.

    v2.3-149: the random choices also exercise the cards -- prisoner at
    T91 (only when the predicted coast reaches 3), ransom accept/refuse
    at T95, Ottoman aid T92-96 (only when eligible), lure arming T92-144,
    Derna reinforcement T21-144, and a random epilogue choice at T149.
    The compared state is the full 14-field tuple.
    """
    rng = random.Random(seed)
    for trial in range(trials):
        game = sim.Game(rng=_NeverCollapseRng())
        state = INITIAL_STATE
        t7b = False
        for turn in range(1, sim.NUM_TURNS + 1):
            st = game.state_for_strategy()
            choice = {"chart": False}
            for cat in CATEGORIES:
                options = [a for a in st["actions"][cat]
                           if not a["blocked"] or a["fallback"]]
                choice[cat] = rng.choice(options)["id"]
            stats = {"money": st["money"], "people": st["people"],
                     "army": st["army"], "diplo": st["diplo"],
                     "coast": st["coast"]}
            if sim.chart_allowed(stats, st["clues"], st["chart_used"]) \
                    and rng.random() < 0.5:
                choice["chart"] = True
            # v2.1 event choices, exercised at random. T7 B needs money
            # >= 3 at event time; the worst-case money delta from turn
            # start is -26 (chart -2, relief -7, fort/fleet -6, arms -7,
            # blockade -2, event -2), so turn-start money >= 29 guarantees
            # it. T8 B is only offered when T7 did not take B.
            if turn == 7:
                choice["t7_event"] = "B" if (st["money"] >= 29
                                             and rng.random() < 0.5) else "A"
                t7b = choice["t7_event"] == "B"
            elif turn == 8:
                choice["t8_event"] = "B" if (not t7b
                                             and rng.random() < 0.5) else "A"
            # v2.3-149 card choices, exercised at random (only when legal).
            if turn == sim.PHILADELPHIA_TURN:
                if sim.predicted_coast(st, choice) >= 3 \
                        and rng.random() < 0.5:
                    choice["prisoner"] = True
            if turn == sim.RANSOM_TURN and st["prisoners_held"]:
                choice["ransom"] = "accept" if rng.random() < 0.5 else "refuse"
            if (sim.OTTOMAN_WINDOW[0] <= turn <= sim.OTTOMAN_WINDOW[1]
                    and st["prisoners_held"] and not st["ottoman_taken"]
                    and st["money"] >= sim.OTTOMAN_TRIBUTE
                    and st["people"] >= sim.OTTOMAN_SUPPORT_MIN
                    and rng.random() < 0.5):
                choice["ottoman"] = True
            if (sim.LURE_ARM_TURNS[0] <= turn <= sim.LURE_ARM_TURNS[1]
                    and st["prisoners_held"] and not st["lure_armed"]
                    and rng.random() < 0.3):
                choice["lure_arm"] = True
            if (sim.DERNA_REINFORCE_TURNS[0] <= turn
                    <= sim.DERNA_REINFORCE_TURNS[1]
                    and st["derna"] < 5 and rng.random() < 0.3):
                choice["derna_reinforce"] = True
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
                   game.coast, game.clues, game.chart_used,
                   game.t7_event == "B", game.rescue_used,
                   game.derna, game.prisoners_held, game.ottoman_left,
                   game.lure_armed, game.trap_triggered)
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

    Money is weakly dominant: for fixed (people, army, diplo, coast, clues,
    chart_used, turn-start capped flags, t7b, rescue_used) a higher-money
    state can do everything a lower-money one can (same legality, same
    events, same rescue availability, same overflow behaviour) and ends
    with a total at least as high. Dropping the dominated entry therefore
    loses no optimal route. This is the same collapse exact_max_money()
    already uses -- the beam search just never had it, so the working
    dicts were full of money-dominated near-duplicates that crowded out
    genuinely different states (e.g. the T17 fort prefix, whose coast-3
    payoff only lands at stage D, after the mid-turn prune).
    Keys are (money, ...) tuples; values are carried along untouched.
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
    that burned all their money on people/army/diplo (relief scores higher
    than tax mid-turn), and they all die of money failure a few turns later.
    So for objective "total" we reserve 20% of the beam for the highest-
    money states; for objective "money" we reserve 20% for highest total.
    Money-dominated near-duplicates are collapsed first (see
    _collapse_max_money), so the ranking runs on genuinely different states.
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


def _partial_score(working_key, objective):
    # working key: (m, p, a, d, coast, clues, chart_used, fa, fd)
    if objective == "money":
        return (working_key[0], working_key[0] + working_key[1]
                + working_key[2] + working_key[3])
    return (working_key[0] + working_key[1] + working_key[2] + working_key[3],
            working_key[0])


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
def beam_search(width=50000, probe_mode="zero", objective="total", verbose=False):
    """Beam search over 149 turns. Returns a report dict (see module docstring).

    v2.3-149: the state is the 14-field tuple (see INITIAL_STATE). The
    working key carries the same fields plus turn-start capped flags
    (fa, fd) and ott_elig (Ottoman eligibility, judged on turn-start
    money/people -- see the module docstring). The step-0 spends are
    branched in stage D (see there); the prisoner/ransom choices are
    branched in stage D too (T91/T95). If the beam empties before T149
    (no route survives that far), best_total is None and the report
    records how far the beam got.
    """
    beam = {INITIAL_STATE: None}  # state -> placeholder
    parents = []  # per turn: {end_state: (parent_state, choice)}
    survivors = []
    stage_cap = max(width * 4, 1000)
    for turn in range(1, sim.NUM_TURNS + 1):
        # Stage 0: chart branch. Working key carries turn-start capped flags
        # (fa, fd): legality for the whole turn depends only on them, and two
        # states with the same post-chart tuple but different flags have
        # different futures, so they must stay distinct. It also carries
        # t7b and rescue_used (v2.1): they change the future (T8 B ban;
        # rescue availability) and must stay distinct too. v2.3-149: it
        # also carries derna, prisoners, ottoman_left, lure_armed,
        # trap_triggered (all change the future) and ott_elig (Ottoman
        # eligibility, judged on turn-start money/people).
        working = {}
        for state in beam:
            (money, people, army, diplo, coast, clues, chart_used, t7b, ru,
             derna, prisoners, ott_left, lure, trap) = state
            fa = army >= 100
            fd = diplo >= 100
            ott_elig = (sim.OTTOMAN_WINDOW[0] <= turn
                        <= sim.OTTOMAN_WINDOW[1]
                        and prisoners and ott_left == 0
                        and money >= sim.OTTOMAN_TRIBUTE
                        and people >= sim.OTTOMAN_SUPPORT_MIN)
            chart_options = [False]
            if coast >= 3 and clues >= 2 and not chart_used and army < 100:
                chart_options.append(True)
            for use_chart in chart_options:
                m2, p2, a2 = money, people, army
                cu2 = chart_used
                if use_chart:
                    m2 = money - 2  # v1.6: chart costs 2 money for surveying
                    if a2 + sim.CHART_ARMY_GAIN > 100:
                        a2 = 100
                        p2 = min(100, p2 + 1)
                    else:
                        a2 = a2 + sim.CHART_ARMY_GAIN
                    cu2 = True
                key = (m2, p2, a2, diplo, coast, clues, cu2, fa, fd, t7b, ru,
                       derna, prisoners, ott_left, lure, trap, ott_elig)
                if key not in working:
                    working[key] = (state, (use_chart, None, None, None, "A", "A"))
        # Stages A-C: one category each; value carries (parent, choice tuple).
        for ci, category in enumerate(CATEGORIES):
            leg_cache = {}
            nxt = {}
            for key, (parent, partial) in working.items():
                m, p, a, d, coast, clues, cu, fa, fd, t7b, ru = key[:11]
                derna, prisoners, ott_left, lure, trap, ott_elig = key[11:]
                cache_key = (fa, fd)
                if cache_key not in leg_cache:
                    leg_cache[cache_key] = _legality(category, turn, fa, fd)
                for _id, (dm, dp, da, dd, dc), blocked, fallback in leg_cache[cache_key]:
                    if blocked and not fallback:
                        continue
                    fdm, fdp, fda, fdd, fdc = dm, dp, da, dd, dc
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
                    c2 = coast + fdc
                    new_partial = list(partial)
                    new_partial[ci + 1] = _id
                    new_key = (m2, p2, a2, d2, c2, clues, cu, fa, fd, t7b, ru,
                               derna, prisoners, ott_left, lure, trap, ott_elig)
                    if new_key not in nxt:
                        nxt[new_key] = (parent, tuple(new_partial))
            working = _prune_working(nxt, stage_cap, objective)
        # Stage D: step-0 spends (branched) + blockade + event + failure
        # (+ v2.1 rescue) + clamp -> next beam. T7/T8 branch on the event
        # choice (see transition()). The step-0 spends (Ottoman tribute,
        # lure cost, Derna reinforcement) are branched HERE, after the
        # actions, instead of in stage 0: they touch only money/people/
        # Derna/flags (all additive; the chart, the one clamped step-0
        # spend, stays in stage 0), so the end-of-turn state is identical
        # to the engine's step-0 order -- and branching them here keeps
        # the stage A-C expansion from multiplying by 8. Ottoman
        # eligibility was fixed at stage 0 (ott_elig, turn-start money/
        # people), so the branch is only offered to states that could
        # actually take it.
        new_beam = {}
        turn_parents = {}
        for key, (parent, partial) in working.items():
            (m, p, a, d, coast, clues, cu, fa, fd, t7b, ru,
             derna, prisoners, ott_left, lure, trap, ott_elig) = key
            # -- step-0 spend branches (engine order: ottoman, lure, derna).
            # Each variant: (money, people, derna, ott_left, lure_armed,
            # ottoman?, lure?, derna_reinforce?).
            spend_variants = [(m, p, derna, ott_left, lure, False, False, False)]
            if ott_elig:
                spend_variants.append(
                    (m - sim.OTTOMAN_TRIBUTE, p - 5, min(5, derna + 2),
                     sim.OTTOMAN_RELIEF_TURNS, lure, True, False, False))
            lure_variants = []
            for v in spend_variants:
                lure_variants.append(v)
                if (sim.LURE_ARM_TURNS[0] <= turn <= sim.LURE_ARM_TURNS[1]
                        and prisoners and not v[4]):
                    lure_variants.append((v[0] - sim.LURE_COST, v[1], v[2],
                                          v[3], True, v[5], True, v[7]))
            derna_variants = []
            for v in lure_variants:
                derna_variants.append(v)
                if (sim.DERNA_REINFORCE_TURNS[0] <= turn
                        <= sim.DERNA_REINFORCE_TURNS[1] and v[2] < 5):
                    derna_variants.append(
                        (v[0] - sim.DERNA_REINFORCE_COST, v[1],
                         min(5, v[2] + 1), v[3], v[4], v[5], v[6], True))
            for (m2, p2, derna2, ott2, lure2,
                 ott_c, lure_c, der_c) in derna_variants:
                # -- blockade (v2.4 rule A calendar; skipped while Ottoman
                # relief lasts) + prisoner upkeep.
                mm, pp, aa, dd, cc = m2, p2, a, d, coast
                if ott2 == 0:
                    _bm, _bp = sim.blockade_fx(turn)
                    mm += _bm
                    pp += _bp
                if prisoners:
                    mm -= sim.PRISONER_UPKEEP
                # -- event (step 3). Each variant: (money, people, army,
                # diplo, coast, prisoners, trap, derna_defeat, prisoner?,
                # ransom?).
                event = sim.EVENTS[turn - 1]
                paused = turn in (92, 93) and prisoners
                ev_variants = []
                if paused:
                    ev_variants.append((mm, pp, aa, dd, cc, prisoners, trap,
                                        False, False, "refuse"))
                elif event["fx"] == "cannon":
                    if cc >= 3:
                        _cg = sim.cannon_good_fx(cc)
                        ev_variants.append((mm, pp + _cg["people"],
                                            aa + _cg["army"], dd, cc,
                                            prisoners, trap, False, False,
                                            "refuse"))
                    else:
                        ev_variants.append((mm, pp - 3, aa - 4, dd, cc - 1,
                                            prisoners, trap, False, False,
                                            "refuse"))
                elif event["fx"] == "bombard":
                    if cc >= 3:
                        ev_variants.append((mm, pp - 1, aa - 1, dd, cc,
                                            prisoners, trap, False, False,
                                            "refuse"))
                    else:
                        ev_variants.append((mm, pp - 3, aa - 3, dd, cc,
                                            prisoners, trap, False, False,
                                            "refuse"))
                elif event["fx"] == "philadelphia":
                    if cc >= 3:
                        # Optional card: take the prisoners or decline.
                        ev_variants.append((mm, pp, aa, dd, cc, True, trap,
                                            False, True, "refuse"))
                        ev_variants.append((mm, pp, aa, dd, cc, False, trap,
                                            False, False, "refuse"))
                    else:
                        ev_variants.append((mm, pp, aa - 2, dd, cc,
                                            prisoners, trap, False, False,
                                            "refuse"))
                elif event["fx"] == "derna":
                    if derna2 >= sim.DERNA_HOLD:
                        ev_variants.append((mm, pp + 2, aa, dd, cc,
                                            prisoners, trap, False, False,
                                            "refuse"))
                    elif lure2:
                        ev_variants.append((mm, pp + 5, aa + 3, dd + 5, cc,
                                            prisoners, True, False, False,
                                            "refuse"))
                    elif aa >= sim.DERNA_ARMY_SURVIVE:
                        ev_variants.append((mm, pp - 8, aa - 5, dd, cc,
                                            prisoners, trap, False, False,
                                            "refuse"))
                    else:
                        ev_variants.append((mm, pp, aa, dd, cc, prisoners,
                                            trap, True, False, "refuse"))
                elif event["fx"] == "treaty":
                    mm_t = mm
                    if prisoners:
                        mm_t += sim.RANSOM_TREATY
                    if trap:
                        mm_t += sim.FAVORABLE_TREATY_MONEY
                    ev_variants.append((mm_t, pp, aa, dd, cc, prisoners,
                                        trap, False, False, "refuse"))
                else:
                    m3, p3, a3, d3 = mm, pp, aa, dd
                    for k2, v2 in event["fx"].items():
                        if k2 == "money":
                            m3 += v2
                        elif k2 == "people":
                            p3 += v2
                        elif k2 == "army":
                            a3 += v2
                        elif k2 == "diplo":
                            d3 += v2
                    ev_variants.append((m3, p3, a3, d3, cc, prisoners, trap,
                                        False, False, "refuse"))
                for ev in ev_variants:
                    (m3, p3, a3, d3, cc3, pris3, trap3, derna_defeat,
                     pris_c, rans_c) = ev
                    # Capital threatened (Derna fell, army held the
                    # capital): Hamet advances, extra -2 people T146-148.
                    # Derivable: Derna fell iff derna < 4 after T145 and
                    # the trap did not fire.
                    if turn in (146, 147, 148) and derna2 < 4 and not trap3:
                        p3 -= 2
                    # v2.3-149: first ransom offer at T95 (branch).
                    rans_variants = [(m3, p3, pris3, rans_c)]
                    if turn == sim.RANSOM_TURN and pris3:
                        rans_variants.append((m3 + sim.RANSOM_FIRST, p3,
                                              False, "accept"))
                    for (m4, p4, pris4, rans4) in rans_variants:
                        # v2.1 event-choice branches: (event_choice, money,
                        # people, clues, t7b). Base event fx above settles
                        # as usual in both.
                        branches = []
                        if turn == 7:
                            branches.append(("A", m4, p4, clues, t7b))
                            if m4 >= 3:  # B needs money >= 3 at event time
                                branches.append(("B", m4 - 3, p4 + 2, clues, True))
                        elif turn == 8:
                            branches.append(("A", m4, p4,
                                             min(4, clues + 1) if event["clue"] else clues,
                                             t7b))
                            if not t7b:
                                branches.append(("B", m4, p4, clues, t7b))
                        else:
                            branches.append(("A", m4, p4,
                                             min(4, clues + 1) if event["clue"] else clues,
                                             t7b))
                        for ev_choice, m5, p5, clues2, t7b2 in branches:
                            a5, d5, coast5, ru2 = a3, d3, cc3, ru
                            ott5 = ott2
                            if derna_defeat or m5 < 0 or p5 <= 0 \
                                    or a5 < 0 or d5 < 0:
                                if not derna_defeat \
                                        and (m5 < 0 or p5 <= 0) \
                                        and a5 >= 0 and d5 >= 0 and not ru \
                                        and turn < sim.NUM_TURNS:  # v2.2/v2.3-149: no rescue on T149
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
                            coast5 = max(0, min(5, coast5))
                            if ott5 > 0:
                                ott5 -= 1
                            end_state = (m5, p5, a5, d5, coast5, clues2, cu,
                                         t7b2, ru2, derna2, pris4, ott5,
                                         lure2, trap3)
                            if end_state not in new_beam:
                                choice = {"chart": partial[0], "internal": partial[1],
                                          "military": partial[2], "diplo": partial[3],
                                          "t7_event": ev_choice if turn == 7 else "A",
                                          "t8_event": ev_choice if turn == 8 else "A",
                                          "ottoman": ott_c, "lure_arm": lure_c,
                                          "derna_reinforce": der_c,
                                          # NB: the ransom decision is rans4
                                          # (the rans_variants loop variable),
                                          # NOT rans_c (the ev-variant default,
                                          # always "refuse"): recording rans_c
                                          # here made the replay refuse a
                                          # ransom the beam had accepted
                                          # (+10 money, prisoners released).
                                          "prisoner": pris_c, "ransom": rans4}
                                new_beam[end_state] = None
                                turn_parents[end_state] = (parent, choice)
        beam = _prune(new_beam, width, objective)
        # Rebuild parents for pruned beam only.
        parents.append({s: turn_parents[s] for s in beam})
        survivors.append(len(beam))
        if verbose:
            print(f"turn {turn}: beam {len(beam)}", file=sys.stderr)
        if not beam:
            break
    if not beam:
        return {"probe_mode": probe_mode, "objective": objective,
                "width": width, "best_total": None, "best_money": None,
                "best_state": None, "best_grade": None, "route": [],
                "survivors_per_turn": survivors, "final_beam_size": 0,
                "last_turn_reached": len(survivors),
                "epilogue": None, "best_no_shortfall_total": None,
                "best_no_shortfall_state": None, "t149_rating_lines": None}
    if objective == "money":
        best_state = max(beam, key=lambda s: (s[0], _score_total(s), s[1], s[5]))
    else:
        # v2.1: clues break total ties (clues are weakly useful -- they gate
        # the chart -- so the T8 choice A beats B, which otherwise ties).
        best_state = max(beam, key=lambda s: (_score_total(s), s[0], s[1], s[5]))
    route = _reconstruct(parents, best_state, probe_mode)
    # Consistency check: the replayed route must land exactly on best_state
    # (stage D and transition() must agree, including rescue/event choices).
    if route:
        last = route[-1]
        replayed = (last["end_money"], last["end_people"], last["end_army"],
                    last["end_diplo"], last["end_coast"], last["end_clues"],
                    last["chart_used"], route[6]["t7_event"] == "B",
                    last["rescue_used"], last["end_derna"],
                    last["prisoners_held"], last["ottoman_left"],
                    last["lure_armed"], last["trap_triggered"])
        if tuple(replayed) != tuple(best_state):
            raise AssertionError(
                "beam route replay %r != best_state %r" % (replayed, best_state))
    grade = sim.grade(best_state[0], best_state[1], best_state[2], best_state[3])
    # v2.4: the best final state with NO shortfall (money >= 1, the other
    # three >= 20) -- the base for the T149 rating lines, set by the same
    # 85%/70% method as the T20 208/172 lines (round-half-even via Python
    # round(): 245 -> 208/172). sim.grade() above still uses the T20
    # lines; the T149 lines below are a proposal, not wired into grade().
    no_shortfall = [s for s in beam
                    if s[0] >= 1 and s[1] >= 20 and s[2] >= 20 and s[3] >= 20]
    if no_shortfall:
        best_ns = max(no_shortfall,
                      key=lambda s: (_score_total(s), s[0], s[1], s[5]))
        ns_total = _score_total(best_ns)
        t149_lines = {"base_total": ns_total,
                      "solid": round(0.85 * ns_total),
                      "steady": round(0.70 * ns_total)}
    else:
        best_ns = None
        ns_total = None
        t149_lines = None
    # The epilogue (T149, capture by default) does not change the state;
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
            "t149_rating_lines": t149_lines}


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
        route.append({"turn": turn, "chart": choice["chart"],
                      "internal": choice["internal"],
                      "military": choice["military"],
                      "diplo": choice["diplo"],
                      "t7_event": choice.get("t7_event", "A") if turn == 7 else None,
                      "t8_event": choice.get("t8_event", "A") if turn == 8 else None,
                      "ottoman": choice.get("ottoman", False),
                      "lure_arm": choice.get("lure_arm", False),
                      "derna_reinforce": choice.get("derna_reinforce", False),
                      "prisoner": choice.get("prisoner", False),
                      "ransom": choice.get("ransom", "refuse"),
                      "end_money": state[0], "end_people": state[1],
                      "end_army": state[2], "end_diplo": state[3],
                      "end_coast": state[4], "end_clues": state[5],
                      "chart_used": state[6], "rescue_used": state[8],
                      "end_derna": state[9], "prisoners_held": state[10],
                      "ottoman_left": state[11], "lure_armed": state[12],
                      "trap_triggered": state[13]})
    return route


# --------------------------------------------------------------------------
# Exact max-money DP.
# --------------------------------------------------------------------------
def analytic_money_bound():
    """Arithmetic upper bound on final money, ignoring survival -- for the
    FIRST 20 TURNS (v2.3-149: the bound is a statement about the opening
    economy, not the 149-turn game).

    NOTE: the bound is 40, NOT < 10, so it does NOT by itself prove that no
    surviving route ends with money >= 10. Survival (mainly people) forces
    costly deviations; exact_max_money() settles the question.
    """
    internal_max = 7 * 9 + 5 * 7 + 8 * 6  # tax T1-7, tax T8-12, levy T13-20
    components = {
        "start_money": 50,
        "internal_max": internal_max,
        "military_cheapest_stock_x20": -80,
        "diplo_cheapest_probe_x20": -40,
        "blockade_x18": -36,
        "events_net_money": 0,
    }
    bound = 50 + internal_max - 80 - 40 - 36 + 0
    return {"bound": bound, "components": components}


def exact_max_money(verbose=False):
    """Exact DP for max final money over surviving routes (probe: zero mode).

    v2.3-149: scoped to the FIRST 20 TURNS only. The DP state key cannot
    represent the cards or Derna (they do not exist before T21: the first
    card turn is T91 and Derna reinforcement starts T21), so a 149-turn
    exact DP would be wrong, not just slow. The 20-turn result (max money
    6, when it converges) is still the right statement about the opening:
    it caps the money any route can carry into the long game. (The v2.4
    A+B rules change what happens after T20, so the 149-turn question is
    settled by the beam, not by this DP.) The rescue
    is banned on the DP horizon's final turn (turn 20), as the old rule
    had it -- the ban does not affect the maximum (a rescued route ends
    with money 0).

    Key insight: for fixed (people, army, diplo, coast, clues, chart_used,
    t7b, rescue_used) only the max-money state can matter -- money affects
    nothing else except the money<0 failure check (higher is weakly better)
    and the final total. Blocked/overflow/chart/event logic depends only on
    the other components (plus turn-start capped flags, carried through the
    turn). The v2.1 rescue is folded into stage D: a money/people collapse
    with the rescue unspent continues from the rescued state instead of
    being dropped. Returns {"exact": bool, "max_money": int|None,
    "route": [...], "states_per_turn": [...]}.
    """
    horizon = min(sim.NUM_TURNS, 20)
    # dp: end-of-turn key (p, a, d, coast, clues, cu, t7b, ru) ->
    # (money, prev_key, choice)
    dp = {(65, 35, 20, 2, 0, False, False, False): (50, None, None)}
    backpointers = []
    states_per_turn = []
    for turn in range(1, horizon + 1):
        # Working dict: key (p, a, d, coast, clues, cu, fa, fd, t7b, ru) ->
        # (money, prev_key, partial_choice_tuple).
        working = {}
        for (p, a, d, coast, clues, cu, t7b, ru), (money, _prev, _ch) in dp.items():
            fa = a >= 100
            fd = d >= 100
            chart_options = [False]
            if coast >= 3 and clues >= 2 and not cu and a < 100:
                chart_options.append(True)
            for use_chart in chart_options:
                p2, a2, cu2 = p, a, cu
                m_chart = money - 2 if use_chart else money  # v1.6 chart cost
                if use_chart:
                    if a2 + sim.CHART_ARMY_GAIN > 100:
                        a2 = 100
                        p2 = min(100, p2 + 1)
                    else:
                        a2 = a2 + sim.CHART_ARMY_GAIN
                    cu2 = True
                key = (p2, a2, d, coast, clues, cu2, fa, fd, t7b, ru)
                prev_key = (p, a, d, coast, clues, cu, t7b, ru)
                val = (m_chart, prev_key, (use_chart, None, None, None, "A", "A"))
                if key not in working or money > working[key][0]:
                    working[key] = val
        for ci, category in enumerate(CATEGORIES):
            leg_cache = {}
            nxt = {}
            for key, (money, prev_key, partial) in working.items():
                p, a, d, coast, clues, cu, fa, fd, t7b, ru = key
                cache_key = (fa, fd)
                if cache_key not in leg_cache:
                    leg_cache[cache_key] = _legality(category, turn, fa, fd)
                for _id, (dm, dp, da, dd, dc), blocked, fallback in leg_cache[cache_key]:
                    if blocked and not fallback:
                        continue
                    fdm, fdp, fda, fdd, fdc = dm, dp, da, dd, dc
                    if fallback:
                        if fa:
                            fda = 0
                        if fd:
                            fdd = 0
                    overflow = False
                    if not fallback:
                        if (fda > 0 and a + fda > 100) or (fdd > 0 and d + fdd > 100):
                            overflow = True
                    m2 = money + fdm
                    p2 = p + fdp + (1 if overflow else 0)
                    a2 = a + fda
                    d2 = d + fdd
                    c2 = coast + fdc
                    new_partial = list(partial)
                    new_partial[ci + 1] = _id
                    new_key = (p2, a2, d2, c2, clues, cu, fa, fd, t7b, ru)
                    val = (m2, prev_key, tuple(new_partial))
                    if new_key not in nxt or m2 > nxt[new_key][0]:
                        nxt[new_key] = val
            working = nxt
            if len(working) > MAX_EXACT_STATES:
                return {"exact": False, "max_money": None, "route": None,
                        "states_per_turn": states_per_turn,
                        "note": "exact DP exceeded %d states on turn %d; "
                                "use beam fallback instead" % (MAX_EXACT_STATES, turn)}
        new_dp = {}
        turn_bp = {}
        for key, (money, prev_key, partial) in working.items():
            p, a, d, coast, clues, cu, fa, fd, t7b, ru = key
            m = money
            if turn >= 3:
                m -= 2
                p -= 1
            event = sim.EVENTS[turn - 1]
            if event["fx"] == "cannon":
                if coast >= 3:
                    _cg = sim.cannon_good_fx(coast)  # v1.8: staged by coast tier
                    p += _cg["people"]
                    a += _cg["army"]
                else:
                    a -= 4
                    p -= 3
                    coast -= 1
            else:
                for k2, v2 in event["fx"].items():
                    if k2 == "money":
                        m += v2
                    elif k2 == "people":
                        p += v2
                    elif k2 == "army":
                        a += v2
                    elif k2 == "diplo":
                        d += v2
            # v2.1 event-choice branches: (event_choice, money, people,
            # clues, t7b). Base event fx above settles as usual in both.
            branches = []
            if turn == 7:
                branches.append(("A", m, p, clues, t7b))
                if m >= 3:  # B needs money >= 3 at event time
                    branches.append(("B", m - 3, p + 2, clues, True))
            elif turn == 8:
                branches.append(("A", m, p,
                                 min(4, clues + 1) if event["clue"] else clues,
                                 t7b))
                if not t7b:
                    branches.append(("B", m, p, clues, t7b))
            else:
                branches.append(("A", m, p,
                                 min(4, clues + 1) if event["clue"] else clues,
                                 t7b))
            for ev_choice, m2, p2, clues2, t7b2 in branches:
                a2, d2, coast2, ru2 = a, d, coast, ru
                if m2 < 0 or p2 <= 0 or a2 < 0 or d2 < 0:
                    if (m2 < 0 or p2 <= 0) and a2 >= 0 and d2 >= 0 and not ru \
                            and turn < horizon:  # no rescue on the horizon's final turn
                        rescued = {"money": m2, "people": p2}
                        sim.apply_rescue(rescued)
                        m2, p2 = rescued["money"], rescued["people"]
                        ru2 = True
                    else:
                        continue
                m2 = max(0, min(100, m2))
                p2 = max(0, min(100, p2))
                a2 = max(0, min(100, a2))
                d2 = max(0, min(100, d2))
                coast2 = max(0, min(5, coast2))
                end_key = (p2, a2, d2, coast2, clues2, cu, t7b2, ru2)
                if end_key not in new_dp or m2 > new_dp[end_key][0]:
                    choice = {"chart": partial[0], "internal": partial[1],
                              "military": partial[2], "diplo": partial[3],
                              "t7_event": ev_choice if turn == 7 else "A",
                              "t8_event": ev_choice if turn == 8 else "A"}
                    new_dp[end_key] = (m2, prev_key, choice)
                    turn_bp[end_key] = (prev_key, choice)
        dp = new_dp
        backpointers.append(turn_bp)
        states_per_turn.append(len(dp))
        if verbose:
            print(f"exact turn {turn}: states {len(dp)}", file=sys.stderr)
        if not dp:
            break
    if not dp:
        return {"exact": True, "max_money": None, "route": [],
                "states_per_turn": states_per_turn}
    # v2.1: clues break money ties (clues are weakly useful -- they gate
    # the chart -- so the T8 choice A beats B, which otherwise ties).
    best_key = max(dp, key=lambda k: (dp[k][0], k[4]))
    max_money = dp[best_key][0]
    # Reconstruct choices, then replay for per-turn end states.
    choices = []
    key = best_key
    for turn in range(len(backpointers), 0, -1):
        prev_key, choice = backpointers[turn - 1][key]
        choices.append(choice)
        key = prev_key
    choices.reverse()
    route = []
    state = INITIAL_STATE
    for i, choice in enumerate(choices):
        state = transition(state, i + 1, choice, "zero")
        route.append({"turn": i + 1, "chart": choice["chart"],
                      "internal": choice["internal"],
                      "military": choice["military"],
                      "diplo": choice["diplo"],
                      "t7_event": choice.get("t7_event", "A") if i + 1 == 7 else None,
                      "t8_event": choice.get("t8_event", "A") if i + 1 == 8 else None,
                      "end_money": state[0], "end_people": state[1],
                      "end_army": state[2], "end_diplo": state[3],
                      "end_coast": state[4], "end_clues": state[5],
                      "chart_used": state[6], "rescue_used": state[8]})
    # Consistency check: the replayed route must land exactly on best_key
    # with max_money (stage D and transition() must agree).
    if route:
        last = route[-1]
        replayed_key = (last["end_people"], last["end_army"],
                        last["end_diplo"], last["end_coast"],
                        last["end_clues"], last["chart_used"],
                        route[6]["t7_event"] == "B", last["rescue_used"])
        if replayed_key != best_key or last["end_money"] != max_money:
            raise AssertionError(
                "exact DP route replay %r/%r != best %r/%r"
                % (replayed_key, last["end_money"], best_key, max_money))
    return {"exact": True, "max_money": max_money, "route": route,
            "states_per_turn": states_per_turn}


# --------------------------------------------------------------------------
# JSON helpers / CLI.
# --------------------------------------------------------------------------
def _clean(obj):
    if isinstance(obj, float):
        return round(obj, 4)
    if isinstance(obj, dict):
        return {k: _clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_clean(v) for v in obj]
    return obj


def _cli(argv=None):
    parser = argparse.ArgumentParser(
        description="Beam search for the Tripoli level of 《向美国复仇》")
    parser.add_argument("--width", type=int, default=50000)
    parser.add_argument("--mode", choices=["zero", "expected"], default="zero")
    parser.add_argument("--objective", choices=["total", "money"], default="total")
    parser.add_argument("--max-money", action="store_true")
    parser.add_argument("--out", default=None)
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args(argv)

    self_check()
    bound = analytic_money_bound()
    if args.max_money:
        proof = exact_max_money(verbose=args.verbose)
        report = {"analytic_bound": bound, "max_money_proof": proof}
        if proof.get("exact") and proof.get("max_money") is not None:
            report["max_money_proof"]["money_ge_10_surviving_route_exists"] = \
                proof["max_money"] >= 10
        else:
            report["max_money_proof"]["money_ge_10_surviving_route_exists"] = None
    else:
        result = beam_search(width=args.width, probe_mode=args.mode,
                             objective=args.objective, verbose=args.verbose)
        proof = exact_max_money(verbose=args.verbose)
        proof["money_ge_10_surviving_route_exists"] = \
            (proof["max_money"] >= 10) if (proof.get("exact")
                                           and proof.get("max_money") is not None) else None
        report = dict(result)
        report["analytic_bound"] = bound
        report["max_money_proof"] = proof
    text = json.dumps(_clean(report), ensure_ascii=False, indent=2)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(text + "\n")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(_cli())
