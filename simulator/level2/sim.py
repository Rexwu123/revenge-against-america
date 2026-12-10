"""Exact simulator for the Tecumseh level (level 2) of 《向美国复仇》.

Design doc: DESIGN.md §四 (v2.5). Level-1 engine structure copied
(simulator/sim.py, Tripoli v2.4-p21); all level-2 rules are new.

Opening: money 30 / people 55 / army 30 / diplo 35. NUM_TURNS = 73,
T1 = 1811-10-08, +10 days/turn. T73 covers 1813-09-27..10-06, so the
Battle of the Thames (1813-10-05) falls in the final turn. Win = survive
T73 (Thames) with the alliance intact; the Detroit epilogue is a coda
(compressed into the T73 choice, exactly as level 1 compresses its
T150-153 epilogue into the T149 choice -- the prototype renders the
coda as 4 narrative turns T74-77, which do not change the grade).

Turn order (mirrors level 1): (0) card plays (alliance / muskets /
prohibition -- one-off spends, none of them an action point); (1) three
actions internal -> military -> diplo, with per-action overflow
conversion; (2) whiskey: white traders sell whiskey every turn
(people -3, army -1) UNLESS the player took the ban action this turn
or the prohibition card is active (then people +3, army stable, and
the card costs -5 money/turn maintenance); (3) fixed event (base
10-turn cycle + dated anchors + the T4 Tippecanoe / T12 bribe / T32
Detroit-eve / T58 Fort Meigs / T73 Thames markers, the alliance
join-bonus every 4 turns after the alliance, the British demands every
10 turns after the muskets, and the alliance-collapse check);
(4) failure check on RAW unclamped values, with the once-per-game
rescue (绝境求生) intercepting a money/people collapse -- banned on
the final turn T73, as level 1 bans it on T149; Thames defeat and
army/diplo collapse are not rescuable; (5) clamp, then settle on
turn 73 (the epilogue choice is applied at settlement and never
changes the total or rating).

Sub-progress (0-5 scale, like level 1 coast): 先知镇防御 defense,
starts 2. Tippecanoe at T4 is defense-gated (>= 3 holds the town).
Tribes contacted counts contact_tribe actions (card 1 needs >= 3).

Cards (DESIGN.md §四, locked):
1. 部落联盟: needs tribes >= 3, people >= 50, bribe refused (T12).
   Cost -8 money. Effect army +20, people +15, then a new tribe joins
   every 4 turns (+2 army, +1 people).
2. 英国火枪: needs alliance taken, British contacted (contact_british
   at least once), money >= 12, people >= 50. Cost -12 money, -5 diplo.
   Effect army +25. Afterwards Britain demands something every 10
   turns (diplo -2).
3. 禁酒令 (hidden): needs alliance taken, prophet won
   (win_prophet at least once), people >= 55. Cost -6 money. Effect:
   prohibition auto-applies every turn (people +3, army stable,
   -5 money/turn maintenance), no internal action spent -- one extra
   action point per turn, effectively. The manual ban action is then
   locked (redundant).

Fur trade is the tax of this level: yield declines as the war disrupts
trade (T1-24: 7, T25-48: 4, T49+: 2).

# v2.9 difficulty tightening (2026-12-08, Kurt approved): the level was
# too easy -- 8 steady strategies 5000/5000 (100%) in run_all_5k, and
# 70000/70000 in the 1M re-run; reasonable-play survival target 30%-50%
# not met. Loosest holes, all numbers only (card prerequisites, Thames
# gates and the epilogue rules are untouched):
#   - fur yield 7/5/3 -> 7/4/2: the money engine was fine early and
#     fat late; the cut is mid/late only (~49 money over 73 turns) so
#     the early card rush still works.
#   - whiskey people -2 -> -3: patrol (+2 people) used to single-handedly
#     cover the whiskey drain, which is exactly why the level played
#     itself; at -3 the player must also ban or take the prohibition
#     card, and the no-prohibition route pays every turn. This is the
#     one lever that taxes people instead of money. Note from the v3
#     probe: the no-card and bribe routes die of MONEY at T73 (they pay
#     for whiskey with ban/relief turns) -- whiskey kills through the
#     wallet, not directly through people.
#   - raid money is UNCHANGED at +2 in v5 (v4 tried +1 and overshot:
#     the v4 probe came back 0/30,000 -- the raid cut killed all five
#     v3 survivors, whose money paths all run within ~30-40 of zero).
#     Levy money (+5) is unchanged.
#   - prohibition maintenance -3 -> -4 -> -5 (v5, v6): the v3 probe
#     landed at 5/8 steady strategies surviving (62.5%) with the
#     survivors ending on money 29-44; -4 cost the two
#     prohibition-takers ~20 money (their slack fell to 9, totals
#     336/338 -> 302) but did not kill them -- the scripts adapt
#     (levy triggers, later card timing), so the naive "-1 x 55 turns
#     = -55" never materialises. -5 is sized to finish the job:
#     another ~20 money off the two prohibition-takers (slack 9)
#     should kill exactly them and land pooled survival at 3/8 =
#     37.5%. The card is still good value at -5 (the freed fur slot
#     earns +7/+4/+2 across the fur segments, and +3 people/turn is
#     the only thing that stops the whiskey bleed). Honest caveat, to
#     be checked against the beam: this lever kills the two
#     highest-total v2.5 scripts first -- the scripts are stale
#     (written for v2.5 numbers, they pay -26 for cards on a rotation
#     that no longer fits), and the beam is the arbiter of whether the
#     card path itself still wins. If the beam's best route still takes
#     all three cards, the design is sound and the scripts are just
#     stale; if the beam goes no-card, this lever is wrong and the
#     package must be rethought.
#   - v1 of this package (fur 5/4/2, raid 0, whiskey -3) OVERSHOT and
#     was discarded: beam w5k emptied at T57, money-objective beam at
#     T59 -- the post-prohibition economy went flat so the early bleed
#     was never repaid.
#   - v2 (fur 6/4/3, raid +1, levy +3, whiskey -3) ALSO OVERSHOT and
#     was discarded: beam w5k reached T73 but only with a degenerate
#     no-card route (best total 237, people 1, bribe accepted), and
#     run_all 75,000 games came back 0/75,000 -- every strategy died of
#     money, steady_rotation deterministically at T20 after paying -26
#     for the three cards. Lesson: the early game is balanced on a
#     knife's edge (the card rush just barely works), so income cuts
#     must NOT touch the early game; v3 cuts mid/late money and taxes
#     people instead, with early income (fur 7, raid +2, levy +5)
#     fully intact.

# v2.10 turn-varying actions (2026-12-09 pilot, replication of level 1
# v2.8): 5 chapters (T1-4 frozen); one new action (ambush, T26-37,
# strictly weaker than raid) + one lock window (raid T30-33); three
# one-number weakenings (patrol people +2->+1 from T38, drill army
# +5->+4 and relief people +6->+5 from T58) with matching renames.
# No decay rule (defense only matters at T4). Cards, opening, fur,
# base costs and the rescue are untouched. Only one new action: a
# second usable one cannot be built without a second lock window or
# changing the capped-stat fallback rule (see balance report).
# Implementation: window constants + action_unlocked /
# action_display_name / effective_fx above; beam.py legality mirrors
# action_unlocked; the prototype engine mirrors all three functions.

Standard library only. Strategies are plain modules exposing
choose(state), exactly as in level 1.
"""

