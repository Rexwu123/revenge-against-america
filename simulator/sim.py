"""Exact simulator for the Tripoli level (level 1) of 《向美国复仇》.

Prototype source: ts-spaces/xiang-mei-guo-fu-chou-de-li-bo-li-yuan-xing/index.html
Verification doc: verification-optimal-run-2026-12-08.md

Standard library only. See module docstring of the strategy interface in the
project README; strategies are plain modules exposing choose(state).

v2.1 (teaching-forgiveness rules, DESIGN.md §6): T7/T8 one-shot event
choices (event layer only -- the payoff tables are untouched) and a
once-per-game "last stand" rescue (绝境求生) at the failure check. The
default event choice is A everywhere, so all pre-v2.1 replays are unchanged.

v2.2: the rescue is banned on turn 20 (DESIGN.md §6) -- a T20 money/people
collapse ends the game directly instead of being rescued, because after
the final turn there is no turn left to live. Turns 1-19 are unchanged.

v2.3-149 (full game, DESIGN.md §3): NUM_TURNS = 149 (1801-05-14 to
1805-06-02, 10 days/turn). T1-T20 events, actions, blockade, tax, rescue
and grading are UNCHANGED. Turns 21-149 add a dated event model (a small
10-turn seasonal cycle + dated historical anchors), the three cards
(Philadelphia prisoners at T91, Ottoman aid T92-96, desert lure T92-144),
a Derna defense state (0-5, resolved at T145), and the "capture the fleet"
epilogue at the T149 treaty. The rescue is banned on the final turn, which
is now T149 (not T20). See the v2.3-149 block below and README.md.

v2.4 (rules A+B, Kurt-approved 2026-12-08): ONLY two changes, both T21+:
(A) the blockade follows a calendar (blockade_fx) -- T21-35 -1/0, T36-59
0, T60-122 -2/-1, T123-149 -1/0; T1-T20 blockade (-2/-1 from T3) is
UNCHANGED. (B) a 14th action, military "privateer" (私掠巡航, +3 money /
+1 army / -1 people), unlocked at T21, under the same blocked/overflow/
fallback rules as the other military actions (army 100 blocks it; at army
100 it is the fallback -- smallest capped loss 1 -- so its fx strip to
+3 money / -1 people). Everything else, including the whole T21-149
event/card/Derna/epilogue model, is unchanged.

v2.4-p21 (Kurt-approved 2026-12-08): the privateer unlock moves from T36
to T21 -- the open window is not needed; the port is clear enough for our
cruisers to sail from the first turn of the long game. This is the ONLY
change from v2.4: PRIVATEER_UNLOCK_TURN 36 -> 21. T1-T20 are untouched
(the privateer is still locked there), the blockade calendar is unchanged,
and every other rule is unchanged.
"""

import argparse
import csv
import datetime
import importlib.util
import json
import os
import random
import sys

INITIAL = {"money": 50, "people": 65, "army": 35, "diplo": 20}
NUM_TURNS = 149

# fx templates with tax money as a placeholder (9); effective_fx substitutes the
# turn-dependent tax yield.
ACTIONS = {
    "internal": [
        {"id": "tax", "name": "加征关税", "fx": {"money": 9, "people": -4}},
        {"id": "smallrelief", "name": "开仓小赈", "fx": {"money": -3, "people": 6}},
        {"id": "relief", "name": "开仓赈济", "fx": {"money": -7, "people": 13}},
        {"id": "audit", "name": "清查账目", "fx": {"money": 3, "people": 2}},
        {"id": "levy", "name": "行会捐输", "fx": {"money": 6, "people": -3, "diplo": 2}},
    ],
    "military": [
        {"id": "fort", "name": "修筑岸防炮台", "fx": {"money": -6, "army": 5, "coast": 1}},
        {"id": "drill", "name": "操练新兵", "fx": {"money": -5, "army": 5}},
        {"id": "fleet", "name": "整修巡航舰队", "fx": {"money": -6, "army": 4, "people": 2}},
        {"id": "stock", "name": "囤积火药粮草", "fx": {"money": -4, "army": 2, "people": 2}},
        # v2.4 rule B: privateering (私掠巡航), unlocked at T21 (see
        # PRIVATEER_UNLOCK_TURN; v2.4-p21 moved it from T36). Same blocked/overflow/fallback rules as
        # the other military actions: army >= 100 blocks it, and at army
        # 100 it is the fallback (capped loss 1 < stock's 2).
        {"id": "privateer", "name": "私掠巡航", "fx": {"money": 3, "army": 1, "people": -1}},
    ],
    "diplo": [
        {"id": "ottoman", "name": "遣使伊斯坦布尔", "fx": {"money": -6, "diplo": 7}},
        {"id": "neighbors", "name": "联络阿尔及尔与突尼斯", "fx": {"money": -3, "diplo": 4, "people": 2}},
        {"id": "probe", "name": "试探美国议价", "fx": {"money": -2, "diplo": 2, "people": -2}},
        {"id": "arms", "name": "聘欧洲军火商", "fx": {"money": -7, "diplo": 2, "army": 3}},
    ],
}

EVENTS = [
    {"fx": {}, "clue": False},                                   # 1
    {"fx": {"people": -2}, "clue": False},                       # 2
    {"fx": {"people": -2}, "clue": False},                       # 3
    {"fx": {"people": -2}, "clue": False},                       # 4
    {"fx": {"money": -2, "people": 2}, "clue": False},           # 5 (v1.9: 夏季风暴；原 T5 企业号海战移至 T9，日期才对得上)
    {"fx": {"diplo": -2}, "clue": False},                        # 6
    {"fx": {"money": -2, "people": -3}, "clue": False},          # 7
    {"fx": {}, "clue": True},                                    # 8
    {"fx": {"army": -3, "people": -2}, "clue": False},            # 9 (v1.9: 企业号海战，1801 年 8 月 1 日；原 T9 风暴移至 T5)
    {"fx": {"money": -2, "diplo": -2}, "clue": False},           # 10
    {"fx": {"people": 3}, "clue": False},                        # 11
    {"fx": {"people": -2}, "clue": False},                       # 12
    {"fx": {"army": 2}, "clue": True},                           # 13
    {"fx": {"money": 3, "people": -1}, "clue": False},           # 14
    {"fx": {"people": -2}, "clue": True},                        # 15
    {"fx": {"people": -2}, "clue": False},                       # 16
    {"fx": "cannon", "clue": False},                             # 17
    {"fx": {"money": 3, "people": -2}, "clue": False},           # 18
    {"fx": {}, "clue": True},                                    # 19
    {"fx": {}, "clue": False},                                   # 20
]

