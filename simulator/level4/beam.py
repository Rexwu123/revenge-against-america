"""Beam search for the Algeria level of 《向美国复仇》.

Finds the optimal 63-turn route (beam search, width >= 5000). Reuses the
exact engine in sim.py; the deterministic transition here mirrors
sim.Game.play_turn step by step, with randomness resolved in "zero"
mode: every rng draw returns 0.99, i.e. patrol is never ambushed,
negotiation never collapses, no shock fires, and the flagship
扩编 (70% on turn % 4 == 0) never triggers -- the same convention as
level 2's _NeverCollapseRng. Mode "expected" is not supported: level 4
has no probe-like action with an expected-value replacement.

Cards are branched in stage 0 (before the actions), in sim.run_game
order (flagship -> alliance -> hide_port); each card may be taken or
skipped when legal on turn-start state, so flagship + alliance on the
same turn is legal when the alliance prerequisites hold after the
flagship effects -- exactly as sim.play_card's sequential loop allows.
The T7 ultimatum is always refused in the beam (accept = immediate
loss).

The state carries 17 fields -- (money, people, army, diplo, fort,
flagship_safe, fort_repaired, refused_ultimatum, flagship_lost,
contacts, hide_prep, appease_count, us_pause, flagship, alliance,
hide_port, rescue_used). contacts / hide_prep / appease_count are
capped at 2 / 3 / 3: beyond those values no check in the engine can
tell the difference (alliance needs contacts >= 2, hide needs
hide_prep >= 3, the T21 deposition needs appease_count >= 3).

beam_search() also reports the best no-shortfall final state (money >= 1,
the other three >= 20) and the T63 rating lines derived from it
(floor(85%) / floor(70%) of its total, per Patch 1 A3); sim.grade()
uses these same lines (RATING_SOLID / RATING_STEADY in sim.py).

Standard library only. Run: python3 beam.py [--width N] [--mode zero]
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

# state: (money, people, army, diplo, fort, flagship_safe,
# fort_repaired, refused_ultimatum, flagship_lost, contacts, hide_prep,
# appease_count, us_pause, flagship, alliance, hide_port, rescue_used)
INITIAL_STATE = (55, 50, 45, 20, 2, False, False, False, False, 0, 0, 0,
                 0, False, False, False, False)
CATEGORIES = ("internal", "military", "diplo")
CARDS = ("flagship", "alliance", "hide_port")


def _fx(action_id, turn, flagship):
    """Effective fx as a 4-tuple, mirroring sim.effective_fx when it
    exists (turn-varying windows + the flagship privateer_tax cut);
    falls back to the base table on the pre-change simulator, with
    the inline privateer_tax rule replicated (flagship in port halves
    privateer income: +6 -> +3)."""
    if hasattr(sim, "effective_fx"):
        fx = sim.effective_fx(action_id, turn, flagship)
        if isinstance(fx, dict):
            return (fx.get("money", 0), fx.get("people", 0),
                    fx.get("army", 0), fx.get("diplo", 0))
        return tuple(fx)
    fx = list(sim.ACTION_BY_ID[action_id]["fx"])
    if action_id == "privateer_tax" and flagship:
        fx[0] = 3
    return tuple(fx)


def _unlocked(action_id, turn):
    """Turn-gated actions; falls back to always-unlocked on the
    pre-change simulator (no action_unlocked yet)."""
    if hasattr(sim, "action_unlocked"):
        return sim.action_unlocked(action_id, turn)
    return True


def _build_action_tables():
    tables = {}
    for turn in range(1, sim.NUM_TURNS + 1):
        per_cat = {}
        for cat in CATEGORIES:
            entries = []
            for action in sim.ACTIONS[cat]:
                if not _unlocked(action["id"], turn):
                    continue
                # fx depends on the flagship flag (privateer_tax cut);
                # both variants are precomputed, keyed by flagship.
                entries.append((action["id"], _fx(action["id"], turn, False),
                                _fx(action["id"], turn, True)))
            per_cat[cat] = entries
        tables[turn] = per_cat
    return tables


ACTION_TABLES = _build_action_tables()


def _card_ready(state, turn, card, m, p, a, fort, flagship):
    """Mirror sim.Game.card_ready on turn-start (pre-card) values,
    with the money/people/army values as updated by earlier stage-0
    card plays this turn."""
    if card == "flagship":
        return (not flagship) and state[5] and state[6] and a >= 40 \
            and state[7]
    if card == "alliance":
        return flagship and state[9] >= 2 and m >= 30 and p >= 50
    if card == "hide_port":
        return flagship and state[10] >= 3 and fort <= 3 and turn <= 51
    return False


def _card_options(state, turn):
    """All stage-0 card combinations, in sim.run_game order
    (flagship -> alliance -> hide_port), each card taken or skipped
    when legal. Returns a list of (flagship, alliance, hide_port,
    money, people, army, diplo, us_pause) after the plays."""
    (money, people, army, diplo, fort) = state[0], state[1], state[2], \
        state[3], state[4]
    flagship, alliance, hide_port = state[13], state[14], state[15]
    us_pause = state[12]

    def expand(idx, m, p, a, d, fl, al, hi, up):
        if idx == 3:
            return [(fl, al, hi, m, p, a, d, up)]
        card = CARDS[idx]
        out = []
        # skip
        out += expand(idx + 1, m, p, a, d, fl, al, hi, up)
        # take, if legal on the values as updated so far
        ready = False
        if card == "flagship":
            ready = (not fl) and state[5] and state[6] and a >= 40 \
                and state[7]
        elif card == "alliance":
            ready = fl and state[9] >= 2 and m >= 30 and p >= 50
        elif card == "hide_port":
            ready = fl and state[10] >= 3 and fort <= 3 and turn <= 51
        if ready:
            m2, p2, a2, d2, up2 = m, p, a, d, up
            if card == "flagship":
                up2 = 2
                m2, p2, a2 = m2 + 3, p2 + 5, a2 + 8
                fl2, al2, hi2 = True, al, hi
            elif card == "alliance":
                m2, a2, d2 = m2 - 15, a2 + 25, d2 + 3
                fl2, al2, hi2 = fl, True, hi
            else:
                m2, p2, a2 = m2 - 2, p2 - 4, a2 + 5
                fl2, al2, hi2 = fl, al, True
            m2 = min(100, m2)
            p2 = min(100, p2)
            a2 = min(100, a2)
            d2 = min(100, d2)
            out += expand(idx + 1, m2, p2, a2, d2, fl2, al2, hi2, up2)
        return out

    return expand(0, money, people, army, diplo,
                  flagship, alliance, hide_port, us_pause)


# --------------------------------------------------------------------------
# Deterministic transition (mirrors sim.Game.play_turn exactly, zero mode).
# --------------------------------------------------------------------------
def transition(state, turn, choice, probe_mode="zero"):
    """Apply one turn deterministically.

    state: the 17-field tuple at turn start (clamped values). choice:
    {"internal": id, "military": id, "diplo": id, "flagship": bool,
    "alliance": bool, "hide_port": bool} (card choices default to
    decline). Returns the end-of-turn state tuple, or None if the turn
    ends in failure. probe_mode "zero" only: every rng draw returns
    0.99 (no ambush, no collapse, no shock, no flagship扩编).
    """
    if probe_mode != "zero":
        raise ValueError("level 4 beam only supports zero mode")
    (money, people, army, diplo, fort, flagship_safe, fort_repaired,
     refused_ultimatum, flagship_lost, contacts, hide_prep,
     appease_count, us_pause, flagship, alliance, hide_port,
     rescue_used) = state

    # 0. card plays (stage 0, sim.run_game order). The choice flags
    # record the HOLDING after stage 0 (as the beam stores them), so
    # a flag that is already held is a no-op -- only play when the
    # card is not yet held.
    use_fl = bool(choice.get("flagship"))
    use_al = bool(choice.get("alliance"))
    use_hi = bool(choice.get("hide_port"))
    if use_fl and not flagship:
        if not _card_ready(state, turn, "flagship", money, people, army,
                           fort, flagship):
            raise ValueError("flagship not allowed on turn %d" % turn)
        us_pause = 2
        money = min(100, money + 3)
        people = min(100, people + 5)
        army = min(100, army + 8)
        flagship = True
    if use_al and not alliance:
        if not _card_ready(state, turn, "alliance", money, people, army,
                           fort, flagship):
            raise ValueError("alliance not allowed on turn %d" % turn)
        money -= 15
        army = min(100, army + 25)
        diplo = min(100, diplo + 3)
        alliance = True
    if use_hi and not hide_port:
        if not _card_ready(state, turn, "hide_port", money, people, army,
                           fort, flagship):
            raise ValueError("hide_port not allowed on turn %d" % turn)
        money -= 2
        people -= 4
        army = min(100, army + 5)
        hide_port = True

    # 1. three actions, internal -> military -> diplo.
    for category in CATEGORIES:
        action_id = choice[category]
        entry = None
        for cand in ACTION_TABLES[turn][category]:
            if cand[0] == action_id:
                entry = cand
                break
        if entry is None:
            raise ValueError("unknown %s action %r on turn %d"
                             % (category, action_id, turn))
        dm, dp, da, dd = entry[2] if flagship else entry[1]
        money += dm
        people += dp
        army += da
        diplo += dd
        if action_id == "repair_fort":
            fort_repaired = True
            fort = min(5, fort + 1)
        elif action_id == "keep_flagship":
            flagship_safe = True
        elif action_id == "hide_ships":
            hide_prep = min(3, hide_prep + 1)
        elif action_id == "contact":
            contacts = min(2, contacts + 1)
        elif action_id == "appease":
            appease_count = min(3, appease_count + 1)
        elif action_id == "patrol":
            if flagship:
                money += 2  # zero mode: never ambushed; flagship loot

    # 2. card periodic effects (zero mode: flagship扩编 never triggers).
    if alliance and turn % 6 == 0:
        money -= 1
        army += 2

    # 3. US pause decrement.
    if us_pause > 0:
        us_pause -= 1

    # 4. upkeep.
    u = sim.upkeep(turn)
    money += u[0]
    people += u[1]
    army += u[2]
    diplo += u[3]

    # 5. shocks: zero mode -> none.

    # 6. event (T7 always refused: accept = immediate loss).
    if turn == 1:
        people += -3
        army += 2
        diplo += -2
    elif turn == 5:
        people += -2
        diplo += -2
    elif turn == 7:
        refused_ultimatum = True
        people += 3
        diplo += -2
    elif turn == 8:
        if flagship:
            people += 4
            army += -2
        else:
            if army >= 50:
                people += 4
                army += -2
            elif army >= 40:
                people += -2
                army += -5
            else:
                people += -6
                army += -8
                flagship_lost = True
    elif turn == 9:
        if us_pause <= 0:
            money += -4
            people += -4
            diplo += -3
    elif turn == 10:
        if flagship_lost or not flagship:
            return None  # forced treaty
        people += 2
        diplo += 2
    elif turn == 15:
        money += -4
        people += -2
    elif turn == 21:
        if (people < 25 or money < 5) and appease_count < 3:
            return None  # deposed
        people += -3
    elif turn == 26:
        money += -4
        people += -3
    elif turn == 32:
        money += -3
        diplo += -2
    elif turn == 36:
        if diplo >= 45:
            money += 3
            people += 2
            diplo += 2
        else:
            people += -2
            diplo += -3
    elif turn == 42:
        if flagship:
            money += 2
            people += 3
        else:
            money += -3
            people += -4
            army += -3
    elif turn == 49:
        people += -3
        diplo += -2
    elif turn == 51:
        if hide_port:
            if army < 20:
                return None  # bombarded
            money += 6
            people += 8
            army += -4
            diplo += 5
        elif alliance:
            people += 5
            army += -5
        else:
            return None  # bombarded
    elif turn == 56:
        if alliance:
            money += 2
            people += 3
        else:
            money += -3
            people += -4
            army += -3
    elif turn == 60:
        if diplo >= 50:
            money += 4
            diplo += 3
        else:
            money += -3
    elif turn == 63:
        if army < 28:
            return None  # overrun
        if army >= 56:
            people += 3
            army += -3
        elif army >= 44:
            people += -3
            army += -6 + (2 if flagship else 0)
        else:
            people += -6
            army += -9

    # 7. failure check on raw, unclamped values, in sim.check_fail
    # order, with the once-per-game rescue intercepting a money/people
    # collapse (army/diplo collapse is not rescuable). No rescue on
    # the final turn (T63).
    money_dead = money < 0
    people_dead = people <= 0
    if (money_dead or people_dead) and not rescue_used \
            and turn < sim.NUM_TURNS:
        rescue_used = True
        if money_dead and people_dead:
            money, people = 0, 1
        elif money_dead:
            money = 0
            people = max(1, people - 2)
        else:
            people = 1
            money = max(0, money - 2)
        money_dead = money < 0
        people_dead = people <= 0
    if money_dead or people_dead or army < 0 or diplo < 0:
        return None

    # 8. clamp (upper only, as in sim.Game.clamp).
    money = min(100, money)
    people = min(100, people)
    army = min(100, army)
    diplo = min(100, diplo)
    return (money, people, army, diplo, fort, flagship_safe,
            fort_repaired, refused_ultimatum, flagship_lost, contacts,
            hide_prep, appease_count, us_pause, flagship, alliance,
            hide_port, rescue_used)


# --------------------------------------------------------------------------
# Self-check: transition() vs sim.Game on random legal routes.
# --------------------------------------------------------------------------
class _NeverCollapseRng:
    def random(self):
        return 0.99


def self_check(trials=200, seed=12345):
    """Cross-validate transition() against the engine. Raises on mismatch.

    The random choices also exercise the cards -- flagship when
    eligible, alliance / hide_port once the flagship is held. The
    compared state is the full 17-field tuple.
    """
    rng = random.Random(seed)
    for trial in range(trials):
        game = sim.Game(rng=_NeverCollapseRng())
        state = INITIAL_STATE
        for turn in range(1, sim.NUM_TURNS + 1):
            choice = {}
            for cat in CATEGORIES:
                options = [a["id"] for a in sim.ACTIONS[cat]
                           if _unlocked(a["id"], turn)]
                choice[cat] = rng.choice(options)
            # Cards, only when legal (mirrors sim.run_game order).
            if game.card_ready("flagship") and rng.random() < 0.5:
                choice["flagship"] = True
                game.play_card("flagship")
            if game.card_ready("alliance") and rng.random() < 0.5:
                choice["alliance"] = True
                game.play_card("alliance")
            if game.card_ready("hide_port") and rng.random() < 0.5:
                choice["hide_port"] = True
                game.play_card("hide_port")
            game.play_turn(choice, choice_refuse=True)
            nxt = transition(state, turn, choice, "zero")
            if not game.alive:
                if nxt is not None:
                    raise AssertionError(
                        "trial %d turn %d: engine failed (%s) but transition "
                        "survived: %r" % (trial, turn, game.death_cause, nxt))
                break
            got = (game.money, game.people, game.army, game.diplo,
                   game.fort, game.flagship_safe, game.fort_repaired,
                   game.refused_ultimatum, game.flagship_lost,
                   min(2, game.contacts), min(3, game.hide_prep),
                   min(3, game.appease_count), game.us_pause,
                   game.cards["flagship"], game.cards["alliance"],
                   game.cards["hide_port"], game.rescue_used)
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


def epilogue_outcome(army, diplo, choice="capture"):
    """Mirror sim.Game.epilogue (deterministic part only)."""
    if choice != "capture":
        return {"choice": choice, "grade": "全身而退", "score": 0}
    if army >= 80:
        scale = 3
    elif army >= 60:
        scale = 2
    elif army >= 40:
        scale = 1
    else:
        scale = 0
    if scale == 0:
        return {"choice": choice, "grade": "空手而归", "score": 0}
    if diplo >= 32:
        kept = scale
    elif diplo >= 18:
        kept = max(1, scale - 1)
    else:
        return {"choice": choice, "grade": "到手又丢了", "score": 0}
    grade = {3: "俘获整支船队", 2: "俘获多艘商船",
             1: "抓到一两艘"}[kept]
    return {"choice": choice, "grade": grade, "score": kept * 5}


def _collapse_max_money(d):
    """Collapse entries that agree on everything except money, keeping
    max money (money is weakly dominant: same legality, same events,
    same rescue availability, same overflow behaviour)."""
    best = {}
    for key, value in d.items():
        group = key[1:]
        if group not in best or key[0] > best[group][0][0]:
            best[group] = (key, value)
    return {key: value for key, value in best.values()}


def _select(items, width, objective):
    """Three-way beam selection: main ranking by objective, a 20%
    money reserve, and a 20% reserve for states holding the alliance
    or hide_port card. The card reserve is load-bearing for this
    level: the T51 bombardment kills every state without one of those
    two cards, but both routes are 10-15 points worse by mid-game
    total score than the fortress route (alliance: -15 money, its +25
    army wasted once army caps at 100; hide: -9 money of hide_ships
    plus -2/-4 to play, fort capped at 3), so pure total-score
    pruning eliminates the only T51-passing routes before T51 -- the
    same myopia the money reserve already guards against. Pre- and
    post-change beams use the same selection, so the A1 beam-to-beam
    comparison stays apples-to-apples, and any route the beam returns
    is still a legal route (replay-checked)."""
    n_reserve = max(1, width // 5)
    n_card = max(1, width // 5)
    if objective == "money":
        main = sorted(items, key=lambda kv: (-kv[0][0], -_score_total(kv[0]), kv[0]))
        reserve = sorted(items, key=lambda kv: (-_score_total(kv[0]), -kv[0][0], kv[0]))
    else:
        main = sorted(items, key=lambda kv: (-_score_total(kv[0]), -kv[0][0], kv[0]))
        reserve = sorted(items, key=lambda kv: (-kv[0][0], -_score_total(kv[0]), kv[0]))
    card_items = [kv for kv in items if kv[0][14] or kv[0][15]]
    card_ranked = sorted(card_items,
                         key=lambda kv: (-_score_total(kv[0]), -kv[0][0], kv[0]))
    keep = {}
    for kv in main[:width - n_reserve - n_card]:
        keep[kv[0]] = kv[1]
    for kv in reserve[:n_reserve]:
        keep[kv[0]] = kv[1]
    for kv in card_ranked[:n_card]:
        keep[kv[0]] = kv[1]
    if len(keep) < width:
        for kv in main:
            if len(keep) >= width:
                break
            keep.setdefault(kv[0], kv[1])
    return keep


def _prune(beam, width, objective):
    """Keep top `width` by objective, reserving 20% for highest money
    and 20% for alliance/hide_port holders (see _select)."""
    beam = _collapse_max_money(beam)
    if len(beam) <= width:
        return beam
    return _select(list(beam.items()), width, objective)


def _prune_working(working, cap, objective):
    """Mid-turn prune with the same reserves as _prune."""
    working = _collapse_max_money(working)
    if len(working) <= cap:
        return working
    return _select(list(working.items()), cap, objective)


# --------------------------------------------------------------------------
# Beam search.
# --------------------------------------------------------------------------
def beam_search(width=5000, probe_mode="zero", objective="total", verbose=False):
    """Beam search over 63 turns. Returns a report dict.

    Cards are branched in stage 0 (before the actions): each card taken
    or skipped when legal, in sim.run_game order. The T7 ultimatum is
    always refused. If the beam empties before T63, best_total is None
    and the report records how far the beam got.
    """
    beam = {INITIAL_STATE: None}  # state -> placeholder
    parents = []  # per turn: {end_state: (parent_state, choice)}
    survivors = []
    stage_cap = max(width * 4, 1000)
    for turn in range(1, sim.NUM_TURNS + 1):
        # Stage 0: card branches.
        working = {}
        for state in beam:
            for (use_fl, use_al, use_hi, m2, p2, a2, d2,
                 up2) in _card_options(state, turn):
                key = (m2, p2, a2, d2, state[4], state[5], state[6],
                       state[7], state[8], state[9], state[10],
                       state[11], up2, use_fl, use_al, use_hi,
                       state[16])
                if key not in working:
                    working[key] = (state, (use_fl, use_al, use_hi,
                                            None, None, None))
        # Stages A-C: one category each.
        for ci, category in enumerate(CATEGORIES):
            nxt = {}
            for key, (parent, partial) in working.items():
                (m, p, a, d, fort, fsafe, frep, ref, flost, con, hid,
                 app, up, fl, al, hi, ru) = key
                for (aid, fx0, fx1) in ACTION_TABLES[turn][category]:
                    dm, dp, da, dd = fx1 if fl else fx0
                    m2, p2, a2, d2 = m + dm, p + dp, a + da, d + dd
                    fort2, fsafe2, frep2, con2, hid2, app2 = \
                        fort, fsafe, frep, con, hid, app
                    if aid == "repair_fort":
                        frep2 = True
                        fort2 = min(5, fort + 1)
                    if aid == "keep_flagship":
                        fsafe2 = True
                    if aid == "hide_ships":
                        hid2 = min(3, hid + 1)
                    if aid == "contact":
                        con2 = min(2, con + 1)
                    if aid == "appease":
                        app2 = min(3, app + 1)
                    if aid == "patrol" and fl:
                        m2 += 2  # zero mode: never ambushed; flagship loot
                    new_partial = list(partial)
                    new_partial[ci + 3] = aid
                    new_key = (m2, p2, a2, d2, fort2, fsafe2, frep2,
                               ref, flost, con2, hid2, app2, up, fl, al,
                               hi, ru)
                    if new_key not in nxt:
                        nxt[new_key] = (parent, tuple(new_partial))
            working = _prune_working(nxt, stage_cap, objective)
        # Stage D: card periodic + us_pause + upkeep + event + failure
        # (+ rescue) + clamp -> next beam.
        new_beam = {}
        turn_parents = {}
        for key, (parent, partial) in working.items():
            (m, p, a, d, fort, fsafe, frep, ref, flost, con, hid, app,
             up, fl, al, hi, ru) = key
            # Card periodic (zero mode: flagship扩编 never triggers).
            if al and turn % 6 == 0:
                m -= 1
                a += 2
            # US pause decrement.
            if up > 0:
                up -= 1
            # Upkeep.
            u = sim.upkeep(turn)
            m, p, a, d = m + u[0], p + u[1], a + u[2], d + u[3]
            # Event (T7 always refused). Reuse transition() by packing
            # the state and letting it run the event + failure + clamp;
            # to avoid double-applying the earlier stages, call a
            # dedicated event-only helper via a synthetic state.
            mid = (m, p, a, d, fort, fsafe, frep, ref, flost, con, hid,
                   app, up, fl, al, hi, ru)
            end = _event_only(mid, turn)
            if end is None:
                continue
            if end not in new_beam:
                choice = {"flagship": partial[0], "alliance": partial[1],
                          "hide_port": partial[2],
                          "internal": partial[3],
                          "military": partial[4],
                          "diplo": partial[5]}
                new_beam[end] = None
                turn_parents[end] = (parent, choice)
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
                "best_no_shortfall_state": None, "t63_rating_lines": None}
    if objective == "money":
        best_state = max(beam, key=lambda s: (s[0], _score_total(s), s[1], s[4]))
    else:
        best_state = max(beam, key=lambda s: (_score_total(s), s[0], s[1], s[4]))
    route = _reconstruct(parents, best_state, probe_mode)
    # Consistency check: the replayed route must land exactly on best_state.
    if route:
        last = route[-1]
        replayed = (last["end_money"], last["end_people"], last["end_army"],
                    last["end_diplo"], last["end_fort"],
                    last["flagship_safe"], last["fort_repaired"],
                    last["refused_ultimatum"], last["flagship_lost"],
                    last["contacts"], last["hide_prep"],
                    last["appease_count"], last["us_pause"],
                    last["flagship"], last["alliance"], last["hide_port"],
                    last["rescue_used"])
        if tuple(replayed) != tuple(best_state):
            raise AssertionError(
                "beam route replay %r != best_state %r" % (replayed, best_state))
    grade = sim.grade(best_state[0] + best_state[1] + best_state[2]
                      + best_state[3], best_state[0], best_state[1],
                      best_state[2], best_state[3])
    # Best final state with NO shortfall (money >= 1, the other three
    # >= 20) -- the base for the T63 rating lines (floor, per Patch 1
    # A3: floor(0.85 x total) / floor(0.70 x total)).
    no_shortfall = [s for s in beam
                    if s[0] >= 1 and s[1] >= 20 and s[2] >= 20 and s[3] >= 20]
    if no_shortfall:
        best_ns = max(no_shortfall,
                      key=lambda s: (_score_total(s), s[0], s[1], s[4]))
        ns_total = _score_total(best_ns)
        t63_lines = {"base_total": ns_total,
                     "solid": math.floor(0.85 * ns_total),
                     "steady": math.floor(0.70 * ns_total)}
    else:
        best_ns = None
        ns_total = None
        t63_lines = None
    epilogue = epilogue_outcome(best_state[2], best_state[3], "capture")
    return {"probe_mode": probe_mode, "objective": objective,
            "width": width, "best_total": _score_total(best_state),
            "best_money": best_state[0],
            "best_state": list(best_state), "best_grade": grade,
            "route": route, "survivors_per_turn": survivors,
            "final_beam_size": len(beam),
            "last_turn_reached": len(survivors), "epilogue": epilogue,
            "best_no_shortfall_total": ns_total,
            "best_no_shortfall_state": (list(best_ns) if best_ns else None),
            "t63_rating_lines": t63_lines}


def _event_only(state, turn):
    """Event + failure check + clamp for a mid-turn state (after
    actions, card periodic, us_pause decrement and upkeep). Mirrors
    sim.Game.event + check_fail + clamp, zero mode (T7 always refused)."""
    (money, people, army, diplo, fort, flagship_safe, fort_repaired,
     refused_ultimatum, flagship_lost, contacts, hide_prep,
     appease_count, us_pause, flagship, alliance, hide_port,
     rescue_used) = state
    if turn == 1:
        people += -3
        army += 2
        diplo += -2
    elif turn == 5:
        people += -2
        diplo += -2
    elif turn == 7:
        refused_ultimatum = True
        people += 3
        diplo += -2
    elif turn == 8:
        if flagship:
            people += 4
            army += -2
        else:
            if army >= 50:
                people += 4
                army += -2
            elif army >= 40:
                people += -2
                army += -5
            else:
                people += -6
                army += -8
                flagship_lost = True
    elif turn == 9:
        if us_pause <= 0:
            money += -4
            people += -4
            diplo += -3
    elif turn == 10:
        if flagship_lost or not flagship:
            return None
        people += 2
        diplo += 2
    elif turn == 15:
        money += -4
        people += -2
    elif turn == 21:
        if (people < 25 or money < 5) and appease_count < 3:
            return None
        people += -3
    elif turn == 26:
        money += -4
        people += -3
    elif turn == 32:
        money += -3
        diplo += -2
    elif turn == 36:
        if diplo >= 45:
            money += 3
            people += 2
            diplo += 2
        else:
            people += -2
            diplo += -3
    elif turn == 42:
        if flagship:
            money += 2
            people += 3
        else:
            money += -3
            people += -4
            army += -3
    elif turn == 49:
        people += -3
        diplo += -2
    elif turn == 51:
        if hide_port:
            if army < 20:
                return None
            money += 6
            people += 8
            army += -4
            diplo += 5
        elif alliance:
            people += 5
            army += -5
        else:
            return None
    elif turn == 56:
        if alliance:
            money += 2
            people += 3
        else:
            money += -3
            people += -4
            army += -3
    elif turn == 60:
        if diplo >= 50:
            money += 4
            diplo += 3
        else:
            money += -3
    elif turn == 63:
        if army < 28:
            return None
        if army >= 56:
            people += 3
            army += -3
        elif army >= 44:
            people += -3
            army += -6 + (2 if flagship else 0)
        else:
            people += -6
            army += -9
    money_dead = money < 0
    people_dead = people <= 0
    if (money_dead or people_dead) and not rescue_used \
            and turn < sim.NUM_TURNS:
        rescue_used = True
        if money_dead and people_dead:
            money, people = 0, 1
        elif money_dead:
            money = 0
            people = max(1, people - 2)
        else:
            people = 1
            money = max(0, money - 2)
        money_dead = money < 0
        people_dead = people <= 0
    if money_dead or people_dead or army < 0 or diplo < 0:
        return None
    money = min(100, money)
    people = min(100, people)
    army = min(100, army)
    diplo = min(100, diplo)
    return (money, people, army, diplo, fort, flagship_safe,
            fort_repaired, refused_ultimatum, flagship_lost, contacts,
            hide_prep, appease_count, us_pause, flagship, alliance,
            hide_port, rescue_used)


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
                      "choice_flagship": choice.get("flagship", False),
                      "choice_alliance": choice.get("alliance", False),
                      "choice_hide_port": choice.get("hide_port", False),
                      "internal": choice["internal"],
                      "military": choice["military"],
                      "diplo": choice["diplo"],
                      "end_money": state[0], "end_people": state[1],
                      "end_army": state[2], "end_diplo": state[3],
                      "end_fort": state[4],
                      "flagship_safe": state[5],
                      "fort_repaired": state[6],
                      "refused_ultimatum": state[7],
                      "flagship_lost": state[8],
                      "contacts": state[9], "hide_prep": state[10],
                      "appease_count": state[11], "us_pause": state[12],
                      "flagship": state[13], "alliance": state[14],
                      "hide_port": state[15],
                      "rescue_used": state[16]})
    return route


def _cli(argv=None):
    parser = argparse.ArgumentParser(
        description="Algeria-level beam search for 《向美国复仇》"
    )
    parser.add_argument("--width", type=int, default=5000)
    parser.add_argument("--mode", choices=["zero"], default="zero")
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
                "t63_rating_lines", "final_beam_size", "last_turn_reached")}
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(_cli())