import argparse
import csv
import datetime
import importlib.util
import json
import os
import random
import sys

INITIAL = {"money": 30, "people": 55, "army": 30, "diplo": 35}
NUM_TURNS = 73

ACTIONS = {
    "internal": [
        {"id": "fur", "name": "毛皮贸易", "fx": {"money": 8}},
        {"id": "ban", "name": "禁酒", "fx": {"money": -4, "people": 3}},
        {"id": "relief", "name": "分粮赈济", "fx": {"money": -5, "people": 6}},
        {"id": "levy", "name": "向部落征粮", "fx": {"money": 5, "people": -3}},
        {"id": "stock", "name": "屯粮备战", "fx": {"money": -4, "army": 2, "people": 2}},
    ],
    "military": [
        {"id": "ambush", "name": "截击赫尔辎重",
         "fx": {"money": 1, "army": 1, "people": -1}},
        {"id": "drill", "name": "操练战士", "fx": {"money": -5, "army": 5}},
        {"id": "recruit", "name": "招募战士", "fx": {"money": -6, "army": 6, "people": -2}},
        {"id": "patrol", "name": "巡逻村寨", "fx": {"money": -4, "army": 3, "people": 2}},
        {"id": "raid", "name": "袭扰美军补给", "fx": {"money": 2, "army": 2, "people": -1}},
        {"id": "fortify", "name": "加固先知镇", "fx": {"money": -5, "army": 2, "defense": 1}},
    ],
    "diplo": [
        {"id": "tribe", "name": "联络部落", "fx": {"money": -3, "diplo": 4, "people": 2}},
        {"id": "british", "name": "联络加拿大英军", "fx": {"money": -4, "diplo": 5}},
        {"id": "prophet", "name": "争取先知支持", "fx": {"money": -3, "diplo": 3, "people": 2}},
        {"id": "probe", "name": "试探美国议价", "fx": {"money": -2, "diplo": 2, "people": -2}},
    ],
}

# ---------------------------------------------------------------------------
# Events. Turn dates (T1 = 1811-10-08, +10 days/turn, verified with
# `date -d`): T4 1811-11-07 Tippecanoe (EXACT), T12 1812-01-26 US bribe,
# T26 1812-06-14 (war declared Jun 18, in-turn), T28 1812-07-04 (Hull
# invades Jul 12, in-turn), T32 1812-08-13 (Detroit Aug 16, in-turn),
# T38 1812-10-12 (Queenston Oct 13, in-turn), T57 1813-04-20 (York
# burned Apr 27, in-turn), T58 1813-04-30 (Fort Meigs May 1, in-turn),
# T71 1813-09-07 (Lake Erie Sep 10, in-turn), T73 1813-09-27 (Thames
# Oct 5, in-turn) = final turn.
#
# Base cycle: a 10-turn cycle, indexed by (turn - 1) % 10. Every effect
# is +/-1-2; net per 10 turns is money 0, people -2. The whiskey drain
# (step 2, people -2 / army -1 per turn) is the main recurring pressure
# and is NOT part of the cycle.
# ---------------------------------------------------------------------------
BASE_CYCLE = [
    {},                                  # 0 quiet
    {"people": -1},                      # 1 hardship
    {"money": -1},                       # 2 trade disruption
    {},                                  # 3 quiet
    {"people": -2},                      # 4 hardship
    {"money": 1},                        # 5 small trade
    {},                                  # 6 quiet
    {"people": -1},                      # 7 hardship
    {},                                  # 8 quiet
    {"people": 1},                       # 9 festival / respite
]

ANCHOR_EVENTS = {
    26: {"diplo": -2, "people": -1},   # US declares war (Jun 18, 1812)
    28: {"army": -1, "people": -1},    # Hull invades Canada (Jul 12)
    38: {"diplo": 2, "army": -1},      # Queenston Heights (Oct 13)
    57: {"diplo": -2},                 # York burned (Apr 27, 1813)
    71: {"army": -2, "people": -2, "diplo": -2},  # Lake Erie lost (Sep 10)
}

TIPPECANOE_TURN = 4
BRIBE_TURN = 12
DETROIT_EVE_TURN = 32
MEIGS_TURN = 58
THAMES_TURN = 73  # == NUM_TURNS