# ---------------------------------------------------------------------------
# v2.3-149: turns 21-149. T1-T20 above are unchanged.
#
# Turn dates: T1 = 1801-05-14, +10 days/turn (turn_date() below). Every
# anchor below was placed by date, verified with `date -d`:
#   T37  1802-05-09  Morris squadron arrives (May 1802)
#   T39  1802-05-29  Morocco threatens war on the US (Jun 1802)
#   T86  1803-09-11  Preble's squadron arrives (Sep 1803)
#   T91  1803-10-31  Philadelphia grounds (EXACT: 900 days after T1)
#   T93  1803-11-20  US reinforcements after the capture
#   T95  1803-12-10  first (low) ransom offer for the prisoners
#   T101 1804-02-08  Intrepid burns the Philadelphia (Feb 16, in-turn)
#   T118 1804-07-27  bombardment Aug 3  | T119 1804-08-06 bombardment Aug 7
#   T120 1804-08-16  bombardment Aug 24 | T121 1804-08-26 bombardment Aug 28
#   T122 1804-09-05  Intrepid explodes (Sep 4, in T121; news reaches town T122)
#   T145 1805-04-23  Derna falls (Apr 27, in-turn)
#   T149 1805-06-02  treaty (Jun 4, in-turn) = win if capital + ruler intact
#
# Base cycle: a 10-turn seasonal cycle, indexed by (turn - 21) % 10. Every
# single effect is +/-1-2 (small recurring pressure, no invented big
# swings); net per 10 turns is money 0, people -3. The blockade (play_turn
# step 2) follows the v2.4 calendar (blockade_fx): -1/0 in T21-35, 0 in
# T36-59, -2/-1 in T60-122, -1/0 in T123-149. Anchors override the cycle
# on their turn. Turns 21-149 add NO new clue events: clues stay 0-4 and
# the chart stays playable whenever its (coast >= 3, clues >= 2)
# preconditions hold.
# ---------------------------------------------------------------------------
BASE_CYCLE_21_149 = [
    {},                                  # 0 quiet
    {"people": -1},                      # 1 blockade hardship
    {"money": -1},                       # 2 trade disruption
    {},                                  # 3 quiet
    {"people": -2},                      # 4 hardship
    {"money": 1},                        # 5 small trade / smuggled goods
    {},                                  # 6 quiet
    {"people": -1},                      # 7 hardship
    {},                                  # 8 quiet
    {"people": 1},                       # 9 festival / respite
]

ANCHOR_EVENTS_21_149 = {
    37: {"army": -2, "people": -1},   # Morris squadron arrives
    39: {"diplo": -2},                # Morocco threatens war on the US
    86: {"army": -2, "people": -1},   # Preble's squadron arrives
    93: {"army": -2, "people": -2},   # US reinforcements after the capture
    101: {"army": -2, "people": -2},  # Intrepid burns the Philadelphia
    122: {"people": 2},               # Intrepid explodes
}

BOMBARD_TURNS = (118, 119, 120, 121)  # Aug 1804 bombardments, coast-gated
PHILADELPHIA_TURN = 91
RANSOM_TURN = 95
DERNA_TURN = 145
TREATY_TURN = 149  # == NUM_TURNS


def _build_events_21_149():
    """Build the T21-T149 event list: base cycle + dated anchors + markers.

    Markers (like T17 "cannon") are handled in Game.play_turn step 3:
    "philadelphia" (T91, card logic), "bombard" (T118-121, coast-gated),
    "derna" (T145, Derna resolution), "treaty" (T149, treaty income).
    """
    events = []
    for turn in range(21, NUM_TURNS + 1):
        if turn == PHILADELPHIA_TURN:
            events.append({"fx": "philadelphia", "clue": False})
        elif turn in BOMBARD_TURNS:
            events.append({"fx": "bombard", "clue": False})
        elif turn == DERNA_TURN:
            events.append({"fx": "derna", "clue": False})
        elif turn == TREATY_TURN:
            events.append({"fx": "treaty", "clue": False})
        elif turn in ANCHOR_EVENTS_21_149:
            events.append({"fx": dict(ANCHOR_EVENTS_21_149[turn]),
                           "clue": False})
        else:
            events.append({"fx": dict(BASE_CYCLE_21_149[(turn - 21) % 10]),
                           "clue": False})
    return events


EVENTS = EVENTS + _build_events_21_149()

# ---------------------------------------------------------------------------
# v2.3-149: cards, Derna, epilogue. All numbers are stated here and nowhere
# else; the validation report (README) judges them against the economy.
#
# Prisoner card (T91): Philadelphia grounds iff post-action coast >= 3 at
# T91 (DESIGN.md: coast >= 3 is the grounding precondition). Taking the
# prisoners ("prisoner": True) costs PRISONER_UPKEEP = 1 money per turn
# while held (T92-T149, step 2, blockade-style drain) and pauses the US
# offensive for 2 turns: the T92/T93 event fx are skipped (blockade and
# upkeep still apply). At T95 the first (low) ransom is offered: accepting
# ("ransom": "accept") pays RANSOM_FIRST = +10 money and releases the
# prisoners (chain ends, no Ottoman card); refusing (default) forgoes the
# +10 and keeps them as the bargaining chip the Ottoman card needs. If
# still held at the T149 treaty, the treaty ransom pays RANSOM_TREATY = +10
# money before grading. Coast < 3 at T91: no grounding, the intact frigate
# keeps bombarding (army -2, one-off).
#
# Ottoman aid (T92-96 only, "before 1804": T97 starts 1803-12-30):
# prerequisites are prisoners held + treasury >= OTTOMAN_TRIBUTE (15)
# + people >= OTTOMAN_SUPPORT_MIN (40) + Derna not lost (true before
# T145). Effect (step 0, after the chart): money -15, people -5, Derna
# defense +2, blockade lifted for OTTOMAN_RELIEF_TURNS = 24 turns
# (the turn it is taken plus the next 23). Once per game.
#
# Desert lure (hidden, T92-144): requires prisoners held + not already
# armed; arming costs LURE_COST = 6 money (ambush + supplies, step 0).
# It triggers ONLY if Derna falls at T145 ("deliberately not holding Derna
# to the death" = the player's choice not to reinforce Derna to the hold
# line); if Derna holds, the armed trap is wasted. Trigger effect:
# people +5, army +3, diplo +5 (Hamet/US take heavy losses, forced
# favorable negotiation) + FAVORABLE_TREATY_MONEY = +5 money at the T149
# treaty. All three cards are optional: the engine never takes one unless
# the choice dict asks for it, so beam/strategies can always decline.
#
# Derna defense (0-5, starts DERNA_START = 2): "derna_reinforce": True on
# any turn T21-T144 costs DERNA_REINFORCE_COST = 4 money (step 0, not an
# action point) for +1 defense (max 5). At T145: defense >= DERNA_HOLD (4)
# holds (people +2); below 4 Derna falls. On a fall: trap armed -> trap
# triggers (above), game continues; trap not armed and post-action army >=
# DERNA_ARMY_SURVIVE (70) -> survivable (people -8, army -5, capital
# threatened: extra people -2 per turn T146-148 as Hamet advances); trap
# not armed and army < 70 -> defeat ("德尔纳失守", not rescuable).
#
# Epilogue ("capture the fleet", T149 treaty, one decisive choice in the
# T149 choice dict, "epilogue": "capture"/"release", default "capture"):
# the 3-turn post-treaty coda is compressed into this one choice. Ships
# captured by final army band (<40: 0, 40-59: 1, 60-79: 2, >=80: 3);
# kept iff final diplo >= EPILOGUE_KEEP_DIPLO (50), else returned under
# pressure (kept 0). Each kept ship is worth EPILOGUE_SHIP_BONUS = 5,
# reported as a separate epilogue bonus -- the T149 total and rating are
# NOT changed by the epilogue.
# ---------------------------------------------------------------------------
DERNA_START = 2
DERNA_HOLD = 4
DERNA_ARMY_SURVIVE = 70
DERNA_REINFORCE_COST = 4
DERNA_REINFORCE_TURNS = (21, 144)
PRISONER_UPKEEP = 1
RANSOM_FIRST = 10
RANSOM_TREATY = 10
OTTOMAN_WINDOW = (92, 96)
OTTOMAN_TRIBUTE = 15
OTTOMAN_SUPPORT_MIN = 40
OTTOMAN_RELIEF_TURNS = 24
LURE_COST = 6
LURE_ARM_TURNS = (92, 144)
FAVORABLE_TREATY_MONEY = 5
EPILOGUE_KEEP_DIPLO = 50
EPILOGUE_SHIP_BONUS = 5
EPILOGUE_ARMY_BANDS = ((80, 3), (60, 2), (40, 1))  # army >= X -> ships