def _build_events():
    events = []
    for turn in range(1, NUM_TURNS + 1):
        if turn == TIPPECANOE_TURN:
            events.append({"fx": "tippecanoe", "clue": False})
        elif turn == BRIBE_TURN:
            events.append({"fx": "bribe", "clue": False})
        elif turn == DETROIT_EVE_TURN:
            events.append({"fx": "detroit_eve", "clue": False})
        elif turn == MEIGS_TURN:
            events.append({"fx": "meigs", "clue": False})
        elif turn == THAMES_TURN:
            events.append({"fx": "thames", "clue": False})
        elif turn in ANCHOR_EVENTS:
            events.append({"fx": dict(ANCHOR_EVENTS[turn]), "clue": False})
        else:
            events.append({"fx": dict(BASE_CYCLE[(turn - 1) % 10]),
                           "clue": False})
    return events


EVENTS = _build_events()

# ---------------------------------------------------------------------------
# Cards, Tippecanoe, Thames, epilogue. All numbers are stated here and
# nowhere else.
#
# Alliance (部落联盟): prerequisites tribes >= 3, people >= 50,
# bribe_refused. Cost ALLIANCE_COST = 8 money. Effect army +20,
# people +15; then every ALLIANCE_JOIN_EVERY = 4 turns a new tribe
# joins (+2 army, +1 people). If people <= ALLIANCE_BREAK_PEOPLE (15)
# at end of a turn while the alliance holds, the alliance breaks
# (army -10, people -5, cannot be retaken).
#
# Muskets (英国火枪): prerequisites alliance taken, British contacted,
# money >= MUSKETS_COST (12), people >= 50. Cost -12 money, -5 diplo.
# Effect army +25. Every MUSKETS_DEMAND_EVERY = 10 turns afterwards
# Britain demands something (diplo -2).
#
# Prohibition (禁酒令, hidden): prerequisites alliance taken, prophet
# won, people >= 55. Cost PROHIBITION_COST = 6 money. Effect: the
# whiskey step flips to people +3 / army stable / money -5 per turn,
# with no internal action spent. The manual ban action is locked
# while the card is active.
#
# Tippecanoe (T4): defense >= TIPPECANOE_HOLD (3) holds the town
# (army -3, people -2); below 3 the town burns (army -6, people -6,
# defense -1). Not an instant loss -- historically the town DID burn
# and the movement survived.
#
# Thames (T73, final turn): survive iff army >= THAMES_ARMY (55), or
# alliance held and army >= THAMES_ARMY_ALLIANCE (45). Surviving costs
# army -5, people -3. Otherwise defeat ("泰晤士河战死", not rescuable).
#
# Epilogue ("攻占底特律", T73 settlement, one decisive choice in the
# T73 choice dict, "epilogue": "capture"/"release", default "capture"):
# batches of captured guns/supplies by final army band (<40: 0,
# 40-59: 1, 60-79: 2, >=80: 3); kept iff final diplo >=
# EPILOGUE_KEEP_DIPLO (50), else returned under pressure (kept 0).
# Each kept batch is worth EPILOGUE_BATCH_BONUS = 5, reported as a
# separate epilogue bonus -- the T73 total and rating are NOT changed
# by the epilogue.
# ---------------------------------------------------------------------------
DEFENSE_START = 2
TIPPECANOE_HOLD = 3
THAMES_ARMY = 55
THAMES_ARMY_ALLIANCE = 45
ALLIANCE_COST = 8
ALLIANCE_ARMY = 20
ALLIANCE_PEOPLE = 15
ALLIANCE_JOIN_EVERY = 4
ALLIANCE_JOIN_ARMY = 2
ALLIANCE_JOIN_PEOPLE = 1
ALLIANCE_BREAK_PEOPLE = 15
ALLIANCE_BREAK_ARMY = 10
ALLIANCE_BREAK_PEOPLE_HIT = 5
MUSKETS_COST = 12
MUSKETS_DIPLO_COST = 5
MUSKETS_ARMY = 25
MUSKETS_DEMAND_EVERY = 10
MUSKETS_DEMAND_DIPLO = 2
PROHIBITION_COST = 6
PROHIBITION_MAINTENANCE = 5
EPILOGUE_KEEP_DIPLO = 50
EPILOGUE_BATCH_BONUS = 5
EPILOGUE_ARMY_BANDS = ((80, 3), (60, 2), (40, 1))  # army >= X -> batches

# ---------------------------------------------------------------------------
# Turn-varying actions (replication of level 1 v2.8, 2026-12-09 pilot).
# Only this layer changes; opening, fur, base costs, cards and the
# rescue are untouched. Chapter 1 (T1-4) is frozen; the epilogue is
# untouched; no decay rule (defense only matters at T4, which is
# frozen -- a decay rule after T4 would punish a stat with no later
# use, so per the standard it is not added).
#
# Chapters (historical anchors):
#   1  T1-4   先知镇与提佩卡诺 (FROZEN)
#   2  T5-25  招募盟友与美国收买 (T12 bribe inside)
#   3  T26-37 宣战、入侵与底特律 (T26 war, T28 Hull, T32 Detroit-eve)
#   4  T38-57 昆斯顿与约克被烧 (T38 Queenston, T57 York)
#   5  T58-73 梅格斯堡、伊利湖与泰晤士河 (T58 Meigs, T71 Erie, T73 Thames)
#
# Layer 1 -- one new action + one lock window (only one new action:
# a second usable one cannot be built without a second lock window
# or changing the capped-stat fallback rule -- diplo/internal
# substitutes are dominated by prophet/fur/levy on every state of
# the optimal route, so they would sit at 0 uses; see the balance
# report for the full reasoning):
#   - "ambush" (截击赫尔辎重, military, T26-37): fx +1/+1/-1,
#     strictly weaker than raid (+2/+2/-1). 1812-08-05 Brownstown and
#     1812-08-09 Maguaga: Tecumseh twice ambushed Hull's supply
#     columns, but the haul was small -- never as good as raiding
#     the supply line proper. Prepended to the military list so it
#     is the fallback while raid is locked.
#   - raid locked T30-33 (4 turns): Hull bottled himself up in
#     Detroit and the Americans stopped sending supply columns out,
#     so there was nothing to raid. Raid is not a card prerequisite.
# Layer 2 -- one number each, windows >= 10 turns, non-economic first:
#   - patrol people +2 -> +1, T38-57: after Queenston the Americans
#     pushed deep inland, patrols dared not range out and one patrol
#     no longer reassured the villages.
#   - drill army +5 -> +4, T58-73: after Lake Erie was lost and the
#     British talked of retreat, raw recruits had no heart for drill.
#   - relief people +6 -> +5, T58-73: York burned and the supply
#     line stretched, the same money bought fewer mouths fed.
# Layer 3 -- renames follow the number changes, restored outside:
#   patrol -> 村口巡逻 (T38-57); drill -> 败退中的操练 (T58-73);
#   relief -> 粮见底的赈济 (T58-73).
# ---------------------------------------------------------------------------
CHAPTERS = (
    (1, 4, "先知镇与提佩卡诺"),
    (5, 25, "招募盟友与美国收买"),
    (26, 37, "宣战、入侵与底特律"),
    (38, 57, "昆斯顿与约克被烧"),
    (58, 73, "梅格斯堡、伊利湖与泰晤士河"),
)
AMBUSH_START = 26
AMBUSH_END = 37
RAID_LOCK_START = 30
RAID_LOCK_END = 33
PATROL_WEAK_START = 38
PATROL_WEAK_END = 57
DRILL_WEAK_START = 58
DRILL_WEAK_END = 73
RELIEF_WEAK_START = 58
RELIEF_WEAK_END = 73


def chapter_name(turn):
    """Chapter name for a turn (T1-73)."""
    for start, end, name in CHAPTERS:
        if start <= turn <= end:
            return name
    return ""

_START_DATE = datetime.date(1811, 10, 8)


def turn_date(turn):
    """Calendar date (ISO) of the first day of `turn` (T1 = 1811-10-08)."""
    return _START_DATE + datetime.timedelta(days=10 * (turn - 1))


def epilogue_outcome(army, diplo, choice):
    """Deterministic epilogue: army sets the scale, diplo keeps the result.

    choice "capture" (default) attempts to take Detroit; "release" lets
    it go (0 batches, 0 bonus). Batches captured by final army band;
    kept iff final diplo >= EPILOGUE_KEEP_DIPLO. Bonus is reported
    separately and never changes the T73 total or rating.
    """
    if choice != "capture":
        return {"choice": choice, "batches_captured": 0, "batches_kept": 0,
                "bonus": 0, "label": "放走底特律"}
    batches = 0
    for threshold, count in EPILOGUE_ARMY_BANDS:
        if army >= threshold:
            batches = count
            break
    kept = batches if diplo >= EPILOGUE_KEEP_DIPLO else 0
    if batches == 0:
        label = "无功而返"
    elif kept == batches:
        label = {3: "缴获大批枪炮补给", 2: "缴获两批枪炮补给",
                 1: "缴获一批枪炮补给"}[batches]
    else:
        label = "到手又丢了"
    return {"choice": choice, "batches_captured": batches,
            "batches_kept": kept,
            "bonus": EPILOGUE_BATCH_BONUS * kept, "label": label}

FAIL_REASONS = ["money", "people", "army", "diplo", "thames"]
FAIL_MESSAGES = {
    "money": "国库见底",
    "people": "民心崩盘",
    "army": "军无战心",
    "diplo": "举世皆敌",
    "thames": "泰晤士河战死",
}
RATING_TIERS = ["根基不稳", "勉强稳住", "根基已固"]

# Rating lines, set by the beam search (best no-shortfall total x 85%/70%,
# the same method level 1 used for its 208/172 and 339/279 lines).
# v2.10 beam (width 5000/10000): best no-shortfall total 358 (w10k;
# w5k 355), ending 62/99/97/100 with all three cards (alliance T13,
# muskets T14, prohibition T45), so solid = floor(358 x 85%) = 304,
# steady = floor(358 x 70%) = 250. v2.9 was 305/251 off a 359 beam.
# test_replay asserts these values.
RATING_SOLID = 304
RATING_STEADY = 250


def fur_yield(turn):
    """Fur-trade money gain for the given turn (1-indexed)."""
    if turn <= 24:
        return 7
    if turn <= 48:
        return 4
    return 2


_FX_BY_ID = {}
for _cat_actions in ACTIONS.values():
    for _a in _cat_actions:
        _FX_BY_ID[_a["id"]] = _a["fx"]


def effective_fx(action_id, turn):
    """Return a fresh copy of the action's fx for this turn.

    Fur is substituted by segment (7/4/2). Turn-varying windows
    (replication of level 1 v2.8) change exactly one number each;
    outside the window the base fx applies.
    """
    base = _FX_BY_ID.get(action_id)
    if base is None:
        raise ValueError("unknown action id: %r" % (action_id,))
    if action_id == "fur":
        fx = dict(base)
        fx["money"] = fur_yield(turn)
        return fx
    fx = dict(base)
    if action_id == "patrol" and PATROL_WEAK_START <= turn <= PATROL_WEAK_END:
        fx["people"] = 1  # +2 -> +1 from T38 (Americans inland)
    if action_id == "drill" and DRILL_WEAK_START <= turn <= DRILL_WEAK_END:
        fx["army"] = 4  # +5 -> +4 from T58 (retreat, no heart for drill)
    if action_id == "relief" and RELIEF_WEAK_START <= turn <= RELIEF_WEAK_END:
        fx["people"] = 5  # +6 -> +5 from T58 (grain running out)
    return fx