_START_DATE = datetime.date(1801, 5, 14)


def turn_date(turn):
    """Calendar date (ISO) of the first day of `turn` (T1 = 1801-05-14)."""
    return _START_DATE + datetime.timedelta(days=10 * (turn - 1))


def epilogue_outcome(army, diplo, choice):
    """Deterministic epilogue: army sets the scale, diplo keeps the result.

    choice "capture" (default) attempts to seize the fleet; "release" lets
    it go (0 ships, 0 bonus). Ships captured by final army band; kept iff
    final diplo >= EPILOGUE_KEEP_DIPLO. Bonus is reported separately and
    never changes the T149 total or rating.
    """
    if choice != "capture":
        return {"choice": choice, "ships_captured": 0, "ships_kept": 0,
                "bonus": 0, "label": "放走舰队"}
    ships = 0
    for threshold, count in EPILOGUE_ARMY_BANDS:
        if army >= threshold:
            ships = count
            break
    kept = ships if diplo >= EPILOGUE_KEEP_DIPLO else 0
    if ships == 0:
        label = "无功而返"
    elif kept == ships:
        label = {3: "俘获整支分舰队", 2: "俘获两艘战舰",
                 1: "俘获一艘战舰"}[ships]
    else:
        label = "到手又丢了"
    return {"choice": choice, "ships_captured": ships, "ships_kept": kept,
            "bonus": EPILOGUE_SHIP_BONUS * kept, "label": label}

FAIL_REASONS = ["money", "people", "army", "diplo", "derna"]
FAIL_MESSAGES = {
    "money": "国库见底",
    "people": "民心崩盘",
    "army": "军无战心",
    "diplo": "举世皆敌",
    "derna": "德尔纳失守",
}
RATING_TIERS = ["根基不稳", "勉强稳住", "根基已固"]

# v1.8 (fix #3: coastal defense / reef chart): the chart gives +3 army
# (was +2) for the same -2 money survey cost, so its total is net +1
# (was net 0, which is why it never entered the optimal route). The T17
# good cannon is now a staged reward by coast tier: 3 -> +3 people/+2 army
# (unchanged), 4 -> +4/+4, 5 -> +5/+6. Bad cannon is unchanged.
CHART_ARMY_GAIN = 3

# v2.1 event choices (T7/T8, event layer only -- payoff tables untouched).
# T7 "smuggler outside the blockade": A = ignore (base event -2 money /
# -3 people settles as usual); B = pay 3 money for +2 people in exchange
# for revealing the T8+ tariff (7, then 5 from T13) and the T9 Enterprise
# battle numbers early -- pure information, no payoff change. B is only
# selectable when the money on hand at event time is >= 3.
# T8 clue event: A = note the reef channel (clue +1, as before); B = ask
# about the US fleet instead (no clue, reveals the T9 numbers). B is not
# selectable if T7 chose B. The T8 free reminder text (tariff 7 from this
# turn, 5 from T13) is prototype-only and has no numeric effect.
# Default choice is A everywhere.
EVENT_TURNS = {7: "t7_event", 8: "t8_event"}
T7_EVENT_COST = {"money": -3, "people": 2}


def apply_rescue(stats):
    """v2.1 once-per-game rescue (绝境求生), applied at the failure check.

    Only money/people collapse is rescuable (army/diplo collapse is not).
    Caller guarantees stats["army"] >= 0, stats["diplo"] >= 0 and at least
    one of money < 0 / people <= 0. Money-only: money -> 0, people -2
    (clamped at >= 1). People-only: people -> 1, money -2 (clamped at
    >= 0). Both at once: money -> 0, people -> 1, no cost. Returns a detail
    dict describing what was rescued.
    """
    money_failed = stats["money"] < 0
    people_failed = stats["people"] <= 0
    if money_failed and people_failed:
        stats["money"] = 0
        stats["people"] = 1
        return {"kind": "both", "cost": None}
    if money_failed:
        stats["money"] = 0
        stats["people"] = max(1, stats["people"] - 2)
        return {"kind": "money", "cost": {"people": -2}}
    stats["people"] = 1
    stats["money"] = max(0, stats["money"] - 2)
    return {"kind": "people", "cost": {"money": -2}}


def predicted_event_money(state, choice):
    """Money on hand when the turn's event fires (after the base event fx).

    Money is purely additive through chart -> actions -> blockade -> base
    event fx (nothing clamps mid-turn), so this is exact, not an estimate.
    Used to judge whether the T7 event choice B (needs money >= 3) is
    selectable -- before any state is mutated.
    """
    money = state["money"]
    if choice.get("chart"):
        money -= 2
    for category in ("internal", "military", "diplo"):
        entry = next(
            a for a in state["actions"][category] if a["id"] == choice[category]
        )
        money += entry["fx"].get("money", 0)
    if state["turn"] >= 3:
        money -= 2
    event_fx = EVENTS[state["turn"] - 1]["fx"]
    if isinstance(event_fx, dict):
        money += event_fx.get("money", 0)
    return money


def cannon_good_fx(coast):
    """T17 good-cannon payoff by coast tier (v1.8 staged reward)."""
    if coast >= 5:
        return {"people": 5, "army": 6}
    if coast == 4:
        return {"people": 4, "army": 4}
    return {"people": 3, "army": 2}


# v2.4 rule A: blockade calendar. The blockade only bites while a US
# squadron is on station -- winter (T21-35) -1/0, the open window
# (T36-59) 0, Preble's tight blockade (T60-122) -2/-1, the easing
# (T123-149) -1/0. T1-T20 are UNCHANGED: -2/-1 from T3. Ottoman relief
# still skips the blockade entirely (play_turn step 2).
def blockade_fx(turn):
    """(money, people) blockade drain for `turn`; (0, 0) before T3."""
    if turn < 3:
        return (0, 0)
    if turn <= 20:
        return (-2, -1)
    if turn <= 35:
        return (-1, 0)
    if turn <= 59:
        return (0, 0)
    if turn <= 122:
        return (-2, -1)
    return (-1, 0)


# v2.4 rule B: the privateer action unlocks at T21 (v2.4-p21 moved it
# from T36 -- the port is clear enough for our cruisers to sail from the
# first turn of the long game).
PRIVATEER_UNLOCK_TURN = 21


def action_unlocked(action_id, turn):
    """Turn-gated actions: only the privateer is gated (T21+)."""
    if action_id == "privateer":
        return turn >= PRIVATEER_UNLOCK_TURN
    return True


def tax_yield(turn):
    """Tax money gain for the given turn (1-indexed)."""
    if turn <= 7:
        return 9
    if turn <= 12:
        return 7
    return 5


def effective_fx(action_id, turn):
    """Return a fresh copy of the action's fx for this turn (tax substituted)."""
    for category in ("internal", "military", "diplo"):
        for action in ACTIONS[category]:
            if action["id"] == action_id:
                fx = {}
                for key, value in action["fx"].items():
                    fx[key] = tax_yield(turn) if (key == "money" and action_id == "tax") else value
                return fx
    raise ValueError("unknown action id: %r" % (action_id,))


def _by_id(category):
    return {action["id"]: action for action in ACTIONS[category]}


_IDS = {
    "internal": [a["id"] for a in ACTIONS["internal"]],
    "military": [a["id"] for a in ACTIONS["military"]],
    "diplo": [a["id"] for a in ACTIONS["diplo"]],
}


def overflow_keys(fx, stats):
    """Keys whose gain would push the stat OVER 100 from current stats.

    This is the overflow-CONVERSION check (used when applying an action):
    overflow iff fx > 0 and stats + fx > 100. It is NOT the blocked check.
    """
    keys = []
    if fx.get("army", 0) > 0 and stats["army"] + fx["army"] > 100:
        keys.append("army")
    if fx.get("diplo", 0) > 0 and stats["diplo"] + fx["diplo"] > 100:
        keys.append("diplo")
    return keys


def capped_keys(fx, stats):
    """Keys already AT the cap (stat >= 100) that this action would add to.

    This is the BLOCKED check from the prototype (overflowKeys in index.html):
    an action is blocked iff it has a positive army/diplo gain and that stat
    is already >= 100 at action-selection time. Note the difference from
    overflow_keys: army 99 + stock (+2) is NOT blocked (it overflows and
    converts to people +1); only army >= 100 blocks.
    """
    keys = []
    if fx.get("army", 0) > 0 and stats["army"] >= 100:
        keys.append("army")
    if fx.get("diplo", 0) > 0 and stats["diplo"] >= 100:
        keys.append("diplo")
    return keys


def compute_category_state(category, stats, turn):
    """Compute the per-category action list with blocked/fallback flags.

    Blocked is computed once per turn from turn-start stats (after the chart
    card, if played). fallback is True only for the single fallback action of
    an all-blocked category.
    """
    actions = []
    blocked_any = False
    for action in ACTIONS[category]:
        # v2.4 rule B: a turn-gated action is simply absent from the list
        # before its unlock turn (it cannot be picked, and it cannot be
        # the fallback); after unlock it behaves like any other action.
        if not action_unlocked(action["id"], turn):
            continue
        fx = effective_fx(action["id"], turn)
        keys = capped_keys(fx, stats)
        blocked = bool(keys)
        actions.append({"id": action["id"], "fx": fx, "blocked": blocked, "fallback": False})
        if blocked:
            blocked_any = True
    if blocked_any and all(a["blocked"] for a in actions):
        best = None
        for entry in actions:
            fx = entry["fx"]
            keys = capped_keys(fx, stats)
            capped_loss = sum(fx[k] for k in keys)
            other_gain = sum(
                v for k, v in fx.items() if v > 0 and k not in keys
            )
            candidate = (capped_loss, -other_gain, _IDS[category].index(entry["id"]), entry)
            if best is None or candidate < best:
                best = candidate
        best[3]["fallback"] = True
    return actions


def chart_allowed(stats, clues, chart_used):
    """Chart card 秘绘暗礁图 availability."""
    return (
        stats["coast"] >= 3
        and clues >= 2
        and not chart_used
        and stats["army"] < 100
    )


def apply_chart(state_dict):
    """Apply the chart card, clamping immediately (mutates state_dict).

    v1.6: the chart costs 2 money for surveying (测绘) -- the money is
    subtracted raw and settled by the end-of-turn failure check, like any
    other cost; the card is NOT gated on money, so playing it at money 0/1
    can kill you, exactly as overspending on an action can.
    """
    state_dict["chart_used"] = True
    state_dict["money"] = state_dict.get("money", 0) - 2
    if state_dict["army"] + CHART_ARMY_GAIN > 100:
        # army was 98 or 99
        state_dict["army"] = 100
        state_dict["people"] = min(100, state_dict["people"] + 1)
    else:
        state_dict["army"] = min(100, state_dict["army"] + CHART_ARMY_GAIN)


def grade(money, people, army, diplo):
    """Compute total, base rating, final rating and shortfall list."""
    total = money + people + army + diplo
    if total >= 208:
        base_rating = "根基已固"
    elif total >= 172:
        base_rating = "勉强稳住"
    else:
        base_rating = "根基不稳"
    rating = base_rating
    shortfalls = []
    lines = {"money": 1, "people": 20, "army": 20, "diplo": 20}
    for stat in ("money", "people", "army", "diplo"):
        value = {"money": money, "people": people, "army": army, "diplo": diplo}[stat]
        if value < (1 if stat == "money" else 20):
            shortfalls.append({"stat": stat, "value": value, "line": lines[stat]})
    if shortfalls and rating != "根基不稳":
        rating = RATING_TIERS[RATING_TIERS.index(rating) - 1]
    return {"total": total, "base_rating": base_rating, "rating": rating, "shortfalls": shortfalls}


def _apply_fx(stats, fx):
    for key, value in fx.items():
        stats[key] += value