def _by_id(category):
    return {action["id"]: action for action in ACTIONS[category]}


_IDS = {
    "internal": [a["id"] for a in ACTIONS["internal"]],
    "military": [a["id"] for a in ACTIONS["military"]],
    "diplo": [a["id"] for a in ACTIONS["diplo"]],
}


def overflow_keys(fx, stats):
    """Keys whose gain would push the stat OVER 100 from current stats."""
    keys = []
    if fx.get("army", 0) > 0 and stats["army"] + fx["army"] > 100:
        keys.append("army")
    if fx.get("diplo", 0) > 0 and stats["diplo"] + fx["diplo"] > 100:
        keys.append("diplo")
    return keys


def capped_keys(fx, stats):
    """Keys already AT the cap (stat >= 100) that this action would add to."""
    keys = []
    if fx.get("army", 0) > 0 and stats["army"] >= 100:
        keys.append("army")
    if fx.get("diplo", 0) > 0 and stats["diplo"] >= 100:
        keys.append("diplo")
    return keys


def action_display_name(action_id, turn):
    """Display name for an action on a turn (renames follow number
    changes; the id never changes)."""
    if action_id == "patrol" and PATROL_WEAK_START <= turn <= PATROL_WEAK_END:
        return "村口巡逻"
    if action_id == "drill" and DRILL_WEAK_START <= turn <= DRILL_WEAK_END:
        return "败退中的操练"
    if action_id == "relief" and RELIEF_WEAK_START <= turn <= RELIEF_WEAK_END:
        return "粮见底的赈济"
    for cat_actions in ACTIONS.values():
        for a in cat_actions:
            if a["id"] == action_id:
                return a["name"]
    raise ValueError("unknown action id: %r" % (action_id,))


def action_unlocked(action_id, turn, prohibition):
    """Turn/flag-gated actions: the manual ban is locked once the
    prohibition card is active (it would be redundant); the ambush
    is only available in chapter 3 (T26-37); raid is locked T30-33
    (Hull bottled up in Detroit, no supply columns to raid)."""
    if action_id == "ban" and prohibition:
        return False
    if action_id == "ambush" and not (AMBUSH_START <= turn <= AMBUSH_END):
        return False
    if action_id == "raid" and RAID_LOCK_START <= turn <= RAID_LOCK_END:
        return False
    return True


def compute_category_state(category, stats, turn, prohibition=False):
    """Compute the per-category action list with blocked/fallback flags.

    Blocked is computed once per turn from turn-start stats. fallback is
    True only for the single fallback action of an all-blocked category.
    """
    actions = []
    keys_list = []  # capped keys per action, computed once and reused below
    blocked_any = False
    for action in ACTIONS[category]:
        if not action_unlocked(action["id"], turn, prohibition):
            continue
        fx = effective_fx(action["id"], turn)
        keys = capped_keys(fx, stats)
        blocked = bool(keys)
        actions.append({"id": action["id"],
                        "name": action_display_name(action["id"], turn),
                        "fx": fx, "blocked": blocked, "fallback": False})
        keys_list.append(keys)
        if blocked:
            blocked_any = True
    if blocked_any and all(a["blocked"] for a in actions):
        # Level-2 fallback rule: largest other-gain first (what the
        # action still does after stripping the capped gains), tie ->
        # smallest capped loss. (Level 1 orders the two criteria the
        # other way and lands on the probe, a pure -2/-2 drain; stacked
        # on whiskey -2 and raid -1 that makes the game unwinnable
        # without the hidden prohibition card. Here the capped diplo
        # fallback is the prophet: -3 money, +2 people -- still costly,
        # but a real choice, and the no-prohibition path survives.)
        best = None
        for entry, keys in zip(actions, keys_list):
            fx = entry["fx"]
            capped_loss = 0
            for k in keys:
                capped_loss += fx[k]
            other_gain = 0
            for k, v in fx.items():
                if v > 0 and k not in keys:
                    other_gain += v
            candidate = (-other_gain, capped_loss, _IDS[category].index(entry["id"]), entry)
            if best is None or candidate < best:
                best = candidate
        best[3]["fallback"] = True
    return actions