class Game:
    """Exact simulator state machine for the Tripoli level."""

    def __init__(self, rng=None):
        self.rng = rng if rng is not None else random.Random()
        self.turn = 1
        self.money = INITIAL["money"]
        self.people = INITIAL["people"]
        self.army = INITIAL["army"]
        self.diplo = INITIAL["diplo"]
        self.coast = 2
        self.clues = 0
        self.chart_used = False
        self.over = False
        self.fail_reason = None
        self.fail_turn = None
        self.history = []
        self.chart_turn = None
        self.settlement = None
        self.action_counts = {}
        # v2.1: event choices taken ("A"/"B", None before the turn) and the
        # once-per-game rescue.
        self.t7_event = None
        self.t8_event = None
        self.rescue_used = False
        self.rescue_turn = None
        self.rescue_detail = None
        # v2.3-149: Derna defense (0-5), the three cards, and the epilogue.
        self.derna = DERNA_START
        self.prisoners_held = False
        self.philadelphia_outcome = None  # T91: captured/grounded_declined/escaped
        self.prisoner_turn = None
        self.ransom_choice = None         # T95: accept/refuse (None if no prisoners)
        self.ottoman_taken = False
        self.ottoman_turn = None
        self.ottoman_left = 0             # turns of blockade relief remaining
        self.lure_armed = False
        self.lure_turn = None
        self.trap_triggered = False
        self.derna_lost = False
        self.derna_outcome = None         # T145: held/trap/fell_survived/fell_defeat
        self.capital_threatened = False   # Derna fell but the army held the capital
        self._derna_defeat = False        # picked up by the step-4 failure check
        self.epilogue = None
        self._reset_turn_stats()

    def _reset_turn_stats(self):
        self.probe_collapsed = False
        self.collapsed_info = None
        self.chart_this_turn = False
        self.rescue_this_turn = None
        # v2.3-149: card actions taken this turn (for history).
        self.ottoman_this_turn = False
        self.lure_this_turn = False
        self.derna_this_turn = False
        self.event_paused = False
        self.card_event = None
        self._derna_defeat = False

    # -- state exposed to strategies --------------------------------------
    def state_for_strategy(self):
        stats = {
            "money": self.money,
            "people": self.people,
            "army": self.army,
            "diplo": self.diplo,
            "coast": self.coast,
        }
        state = {
            "turn": self.turn,
            "date": turn_date(self.turn).isoformat(),
            "money": self.money,
            "people": self.people,
            "army": self.army,
            "diplo": self.diplo,
            "coast": self.coast,
            "clues": self.clues,
            "chart_used": self.chart_used,
            "t7_event": self.t7_event,
            "t8_event": self.t8_event,
            "rescue_used": self.rescue_used,
            # v2.3-149: Derna + cards. Strategies may also pass the matching
            # choice keys (see validate_choice): "prisoner" (T91 bool),
            # "ransom" (T95 "accept"/"refuse"), "ottoman" (T92-96 bool),
            # "lure_arm" (T92-144 bool), "derna_reinforce" (T21-144 bool),
            # "epilogue" (T149 "capture"/"release"). All optional.
            "derna": self.derna,
            "prisoners_held": self.prisoners_held,
            "ottoman_left": self.ottoman_left,
            "ottoman_taken": self.ottoman_taken,
            "lure_armed": self.lure_armed,
            "trap_triggered": self.trap_triggered,
            "derna_lost": self.derna_lost,
            "capital_threatened": self.capital_threatened,
            "actions": {
                "internal": compute_category_state("internal", stats, self.turn),
                "military": compute_category_state("military", stats, self.turn),
                "diplo": compute_category_state("diplo", stats, self.turn),
            },
        }
        return state

    # -- validation ---------------------------------------------------------
    def validate_choice(self, choice):
        """Validate a strategy choice; raise ValueError on any problem."""
        validate_choice(self.state_for_strategy(), choice)

    # -- one turn ----------------------------------------------------------
    def play_turn(self, choice):
        """Apply one turn given a validated choice dict.

        Order (prototype endTurn): (0) chart card at turn start, then the
        v2.3-149 step-0 spends in order -- Ottoman tribute, desert-lure
        arming, Derna reinforcement (all card-like spends, none of them an
        action point; only the Ottoman tribute is gated on money, the other
        two can drive money negative like the chart);
        (1) three actions internal -> military -> diplo, sequentially, with
        per-action overflow conversion; (2) blockade (v2.4 calendar from
        turn 3, skipped while Ottoman relief lasts) + prisoner upkeep while
        prisoners are held;
        (3) fixed event (T17 cannon uses coast after the actions; T91
        Philadelphia, T118-121 bombardments, T145 Derna and T149 treaty are
        markers handled here; the T92/T93 event is skipped while the
        prisoner pause lasts; v2.1 T7/T8 event choices apply on top of the
        base event fx; the T95 ransom choice applies here too);
        (4) failure check on RAW unclamped values, with the v2.1 once-per-game
        rescue intercepting a money/people collapse (Derna defeat is not
        rescuable, and the rescue is banned on the final turn, now T149);
        (5) clamp, decrement Ottoman relief, then settle on turn 149
        (treaty income is event fx in step 3, so it lands before grading;
        the epilogue choice is applied at settlement and never changes the
        total or rating). Legality (blocked/fallback) is judged from the
        turn-start stats in `state` -- the same snapshot the strategy saw
        (see README: chart is decided in the same choose() call, so the
        engine cannot re-ask the strategy after the chart).
        """
        if self.over:
            raise ValueError("game already over")
        state = self.state_for_strategy()
        validate_choice(state, choice)

        self._reset_turn_stats()
        # Turn-start snapshot (pre-chart): the reference for blocked/fallback.
        start_stats = {
            "money": self.money,
            "people": self.people,
            "army": self.army,
            "diplo": self.diplo,
            "coast": self.coast,
        }
        stats = dict(start_stats)

        # 0. optional chart card (clamps immediately, unlike turn actions).
        if choice.get("chart"):
            chart_state = dict(stats)
            chart_state["clues"] = self.clues
            chart_state["chart_used"] = self.chart_used
            apply_chart(chart_state)
            stats["army"] = chart_state["army"]
            stats["people"] = chart_state["people"]
            stats["money"] = chart_state["money"]
            self.chart_used = True
            self.chart_this_turn = True
            self.chart_turn = self.turn

        # 0b. Ottoman aid (v2.3-149, T92-96 only; prerequisites enforced in
        # validate_choice against turn-start money/people). Pay the tribute,
        # take the people hit, raise Derna defense, start 24 turns of
        # blockade relief (this turn included).
        if choice.get("ottoman"):
            stats["money"] -= OTTOMAN_TRIBUTE
            stats["people"] -= 5
            self.derna = min(5, self.derna + 2)
            self.ottoman_taken = True
            self.ottoman_turn = self.turn
            self.ottoman_left = OTTOMAN_RELIEF_TURNS
            self.ottoman_this_turn = True
            self.card_event = "ottoman_aid"

        # 0c. Desert-lure arming (v2.3-149, T92-144): pay for the ambush and
        # the supplies now; the trap only fires if Derna falls at T145.
        if choice.get("lure_arm"):
            stats["money"] -= LURE_COST
            self.lure_armed = True
            self.lure_turn = self.turn
            self.lure_this_turn = True
            self.card_event = "lure_armed"

        # 0d. Derna reinforcement (v2.3-149, T21-144): -4 money, +1 Derna
        # defense (max 5). Not an action point, not gated on money.
        if choice.get("derna_reinforce"):
            stats["money"] -= DERNA_REINFORCE_COST
            self.derna = min(5, self.derna + 1)
            self.derna_this_turn = True
            if self.card_event is None:
                self.card_event = "derna_reinforced"

        # 1. the three actions, internal -> military -> diplo.
        chosen_ids = {}
        for category in ("internal", "military", "diplo"):
            action_id = choice[category]
            chosen_ids[category] = action_id
            entry = next(
                c for c in state["actions"][category] if c["id"] == action_id
            )
            fx = dict(entry["fx"])
            is_fallback = bool(entry["fallback"])
            if is_fallback:
                # Strip the gains on stats capped at turn start; no overflow
                # conversion, no probe effect on the capped stat.
                for key in capped_keys(entry["fx"], start_stats):
                    fx.pop(key, None)
            # Probe collapse: exactly one RNG draw per probe action, in
            # action order, collapse iff draw < 0.2 (prototype order:
            # collapse is rolled before the overflow check, so a collapsed
            # probe with diplo +0 cannot overflow).
            if action_id == "probe":
                draw = self.rng.random()
                if draw < 0.2:
                    fx["diplo"] = 0
                    self.probe_collapsed = True
                    self.collapsed_info = {"draw": draw}
            # Overflow conversion (non-fallback only): checked against the
            # CURRENT stats before applying this action.
            overflow = False
            if not is_fallback:
                overflow = bool(overflow_keys(fx, stats))
            _apply_fx(stats, fx)
            if overflow:
                stats["people"] += 1  # raw, unclamped; clamped in step 5
            self.action_counts[action_id] = self.action_counts.get(action_id, 0) + 1

        # 2. blockade (v2.4 rule A calendar; skipped while Ottoman relief
        # lasts), plus prisoner upkeep while prisoners are held.
        if self.ottoman_left == 0:
            bmoney, bpeople = blockade_fx(self.turn)
            _apply_fx(stats, {"money": bmoney, "people": bpeople})
        if self.prisoners_held:
            stats["money"] -= PRISONER_UPKEEP

        # 3. fixed event. The prisoner pause (T92-93, prisoners held) skips
        # the whole event fx -- the offensive pauses, the blockade (step 2)
        # and the upkeep above do not.
        event = EVENTS[self.turn - 1]
        paused = self.turn in (92, 93) and self.prisoners_held
        if paused:
            self.event_paused = True
        elif event["fx"] == "cannon":
            if stats["coast"] >= 3:
                _apply_fx(stats, cannon_good_fx(stats["coast"]))
            else:
                _apply_fx(stats, {"army": -4, "people": -3, "coast": -1})
        elif event["fx"] == "bombard":
            # Aug 1804 bombardments: shore batteries blunt them.
            if stats["coast"] >= 3:
                _apply_fx(stats, {"army": -1, "people": -1})
            else:
                _apply_fx(stats, {"army": -3, "people": -3})
        elif event["fx"] == "philadelphia":
            # T91: Philadelphia grounds iff post-action coast >= 3.
            if stats["coast"] >= 3:
                if choice.get("prisoner"):
                    self.prisoners_held = True
                    self.prisoner_turn = self.turn
                    self.philadelphia_outcome = "captured"
                    self.card_event = "prisoner_taken"
                else:
                    self.philadelphia_outcome = "grounded_declined"
            else:
                _apply_fx(stats, {"army": -2})
                self.philadelphia_outcome = "escaped"
        elif event["fx"] == "derna":
            # T145: Derna resolution (see module header for the exact rules).
            if self.derna >= DERNA_HOLD:
                _apply_fx(stats, {"people": 2})
                self.derna_outcome = "held"
            else:
                self.derna_lost = True
                if self.lure_armed:
                    _apply_fx(stats, {"people": 5, "army": 3, "diplo": 5})
                    self.trap_triggered = True
                    self.derna_outcome = "trap"
                elif stats["army"] >= DERNA_ARMY_SURVIVE:
                    _apply_fx(stats, {"people": -8, "army": -5})
                    self.capital_threatened = True
                    self.derna_outcome = "fell_survived"
                else:
                    self.derna_outcome = "fell_defeat"
                    self._derna_defeat = True
            self.card_event = "derna_" + self.derna_outcome
        elif event["fx"] == "treaty":
            # T149: treaty income lands before grading / the failure check.
            if self.prisoners_held:
                stats["money"] += RANSOM_TREATY
            if self.trap_triggered:
                stats["money"] += FAVORABLE_TREATY_MONEY
        else:
            _apply_fx(stats, event["fx"])
        # Capital threatened (Derna fell, army held the capital): Hamet
        # advances on Tripoli, extra -2 people per turn T146-148.
        if self.capital_threatened and self.turn in (146, 147, 148):
            _apply_fx(stats, {"people": -2})
        # v2.1 event choices (event layer only; the base event fx above
        # settles as usual in both branches). T7 B pays 3 money for +2
        # people (information only); T8 B skips the clue. Affordability
        # and the T8-after-T7-B ban are enforced up front in
        # validate_choice, so this only applies the effects.
        if self.turn == 7:
            self.t7_event = choice.get("t7_event", "A")
            if self.t7_event == "B":
                _apply_fx(stats, T7_EVENT_COST)
        elif self.turn == 8:
            self.t8_event = choice.get("t8_event", "A")
        if event["clue"] and not (self.turn == 8 and self.t8_event == "B"):
            self.clues = min(4, self.clues + 1)
        # v2.3-149: first ransom offer at T95. Accepting pays +10 money and
        # releases the prisoners (chain ends); refusing (default) forgoes
        # the +10 and keeps the bargaining chip.
        if self.turn == RANSOM_TURN and self.prisoners_held:
            self.ransom_choice = choice.get("ransom", "refuse")
            if self.ransom_choice == "accept":
                stats["money"] += RANSOM_FIRST
                self.prisoners_held = False
                self.card_event = "ransom_accepted"
            else:
                self.card_event = "ransom_refused"

        # 4. failure check on raw, unclamped values, in fixed order.
        # v2.1 rescue (绝境求生): once per game, a money/people collapse
        # is intercepted instead of ending the game -- the game continues
        # from the worst survivable state (see apply_rescue). Army/diplo
        # collapse is not rescuable, and a second collapse ends the game.
        # The rescue costs no action points, changes no action/event
        # already played, and does not roll the turn back; a rescued money
        # of 0 still counts as a shortfall at settlement (see grade()).
        # Derna defeat (step 3) is not rescuable either. v2.2/v2.3-149:
        # no rescue on the final turn (now T149) -- a final-turn collapse
        # ends the game directly, because after T149 there is no turn left
        # to live.
        failed = None
        if self._derna_defeat:
            failed = "derna"
        elif stats["money"] < 0:
            failed = "money"
        elif stats["people"] <= 0:
            failed = "people"
        elif stats["army"] < 0:
            failed = "army"
        elif stats["diplo"] < 0:
            failed = "diplo"
        if failed is not None:
            rescued = False
            if (failed in ("money", "people") and not self.rescue_used
                    and stats["army"] >= 0 and stats["diplo"] >= 0
                    and self.turn < NUM_TURNS):
                detail = apply_rescue(stats)
                self.rescue_used = True
                self.rescue_turn = self.turn
                self.rescue_detail = detail
                self.rescue_this_turn = {"turn": self.turn, **detail}
                rescued = True
            if not rescued:
                self.over = True
                self.fail_reason = FAIL_MESSAGES[failed]
                self.fail_turn = self.turn
                self._commit_turn(stats, choice, chosen_ids)
                return

        # 5. clamp (coast too), decrement Ottoman relief, then settle on
        # turn 149.
        stats["money"] = max(0, min(100, stats["money"]))
        stats["people"] = max(0, min(100, stats["people"]))
        stats["army"] = max(0, min(100, stats["army"]))
        stats["diplo"] = max(0, min(100, stats["diplo"]))
        stats["coast"] = max(0, min(5, stats["coast"]))
        if self.ottoman_left > 0:
            self.ottoman_left -= 1

        if self.turn >= NUM_TURNS:
            self.over = True
            self.settlement = grade(
                stats["money"], stats["people"], stats["army"], stats["diplo"]
            )
            self.epilogue = epilogue_outcome(
                stats["army"], stats["diplo"],
                choice.get("epilogue", "capture"))

        self._commit_turn(stats, choice, chosen_ids)
        self.turn += 1

    def _commit_turn(self, stats, choice, chosen_ids):
        self.money = stats["money"]
        self.people = stats["people"]
        self.army = stats["army"]
        self.diplo = stats["diplo"]
        self.coast = stats["coast"]
        self.history.append({
            "turn": self.turn,
            "chart": self.chart_this_turn,
            "internal": chosen_ids["internal"],
            "military": chosen_ids["military"],
            "diplo": chosen_ids["diplo"],
            "probe_collapsed": self.probe_collapsed,
            # End-of-turn stats use end_* keys: a plain "diplo" key here
            # would collide with (and overwrite) the diplo action id above.
            "end_money": stats["money"],
            "end_people": stats["people"],
            "end_army": stats["army"],
            "end_diplo": stats["diplo"],
            "end_coast": stats["coast"],
            "end_clues": self.clues,
            "collapsed": self.collapsed_info,
            "rescue": self.rescue_this_turn,
            "t7_event": self.t7_event if self.turn == 7 else None,
            "t8_event": self.t8_event if self.turn == 8 else None,
            # v2.3-149: Derna + cards (end-of-turn values).
            "end_derna": self.derna,
            "prisoners_held": self.prisoners_held,
            "ottoman_left": self.ottoman_left,
            "lure_armed": self.lure_armed,
            "ottoman_this_turn": self.ottoman_this_turn,
            "lure_this_turn": self.lure_this_turn,
            "derna_this_turn": self.derna_this_turn,
            "event_paused": self.event_paused,
            "card_event": self.card_event,
            "derna_outcome": self.derna_outcome if self.turn == DERNA_TURN else None,
            "epilogue": self.epilogue if self.turn == NUM_TURNS else None,
        })

    # -- run ---------------------------------------------------------------
    def run(self, strategy_choose, max_turns=NUM_TURNS):
        """Play up to max_turns turns using the strategy callable."""
        while not self.over and self.turn <= max_turns:
            choice = strategy_choose(self.state_for_strategy())
            self.play_turn(choice)
        return self.result()

    def result(self):
        survived = self.fail_reason is None
        rating = None
        base_rating = None
        total = None
        shortfalls = None
        settlement = self.settlement
        if survived and settlement is None:
            # Game stopped early via max_turns < NUM_TURNS: grade current stats.
            settlement = grade(self.money, self.people, self.army, self.diplo)
        if survived and settlement is not None:
            rating = settlement["rating"]
            base_rating = settlement["base_rating"]
            total = settlement["total"]
            shortfalls = settlement["shortfalls"]
        return {
            "survived": survived,
            "fail_turn": self.fail_turn,
            "fail_reason": self.fail_reason,
            "rescue_used": self.rescue_used,
            "rescue_turn": self.rescue_turn,
            "rescue_detail": self.rescue_detail,
            "rating": rating,
            "base_rating": base_rating,
            "total": total,
            "shortfalls": shortfalls,
            # v2.3-149: cards, Derna, epilogue.
            "cards": {
                "philadelphia_outcome": self.philadelphia_outcome,
                "prisoner_taken": self.prisoner_turn is not None,
                "prisoner_turn": self.prisoner_turn,
                "prisoners_held": self.prisoners_held,
                "ransom_choice": self.ransom_choice,
                "ottoman_taken": self.ottoman_taken,
                "ottoman_turn": self.ottoman_turn,
                "lure_armed": self.lure_armed,
                "lure_turn": self.lure_turn,
                "trap_triggered": self.trap_triggered,
                "derna_lost": self.derna_lost,
                "derna_outcome": self.derna_outcome,
                "capital_threatened": self.capital_threatened,
            },
            "epilogue": self.epilogue,
            "final": {
                "money": self.money,
                "people": self.people,
                "army": self.army,
                "diplo": self.diplo,
                "coast": self.coast,
                "clues": self.clues,
                "chart_used": self.chart_used,
                "chart_turn": self.chart_turn,
                "t7_event": self.t7_event,
                "t8_event": self.t8_event,
                "derna": self.derna,
                "prisoners_held": self.prisoners_held,
                "ottoman_left": self.ottoman_left,
                "lure_armed": self.lure_armed,
                "trap_triggered": self.trap_triggered,
                "derna_lost": self.derna_lost,
            },
            "action_counts": dict(self.action_counts),
            "history": [dict(entry) for entry in self.history],
        }