def apply_rescue(stats):
    """Once-per-game rescue (绝境求生), applied at the failure check.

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


def grade(money, people, army, diplo):
    """Compute total, base rating, final rating and shortfall list."""
    total = money + people + army + diplo
    if total >= RATING_SOLID:
        base_rating = "根基已固"
    elif total >= RATING_STEADY:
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
    """Exact simulator state machine for the Tecumseh level."""

    def __init__(self, rng=None):
        self.rng = rng if rng is not None else random.Random()
        self.turn = 1
        self.money = INITIAL["money"]
        self.people = INITIAL["people"]
        self.army = INITIAL["army"]
        self.diplo = INITIAL["diplo"]
        self.defense = DEFENSE_START
        self.tribes = 0
        self.british = False
        self.prophet = False
        self.alliance = False
        self.alliance_turn = None
        self.alliance_lost = False
        self.muskets = False
        self.muskets_turn = None
        self.prohibition = False
        self.prohibition_turn = None
        self.bribe_refused = False
        self.bribe_accepted = False
        self.bribe_choice = None
        self.over = False
        self.fail_reason = None
        self.fail_turn = None
        self.history = []
        self.settlement = None
        self.action_counts = {}
        self.rescue_used = False
        self.rescue_turn = None
        self.rescue_detail = None
        self.tippecanoe_outcome = None  # T4: held/burned
        self.thames_outcome = None      # T73: survived/died
        self.epilogue = None
        self._reset_turn_stats()

    def _reset_turn_stats(self):
        self.probe_collapsed = False
        self.collapsed_info = None
        self.rescue_this_turn = None
        self.alliance_this_turn = False
        self.muskets_this_turn = False
        self.prohibition_this_turn = False
        self.ban_this_turn = False
        self.join_this_turn = False
        self.demand_this_turn = False
        self.alliance_broke_this_turn = False
        self.card_event = None
        self._thames_defeat = False

    # -- state exposed to strategies --------------------------------------
    def state_for_strategy(self):
        stats = {
            "money": self.money,
            "people": self.people,
            "army": self.army,
            "diplo": self.diplo,
            "defense": self.defense,
        }
        state = {
            "turn": self.turn,
            "date": turn_date(self.turn).isoformat(),
            "money": self.money,
            "people": self.people,
            "army": self.army,
            "diplo": self.diplo,
            "defense": self.defense,
            "tribes": self.tribes,
            "british": self.british,
            "prophet": self.prophet,
            "alliance": self.alliance,
            "alliance_turn": self.alliance_turn,
            "alliance_lost": self.alliance_lost,
            "muskets": self.muskets,
            "muskets_turn": self.muskets_turn,
            "prohibition": self.prohibition,
            "prohibition_turn": self.prohibition_turn,
            "bribe_refused": self.bribe_refused,
            "bribe_accepted": self.bribe_accepted,
            "rescue_used": self.rescue_used,
            "actions": {
                "internal": compute_category_state(
                    "internal", stats, self.turn, self.prohibition),
                "military": compute_category_state(
                    "military", stats, self.turn, self.prohibition),
                "diplo": compute_category_state(
                    "diplo", stats, self.turn, self.prohibition),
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

        Order: (0) card plays (alliance / muskets / prohibition);
        (1) three actions internal -> military -> diplo, sequentially,
        with per-action overflow conversion; (2) whiskey (skipped /
        flipped when the ban action was taken or the prohibition card
        is active); (3) fixed event (markers + base cycle + alliance
        join-bonus + British demands + alliance-collapse check);
        (4) failure check on RAW unclamped values, with the once-per-game
        rescue intercepting a money/people collapse (Thames defeat is
        not rescuable, and the rescue is banned on the final turn T73);
        (5) clamp, then settle on turn 73.
        """
        if self.over:
            raise ValueError("game already over")
        state = self.state_for_strategy()
        validate_choice(state, choice)

        self._reset_turn_stats()
        start_stats = {
            "money": self.money,
            "people": self.people,
            "army": self.army,
            "diplo": self.diplo,
            "defense": self.defense,
        }
        stats = dict(start_stats)

        # 0. card plays (step-0 spends, none of them an action point).
        if choice.get("alliance"):
            stats["money"] -= ALLIANCE_COST
            stats["army"] += ALLIANCE_ARMY
            stats["people"] += ALLIANCE_PEOPLE
            self.alliance = True
            self.alliance_turn = self.turn
            self.alliance_this_turn = True
            self.card_event = "alliance"
        if choice.get("muskets"):
            stats["money"] -= MUSKETS_COST
            stats["diplo"] -= MUSKETS_DIPLO_COST
            stats["army"] += MUSKETS_ARMY
            self.muskets = True
            self.muskets_turn = self.turn
            self.muskets_this_turn = True
            self.card_event = "muskets"
        if choice.get("prohibition"):
            stats["money"] -= PROHIBITION_COST
            self.prohibition = True
            self.prohibition_turn = self.turn
            self.prohibition_this_turn = True
            self.card_event = "prohibition"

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
                for key in capped_keys(entry["fx"], start_stats):
                    fx.pop(key, None)
            if action_id == "probe":
                draw = self.rng.random()
                if draw < 0.2:
                    fx["diplo"] = 0
                    self.probe_collapsed = True
                    self.collapsed_info = {"draw": draw}
            if action_id == "ban":
                self.ban_this_turn = True
            if action_id == "tribe":
                self.tribes += 1
            if action_id == "british":
                self.british = True
            if action_id == "prophet":
                self.prophet = True
            overflow = False
            if not is_fallback:
                overflow = bool(overflow_keys(fx, stats))
            _apply_fx(stats, fx)
            if overflow:
                stats["people"] += 1  # raw, unclamped; clamped in step 5
            self.action_counts[action_id] = self.action_counts.get(action_id, 0) + 1

        # 2. whiskey: white traders sell whiskey every turn.
        if self.prohibition:
            stats["people"] += 3
            stats["money"] -= PROHIBITION_MAINTENANCE
        elif not self.ban_this_turn:
            stats["people"] -= 3
            stats["army"] -= 1

        # 3. fixed event.
        event = EVENTS[self.turn - 1]
        if event["fx"] == "tippecanoe":
            if stats["defense"] >= TIPPECANOE_HOLD:
                _apply_fx(stats, {"army": -3, "people": -2})
                self.tippecanoe_outcome = "held"
            else:
                _apply_fx(stats, {"army": -6, "people": -6})
                stats["defense"] -= 1
                self.tippecanoe_outcome = "burned"
            self.card_event = "tippecanoe_" + self.tippecanoe_outcome
        elif event["fx"] == "bribe":
            self.bribe_choice = choice.get("bribe", "refuse")
            if self.bribe_choice == "accept":
                stats["money"] += 8
                stats["people"] -= 5
                self.bribe_accepted = True
                self.card_event = "bribe_accepted"
            else:
                stats["people"] += 2
                self.bribe_refused = True
                self.card_event = "bribe_refused"
        elif event["fx"] == "detroit_eve":
            if stats["army"] >= 45:
                _apply_fx(stats, {"people": 3, "army": 1})
                self.card_event = "detroit_eve_held"
            else:
                _apply_fx(stats, {"army": -2, "people": -2})
                self.card_event = "detroit_eve_pressed"
        elif event["fx"] == "meigs":
            if stats["army"] >= 50:
                _apply_fx(stats, {"people": 2, "army": 1})
                self.card_event = "meigs_held"
            else:
                _apply_fx(stats, {"army": -2, "people": -2})
                self.card_event = "meigs_pressed"
        elif event["fx"] == "thames":
            if stats["army"] >= THAMES_ARMY or (
                    self.alliance and stats["army"] >= THAMES_ARMY_ALLIANCE):
                _apply_fx(stats, {"army": -5, "people": -3})
                self.thames_outcome = "survived"
            else:
                self.thames_outcome = "died"
                self._thames_defeat = True
            self.card_event = "thames_" + self.thames_outcome
        else:
            _apply_fx(stats, event["fx"])
        # Alliance join-bonus: every 4th turn after the alliance, a new
        # tribe joins. (Not on the turn the alliance itself is taken --
        # that turn already paid +20/+15.)
        if (self.alliance and self.alliance_turn is not None
                and self.turn > self.alliance_turn
                and (self.turn - self.alliance_turn) % ALLIANCE_JOIN_EVERY == 0):
            stats["army"] += ALLIANCE_JOIN_ARMY
            stats["people"] += ALLIANCE_JOIN_PEOPLE
            self.join_this_turn = True
        # British demands: every 10th turn after the muskets, Britain
        # wants something (diplo -2). Not on the turn the muskets are
        # taken -- that turn already paid -5 diplo.
        if (self.muskets and self.muskets_turn is not None
                and self.turn > self.muskets_turn
                and (self.turn - self.muskets_turn) % MUSKETS_DEMAND_EVERY == 0):
            stats["diplo"] -= MUSKETS_DEMAND_DIPLO
            self.demand_this_turn = True
        # Alliance collapse: people at or below the break line while the
        # alliance holds -- the tribes walk away (army -10, people -5,
        # cannot be retaken). The failure check below still applies.
        if self.alliance and stats["people"] <= ALLIANCE_BREAK_PEOPLE:
            self.alliance = False
            self.alliance_lost = True
            stats["army"] -= ALLIANCE_BREAK_ARMY
            stats["people"] -= ALLIANCE_BREAK_PEOPLE_HIT
            self.alliance_broke_this_turn = True
            self.card_event = "alliance_broke"

        # 4. failure check on raw, unclamped values, in fixed order.
        failed = None
        if self._thames_defeat:
            failed = "thames"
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

        # 5. clamp (defense too), then settle on turn 73.
        stats["money"] = max(0, min(100, stats["money"]))
        stats["people"] = max(0, min(100, stats["people"]))
        stats["army"] = max(0, min(100, stats["army"]))
        stats["diplo"] = max(0, min(100, stats["diplo"]))
        stats["defense"] = max(0, min(5, stats["defense"]))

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
        self.defense = stats["defense"]
        self.history.append({
            "turn": self.turn,
            "internal": chosen_ids["internal"],
            "military": chosen_ids["military"],
            "diplo": chosen_ids["diplo"],
            "probe_collapsed": self.probe_collapsed,
            "end_money": stats["money"],
            "end_people": stats["people"],
            "end_army": stats["army"],
            "end_diplo": stats["diplo"],
            "end_defense": stats["defense"],
            "end_tribes": self.tribes,
            "collapsed": self.collapsed_info,
            "rescue": self.rescue_this_turn,
            "alliance": self.alliance,
            "alliance_this_turn": self.alliance_this_turn,
            "muskets": self.muskets,
            "muskets_this_turn": self.muskets_this_turn,
            "prohibition": self.prohibition,
            "prohibition_this_turn": self.prohibition_this_turn,
            "bribe": self.bribe_choice if self.turn == BRIBE_TURN else None,
            "join_this_turn": self.join_this_turn,
            "demand_this_turn": self.demand_this_turn,
            "alliance_broke_this_turn": self.alliance_broke_this_turn,
            "card_event": self.card_event,
            "tippecanoe": self.tippecanoe_outcome if self.turn == TIPPECANOE_TURN else None,
            "thames": self.thames_outcome if self.turn == THAMES_TURN else None,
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
            "cards": {
                "alliance_taken": self.alliance_turn is not None,
                "alliance_turn": self.alliance_turn,
                "alliance_lost": self.alliance_lost,
                "muskets_taken": self.muskets_turn is not None,
                "muskets_turn": self.muskets_turn,
                "prohibition_taken": self.prohibition_turn is not None,
                "prohibition_turn": self.prohibition_turn,
                "bribe_choice": self.bribe_choice,
                "bribe_refused": self.bribe_refused,
                "bribe_accepted": self.bribe_accepted,
                "tippecanoe_outcome": self.tippecanoe_outcome,
                "thames_outcome": self.thames_outcome,
            },
            "epilogue": self.epilogue,
            "final": {
                "money": self.money,
                "people": self.people,
                "army": self.army,
                "diplo": self.diplo,
                "defense": self.defense,
                "tribes": self.tribes,
                "british": self.british,
                "prophet": self.prophet,
                "alliance": self.alliance,
                "muskets": self.muskets,
                "prohibition": self.prohibition,
                "rescue_used": self.rescue_used,
            },
            "action_counts": dict(self.action_counts),
            "history": [dict(entry) for entry in self.history],
        }


def validate_choice(state, choice):
    """Validate a strategy choice against the state; raise ValueError."""
    if not isinstance(choice, dict):
        raise ValueError("choice must be a dict")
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
    turn = state["turn"]
    # Cards: all optional (absent = decline); a True on the wrong turn
    # or without the prerequisites raises, so a strategy bug fails
    # loudly instead of silently spending money it thought it spent.
    if choice.get("alliance"):
        if state.get("alliance"):
            raise ValueError("'alliance' already taken")
        if state.get("alliance_lost"):
            raise ValueError("'alliance' broke and cannot be retaken")
        if state.get("tribes", 0) < 3:
            raise ValueError(
                "'alliance' needs tribes >= 3 (have %d)" % state.get("tribes", 0))
        if state["people"] < 50:
            raise ValueError(
                "'alliance' needs people >= 50 (have %d)" % state["people"])
        if not state.get("bribe_refused"):
            raise ValueError("'alliance' needs the US bribe refused (T12)")
        if state["money"] < ALLIANCE_COST:
            raise ValueError(
                "'alliance' needs money >= %d (have %d)"
                % (ALLIANCE_COST, state["money"]))
    if choice.get("muskets"):
        if state.get("muskets"):
            raise ValueError("'muskets' already taken")
        if not state.get("alliance"):
            raise ValueError("'muskets' needs the alliance card first")
        if not state.get("british"):
            raise ValueError("'muskets' needs British contact first")
        if state["money"] < MUSKETS_COST:
            raise ValueError(
                "'muskets' needs money >= %d (have %d)"
                % (MUSKETS_COST, state["money"]))
        if state["people"] < 50:
            raise ValueError(
                "'muskets' needs people >= 50 (have %d)" % state["people"])
    if choice.get("prohibition"):
        if state.get("prohibition"):
            raise ValueError("'prohibition' already taken")
        if not state.get("alliance"):
            raise ValueError("'prohibition' needs the alliance card first")
        if not state.get("prophet"):
            raise ValueError("'prohibition' needs the prophet's support first")
        if state["people"] < 55:
            raise ValueError(
                "'prohibition' needs people >= 55 (have %d)" % state["people"])
        if state["money"] < PROHIBITION_COST:
            raise ValueError(
                "'prohibition' needs money >= %d (have %d)"
                % (PROHIBITION_COST, state["money"]))
    if choice.get("bribe", "refuse") not in ("accept", "refuse"):
        raise ValueError(
            "bribe must be 'accept' or 'refuse', got %r"
            % (choice.get("bribe"),))
    if choice.get("bribe") == "accept" and turn != BRIBE_TURN:
        raise ValueError(
            "'bribe' = 'accept' is only available on turn %d" % BRIBE_TURN)
    if choice.get("epilogue", "capture") not in ("capture", "release"):
        raise ValueError(
            "epilogue must be 'capture' or 'release', got %r"
            % (choice.get("epilogue"),))
    # The epilogue choice is only read on the final turn (T73); passing
    # it earlier is ignored, not an error.


def run_game(strategy_choose, seed=None):
    """Run one game with a fresh Game seeded with `seed` (or unseeded)."""
    rng = random.Random(seed) if seed is not None else random.Random()
    game = Game(rng=rng)
    return game.run(strategy_choose)


def _builtin_random_strategy(state):
    """Uniform random legal action per category; cards 30% when allowed."""
    choice = {}
    for category in ("internal", "military", "diplo"):
        options = [a for a in state["actions"][category]
                   if not a["blocked"] or a["fallback"]]
        choice[category] = random.choice(options)["id"]
    if (state["tribes"] >= 3 and state["people"] >= 50
            and state["bribe_refused"] and not state["alliance"]
            and not state["alliance_lost"] and state["money"] >= ALLIANCE_COST
            and random.random() < 0.3):
        choice["alliance"] = True
    if (state["alliance"] and state["british"] and not state["muskets"]
            and state["money"] >= MUSKETS_COST and state["people"] >= 50
            and random.random() < 0.3):
        choice["muskets"] = True
    if (state["alliance"] and state["prophet"] and not state["prohibition"]
            and state["money"] >= PROHIBITION_COST and state["people"] >= 55
            and random.random() < 0.3):
        choice["prohibition"] = True
    if state["turn"] == BRIBE_TURN and random.random() < 0.5:
        choice["bribe"] = "accept"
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
        description="Tecumseh-level simulator for 《向美国复仇》"
    )
    parser.add_argument("--strategy", required=True,
                        help="strategy module path or 'random'")
    parser.add_argument("--games", type=int, default=1)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--csv", default=None)
    parser.add_argument("--json", default=None)
    args = parser.parse_args(argv)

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
    card_counts = {"alliance_taken": 0, "muskets_taken": 0,
                   "prohibition_taken": 0, "tippecanoe_held": 0,
                   "tippecanoe_burned": 0, "bribe_refused": 0,
                   "bribe_accepted": 0, "thames_survived": 0}
    epilogue_batches = {}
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
        if cards.get("alliance_taken"):
            card_counts["alliance_taken"] += 1
        if cards.get("muskets_taken"):
            card_counts["muskets_taken"] += 1
        if cards.get("prohibition_taken"):
            card_counts["prohibition_taken"] += 1
        if cards.get("tippecanoe_outcome") == "held":
            card_counts["tippecanoe_held"] += 1
        if cards.get("tippecanoe_outcome") == "burned":
            card_counts["tippecanoe_burned"] += 1
        if cards.get("bribe_refused"):
            card_counts["bribe_refused"] += 1
        if cards.get("bribe_accepted"):
            card_counts["bribe_accepted"] += 1
        if cards.get("thames_outcome") == "survived":
            card_counts["thames_survived"] += 1
        epi = result.get("epilogue")
        if epi is not None:
            key = epi["batches_kept"]
            epilogue_batches[key] = epilogue_batches.get(key, 0) + 1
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
        "epilogue_batches_kept": {str(k): v for k, v in
                                  sorted(epilogue_batches.items())},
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
                      "army", "diplo", "defense", "tribes",
                      "alliance_taken", "muskets_taken", "prohibition_taken",
                      "bribe_choice", "tippecanoe_outcome", "thames_outcome",
                      "epilogue_batches_kept", "epilogue_bonus"]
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
                    result["final"]["defense"], result["final"]["tribes"],
                    result["cards"]["alliance_taken"],
                    result["cards"]["muskets_taken"],
                    result["cards"]["prohibition_taken"],
                    result["cards"]["bribe_choice"] or "",
                    result["cards"]["tippecanoe_outcome"] or "",
                    result["cards"]["thames_outcome"] or "",
                    (result["epilogue"]["batches_kept"]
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