def predicted_coast(state, choice):
    """Coast at the T91 event step: turn-start coast + 1 iff fort is played.

    Fort is the only action that changes coast (the T17 cannon is long
    past), so this is exact. Used to judge whether the prisoner card can
    be taken at T91 (needs coast >= 3 at event time).
    """
    coast = state["coast"]
    if choice.get("military") == "fort":
        coast += 1
    return coast


def validate_choice(state, choice):
    """Validate a strategy choice against the state; raise ValueError."""
    if not isinstance(choice, dict):
        raise ValueError("choice must be a dict")
    # v2.4 rule B: the privateer unlocks at T21 -- a clearer error than
    # the generic "unknown action" the filtered list below would raise.
    if (choice.get("military") == "privateer"
            and state["turn"] < PRIVATEER_UNLOCK_TURN):
        raise ValueError(
            "'privateer' unlocks on turn %d (have turn %d)"
            % (PRIVATEER_UNLOCK_TURN, state["turn"]))
    for category in ("internal", "military", "diplo"):
        if category not in choice:
            raise ValueError("missing category %r in choice" % category)
        action_id = choice[category]
        valid_ids = [a["id"] for a in state["actions"][category]]
        if action_id not in valid_ids:
            raise ValueError(
                "unknown %s action %r (valid: %s)" % (category, action_id, valid_ids)
            )
        entry = next(a for a in state["actions"][category] if a["id"] == action_id)
        if entry["blocked"] and not entry["fallback"]:
            raise ValueError(
                "action %r in category %r is blocked on turn %d"
                % (action_id, category, state["turn"])
            )
    chart = choice.get("chart", False)
    if chart:
        stats = {
            "money": state["money"], "people": state["people"],
            "army": state["army"], "diplo": state["diplo"],
            "coast": state["coast"],
        }
        if not chart_allowed(stats, state["clues"], state["chart_used"]):
            raise ValueError(
                "chart card not allowed on turn %d" % state["turn"]
            )

    # v2.1 event choices. Default is A; B is only meaningful on its own
    # turn. T7 B needs money >= 3 at event time (predicted exactly, before
    # any state is mutated); T8 B is banned if T7 chose B.
    for turn, key in EVENT_TURNS.items():
        value = choice.get(key, "A")
        if value not in ("A", "B"):
            raise ValueError(
                "event choice %r must be 'A' or 'B', got %r" % (key, value)
            )
        if value == "B" and state["turn"] != turn:
            raise ValueError(
                "event choice %r = 'B' is only available on turn %d"
                % (key, turn)
            )
    if state["turn"] == 7 and choice.get("t7_event", "A") == "B":
        if predicted_event_money(state, choice) < 3:
            raise ValueError(
                "T7 event choice 'B' needs money >= 3 at event time"
            )
    if (state["turn"] == 8 and choice.get("t8_event", "A") == "B"
            and state.get("t7_event") == "B"):
        raise ValueError(
            "T8 event choice 'B' is not available after T7 chose 'B'"
        )

    # v2.3-149 card choices. All are optional (absent = decline) and a True
    # on the wrong turn raises, so a strategy bug fails loudly instead of
    # silently spending money it thought it spent.
    turn = state["turn"]
    if choice.get("prisoner"):
        if turn != PHILADELPHIA_TURN:
            raise ValueError(
                "'prisoner' is only available on turn %d" % PHILADELPHIA_TURN)
        if predicted_coast(state, choice) < 3:
            raise ValueError(
                "'prisoner' needs coast >= 3 at the T91 event "
                "(predicted coast %d)" % predicted_coast(state, choice))
    if choice.get("ransom", "refuse") not in ("accept", "refuse"):
        raise ValueError(
            "ransom must be 'accept' or 'refuse', got %r"
            % (choice.get("ransom"),))
    if choice.get("ransom") == "accept":
        if turn != RANSOM_TURN:
            raise ValueError(
                "'ransom' = 'accept' is only available on turn %d" % RANSOM_TURN)
        if not state.get("prisoners_held"):
            raise ValueError("'ransom' = 'accept' needs prisoners held")
    if choice.get("ottoman"):
        if not (OTTOMAN_WINDOW[0] <= turn <= OTTOMAN_WINDOW[1]):
            raise ValueError(
                "'ottoman' is only available on turns %d-%d" % OTTOMAN_WINDOW)
        if not state.get("prisoners_held"):
            raise ValueError("'ottoman' needs the prisoner card first")
        if state.get("ottoman_taken"):
            raise ValueError("'ottoman' can only be taken once per game")
        if state.get("ottoman_left", 0) > 0:
            raise ValueError("'ottoman' is already active")
        if state["money"] < OTTOMAN_TRIBUTE:
            raise ValueError(
                "'ottoman' needs money >= %d for the tribute (have %d)"
                % (OTTOMAN_TRIBUTE, state["money"]))
        if state["people"] < OTTOMAN_SUPPORT_MIN:
            raise ValueError(
                "'ottoman' needs people >= %d (have %d)"
                % (OTTOMAN_SUPPORT_MIN, state["people"]))
    if choice.get("lure_arm"):
        if not (LURE_ARM_TURNS[0] <= turn <= LURE_ARM_TURNS[1]):
            raise ValueError(
                "'lure_arm' is only available on turns %d-%d" % LURE_ARM_TURNS)
        if not state.get("prisoners_held"):
            raise ValueError("'lure_arm' needs the prisoner card first")
        if state.get("lure_armed"):
            raise ValueError("'lure_arm' can only be armed once per game")
    if choice.get("derna_reinforce"):
        if not (DERNA_REINFORCE_TURNS[0] <= turn <= DERNA_REINFORCE_TURNS[1]):
            raise ValueError(
                "'derna_reinforce' is only available on turns %d-%d"
                % DERNA_REINFORCE_TURNS)
        if state.get("derna", 0) >= 5:
            raise ValueError("'derna_reinforce' needs Derna defense < 5")
    if choice.get("epilogue", "capture") not in ("capture", "release"):
        raise ValueError(
            "epilogue must be 'capture' or 'release', got %r"
            % (choice.get("epilogue"),))
    # The epilogue choice is only read on the treaty turn (T149); passing
    # it earlier is ignored, not an error.


def run_game(strategy_choose, seed=None):
    """Run one game with a fresh Game seeded with `seed` (or unseeded)."""
    rng = random.Random(seed) if seed is not None else random.Random()
    game = Game(rng=rng)
    return game.run(strategy_choose)


def _builtin_random_strategy(state):
    """Uniform random legal action per category; chart 50% when allowed."""
    choice = {}
    for category in ("internal", "military", "diplo"):
        options = [a for a in state["actions"][category]
                   if not a["blocked"] or a["fallback"]]
        choice[category] = random.choice(options)["id"]
    stats = {
        "money": state["money"], "people": state["people"],
        "army": state["army"], "diplo": state["diplo"],
        "coast": state["coast"],
    }
    if chart_allowed(stats, state["clues"], state["chart_used"]) and random.random() < 0.5:
        choice["chart"] = True
    else:
        choice["chart"] = False
    return choice


def load_strategy(path):
    """Load a strategy module from `path` (or return the builtin random one)."""
    if path == "random":
        return _builtin_random_strategy
    if not os.path.isfile(path):
        raise FileNotFoundError("strategy file not found: %s" % path)
    module_name = os.path.splitext(os.path.basename(path))[0]
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise ImportError("cannot load strategy module from %s" % path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if not hasattr(module, "choose") or not callable(module.choose):
        raise AttributeError(
            "strategy module %s does not define a callable 'choose'" % path
        )
    return module.choose


def _cli(argv=None):
    parser = argparse.ArgumentParser(
        description="Tripoli-level simulator for 《向美国复仇》"
    )
    parser.add_argument("--strategy", required=True,
                        help="strategy module path or 'random'")
    parser.add_argument("--games", type=int, default=1)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--csv", default=None)
    parser.add_argument("--json", default=None)
    args = parser.parse_args(argv)

    # Seed the module-level RNG so the builtin "random" strategy is
    # reproducible for a given --seed (probe collapse uses a separate
    # per-game Random(seed) inside run_game).
    random.seed(args.seed)

    try:
        strategy = load_strategy(args.strategy)
    except Exception as exc:
        sys.stderr.write("error loading strategy: %s\n" % exc)
        return 1

    games_detail = []
    survived_count = 0
    fail_reasons = {}
    ratings = {}
    totals = []
    action_ids = []
    seen = set()
    for category in ("internal", "military", "diplo"):
        for action in ACTIONS[category]:
            if action["id"] not in seen:
                seen.add(action["id"])
                action_ids.append(action["id"])
    # v2.3-149: card / Derna / epilogue aggregates across games.
    card_counts = {"prisoner_taken": 0, "ottoman_taken": 0, "lure_armed": 0,
                   "trap_triggered": 0, "derna_held": 0, "derna_lost": 0,
                   "ransom_accepted": 0}
    epilogue_ships = {}
    fail_turns = []

    for i in range(args.games):
        seed = args.seed + i
        try:
            result = run_game(strategy, seed=seed)
        except ValueError as exc:
            sys.stderr.write(
                "error in game %d (seed %d): strategy made an illegal choice: %s\n"
                % (i, seed, exc)
            )
            return 2
        result["game"] = i
        result["seed"] = seed
        games_detail.append(result)
        cards = result.get("cards", {})
        if cards.get("prisoner_taken"):
            card_counts["prisoner_taken"] += 1
        if cards.get("ottoman_taken"):
            card_counts["ottoman_taken"] += 1
        if cards.get("lure_armed"):
            card_counts["lure_armed"] += 1
        if cards.get("trap_triggered"):
            card_counts["trap_triggered"] += 1
        if cards.get("derna_outcome") == "held":
            card_counts["derna_held"] += 1
        if cards.get("derna_lost"):
            card_counts["derna_lost"] += 1
        if cards.get("ransom_choice") == "accept":
            card_counts["ransom_accepted"] += 1
        epi = result.get("epilogue")
        if epi is not None:
            key = epi["ships_kept"]
            epilogue_ships[key] = epilogue_ships.get(key, 0) + 1
        if result["survived"]:
            survived_count += 1
            ratings[result["rating"]] = ratings.get(result["rating"], 0) + 1
            totals.append(result["total"])
        else:
            reason = result["fail_reason"] or "unknown"
            fail_reasons[reason] = fail_reasons.get(reason, 0) + 1
            fail_turns.append(result["fail_turn"])

    total_sum = sum(totals)
    fail_turns.sort()
    summary = {
        "strategy": args.strategy,
        "games": args.games,
        "seed": args.seed,
        "survived": survived_count,
        "failed": args.games - survived_count,
        "fail_reasons": fail_reasons,
        "fail_turn_median": (fail_turns[len(fail_turns) // 2]
                             if fail_turns else None),
        "ratings": ratings,
        "total_sum": total_sum,
        "total_min": min(totals) if totals else None,
        "total_max": max(totals) if totals else None,
        "total_mean": (total_sum / len(totals)) if totals else None,
        "best_total": max(totals) if totals else None,
        "card_counts": card_counts,
        "epilogue_ships_kept": {str(k): v for k, v in
                                sorted(epilogue_ships.items())},
        "games_detail": games_detail,
    }

    json_text = json.dumps(summary, ensure_ascii=False, indent=2)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as handle:
            handle.write(json_text + "\n")
    print(json_text)

    if args.csv:
        with open(args.csv, "w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            header = ["game", "seed", "survived", "fail_turn", "fail_reason",
                      "rescue_used", "rescue_turn",
                      "rating", "base_rating", "total", "money", "people",
                      "army", "diplo", "coast", "clues", "chart_used",
                      "chart_turn", "derna", "prisoner_taken",
                      "ottoman_taken", "lure_armed", "trap_triggered",
                      "derna_outcome", "epilogue_ships_kept",
                      "epilogue_bonus"]
            header.extend(action_ids)
            writer.writerow(header)
            for result in games_detail:
                row = [
                    result["game"], result["seed"], result["survived"],
                    result["fail_turn"], result["fail_reason"] or "",
                    result["rescue_used"], result["rescue_turn"] or "",
                    result["rating"] or "", result["base_rating"] or "",
                    result["total"] if result["total"] is not None else "",
                    result["final"]["money"], result["final"]["people"],
                    result["final"]["army"], result["final"]["diplo"],
                    result["final"]["coast"], result["final"]["clues"],
                    result["final"]["chart_used"], result["final"]["chart_turn"],
                    result["final"]["derna"],
                    result["cards"]["prisoner_taken"],
                    result["cards"]["ottoman_taken"],
                    result["cards"]["lure_armed"],
                    result["cards"]["trap_triggered"],
                    result["cards"]["derna_outcome"] or "",
                    (result["epilogue"]["ships_kept"]
                     if result["epilogue"] is not None else ""),
                    (result["epilogue"]["bonus"]
                     if result["epilogue"] is not None else ""),
                ]
                for action_id in action_ids:
                    row.append(result["action_counts"].get(action_id, 0))
                writer.writerow(row)
    return 0


if __name__ == "__main__":
    sys.exit(_cli())
