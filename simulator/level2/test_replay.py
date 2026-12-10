"""Replay + unit tests for the Tecumseh level (level 2) simulator.

Run: python3 test_replay.py [--beam FILE] (default: beam_w5k.json)

- Replays the beam-optimal route through sim.Game and checks the
  final totals match the beam's best_state exactly.
- Unit tests for every rule: dates, fur yield, whiskey, ban,
  prohibition card, Tippecanoe, bribe, the three cards, join-bonus,
  British demands, alliance collapse, Thames, rescue (+ T73 ban),
  epilogue bands, grading lines, the two army-gated anchors, probe
  collapse, blocked/fallback, overflow conversion.

Standard library only.
"""

import argparse
import datetime
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim

import importlib.util as _ilu
_spec = _ilu.spec_from_file_location(
    "_steady_l2", os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               "strategies", "steady_rotation.py"))
_steady = _ilu.module_from_spec(_spec)
_spec.loader.exec_module(_steady)

PASSED = []
FAILED = []


def check(name, cond, detail=""):
    if cond:
        PASSED.append(name)
    else:
        FAILED.append("%s %s" % (name, detail))
        print("FAIL: %s %s" % (name, detail))


class _NeverCollapseRng:
    def random(self):
        return 0.99


class _AlwaysCollapseRng:
    def random(self):
        return 0.01


def _base_choice(game):
    """The steady rotation (takes cards when eligible). Used for long
    hops: a card-free hop cannot survive 72 turns -- by design, the
    prohibition card is the late-game stabiliser. Tests that need
    precise flags call _neutralize() after the hop."""
    return _steady.choose(game.state_for_strategy())


def _neutralize(game):
    """Clear all card flags after a hop, so the next manual turn is
    played on a clean slate (no prohibition whiskey flip, no
    join-bonus, no British demands)."""
    game.prohibition = False
    game.prohibition_turn = None
    game.muskets = False
    game.muskets_turn = None
    game.alliance = False
    game.alliance_turn = None
    game.alliance_lost = False


def _play_to(game, target_turn, choose=None):
    """Play until the game reaches target_turn (turn start). Long hops
    (turn >= 40) get a money top-up when the bankroll runs thin: the
    hop is only a vehicle to reach a turn -- every test that hops far
    then _neutralize()s and sets exact resources -- and since v2.9 the
    steady rotation no longer survives to T73 on its own (it dies of
    money around T57-T68). Without the top-up the hop ends early and
    the manual turn under test raises 'game already over'. The top-up
    never applies before turn 40, so the early-hop tests (dates,
    Tippecanoe, bribe, join-bonus) see the untouched rotation."""
    while not game.over and game.turn < target_turn:
        if game.turn >= 40 and game.money < 10:
            game.money = 40
        game.play_turn((choose or _base_choice)(game))
    return game


def test_dates():
    check("date T1", sim.turn_date(1) == datetime.date(1811, 10, 8))
    check("date T4 Tippecanoe", sim.turn_date(4) == datetime.date(1811, 11, 7))
    check("date T12 bribe", sim.turn_date(12) == datetime.date(1812, 1, 26))
    check("date T26 war", sim.turn_date(26) == datetime.date(1812, 6, 14))
    check("date T28 Hull", sim.turn_date(28) == datetime.date(1812, 7, 4))
    check("date T32 Detroit", sim.turn_date(32) == datetime.date(1812, 8, 13))
    check("date T38 Queenston", sim.turn_date(38) == datetime.date(1812, 10, 12))
    check("date T57 York", sim.turn_date(57) == datetime.date(1813, 4, 20))
    check("date T58 Meigs", sim.turn_date(58) == datetime.date(1813, 4, 30))
    check("date T71 Erie", sim.turn_date(71) == datetime.date(1813, 9, 7))
    check("date T73 Thames", sim.turn_date(73) == datetime.date(1813, 9, 27))


def test_fur_yield():
    check("fur T1", sim.fur_yield(1) == 7)
    check("fur T24", sim.fur_yield(24) == 7)
    check("fur T25", sim.fur_yield(25) == 4)
    check("fur T48", sim.fur_yield(48) == 4)
    check("fur T49", sim.fur_yield(49) == 2)
    check("fur T73", sim.fur_yield(73) == 2)


def test_whiskey_and_ban():
    # No ban: people -3, army -1 (T1: fur/raid/probe, event {}).
    g = sim.Game(rng=_NeverCollapseRng())
    g.play_turn({"internal": "fur", "military": "raid", "diplo": "probe"})
    check("whiskey people -3", g.people == 55 - 3 - 2 - 1,
          "people=%d" % g.people)  # probe -2, raid -1, whiskey -3
    check("whiskey army -1", g.army == 30 + 2 - 1, "army=%d" % g.army)
    # Ban: people +3, army stable (no whiskey drain).
    g = sim.Game(rng=_NeverCollapseRng())
    g.play_turn({"internal": "ban", "military": "raid", "diplo": "probe"})
    check("ban people +3", g.people == 55 + 3 - 2 - 1,
          "people=%d" % g.people)  # ban +3, probe -2, raid -1, no whiskey
    check("ban army stable", g.army == 30 + 2, "army=%d" % g.army)


def test_tippecanoe():
    # Defense 3 (fortify T1-T3... here fortify once at T4 itself):
    # held: army -3, people -2.
    g = sim.Game(rng=_NeverCollapseRng())
    _play_to(g, 4)
    g.money, g.people, g.army, g.diplo = 50, 60, 40, 50
    g.defense = 2
    g.play_turn({"internal": "fur", "military": "fortify", "diplo": "probe"})
    check("tippecanoe held", g.tippecanoe_outcome == "held",
          g.tippecanoe_outcome)
    check("tippecanoe held fx", g.army == 40 + 2 - 1 - 3 and g.defense == 3,
          "army=%d def=%d" % (g.army, g.defense))
    # Defense 2: burned: army -6, people -6, defense -1.
    g = sim.Game(rng=_NeverCollapseRng())
    _play_to(g, 4)
    g.money, g.people, g.army, g.diplo = 50, 60, 40, 50
    g.defense = 2
    g.play_turn({"internal": "fur", "military": "raid", "diplo": "probe"})
    check("tippecanoe burned", g.tippecanoe_outcome == "burned",
          g.tippecanoe_outcome)
    check("tippecanoe burned fx",
          g.army == 40 + 2 - 1 - 6 and g.defense == 1,
          "army=%d def=%d" % (g.army, g.defense))


def test_bribe():
    # Refuse (default): people +2, bribe_refused True.
    g = sim.Game(rng=_NeverCollapseRng())
    _play_to(g, 12)
    before_people = g.people
    g.play_turn({"internal": "fur", "military": "raid", "diplo": "probe"})
    check("bribe default refuse", g.bribe_choice == "refuse"
          and g.bribe_refused and not g.bribe_accepted)
    check("bribe refuse people +2", g.people == before_people - 4,
          "people=%d before=%d" % (g.people, before_people))
    # Accept: +8 money, -5 people, blocks the alliance.
    g = sim.Game(rng=_NeverCollapseRng())
    _play_to(g, 12)
    g.money, g.people = 50, 60
    g.play_turn({"internal": "fur", "military": "raid", "diplo": "probe",
                 "bribe": "accept"})
    check("bribe accept", g.bribe_choice == "accept" and g.bribe_accepted
          and not g.bribe_refused)
    check("bribe accept fx", g.money == 50 + 7 + 2 - 2 + 8,
          "money=%d" % g.money)
    try:
        g.validate_choice({"internal": "fur", "military": "raid",
                           "diplo": "tribe", "alliance": True})
        check("bribe accept blocks alliance", False, "no error raised")
    except ValueError:
        check("bribe accept blocks alliance", True)


def _alliance_ready_game():
    """A game at a turn start with tribes 3, people 60, money 50,
    bribe refused, ready to take the alliance."""
    g = sim.Game(rng=_NeverCollapseRng())
    _play_to(g, 12)
    g.play_turn({"internal": "fur", "military": "raid", "diplo": "probe"})
    g.tribes = 3
    g.money, g.people, g.army, g.diplo = 50, 60, 40, 50
    return g


def test_alliance():
    g = _alliance_ready_game()
    g.tribes = 2
    try:
        g.validate_choice({"internal": "fur", "military": "raid",
                           "diplo": "probe", "alliance": True})
        check("alliance needs tribes>=3", False, "no error")
    except ValueError:
        check("alliance needs tribes>=3", True)
    g = _alliance_ready_game()
    g.people = 49
    try:
        g.validate_choice({"internal": "fur", "military": "raid",
                           "diplo": "probe", "alliance": True})
        check("alliance needs people>=50", False, "no error")
    except ValueError:
        check("alliance needs people>=50", True)
    g = _alliance_ready_game()
    g.money = 7
    try:
        g.validate_choice({"internal": "fur", "military": "raid",
                           "diplo": "probe", "alliance": True})
        check("alliance needs money>=8", False, "no error")
    except ValueError:
        check("alliance needs money>=8", True)
    g = _alliance_ready_game()
    g.play_turn({"internal": "fur", "military": "raid", "diplo": "probe",
                 "alliance": True})
    check("alliance taken", g.alliance and g.alliance_turn == 13)
    check("alliance fx", g.army == 40 + 2 - 1 + 20 and g.people == 60 - 3 - 2 - 1 + 15,
          "army=%d people=%d" % (g.army, g.people))
    # Join bonus: every 4th turn after the alliance, +2 army / +1 people.
    joined = [h for h in g.history if h["join_this_turn"]]
    g2 = sim.Game(rng=_NeverCollapseRng())
    _play_to(g2, 13)
    g2.tribes = 3
    g2.money, g2.people, g2.army, g2.diplo = 100, 100, 100, 100
    g2.play_turn({"internal": "fur", "military": "raid", "diplo": "prophet",
                  "alliance": True})
    turns = []
    for _ in range(8):
        g2.play_turn(_base_choice(g2))
        if g2.history[-1]["join_this_turn"]:
            turns.append(g2.turn - 1)
    check("alliance join every 4", turns == [17, 21],
          "joined at %r" % turns)


def test_muskets():
    g = _alliance_ready_game()
    g.play_turn({"internal": "fur", "military": "raid", "diplo": "probe",
                 "alliance": True})
    g.british = False  # the steady hop already contacted Britain
    try:
        g.validate_choice({"internal": "fur", "military": "raid",
                           "diplo": "probe", "muskets": True})
        check("muskets needs british", False, "no error")
    except ValueError:
        check("muskets needs british", True)
    g.british = True
    g.money, g.people = 11, 60
    try:
        g.validate_choice({"internal": "fur", "military": "raid",
                           "diplo": "probe", "muskets": True})
        check("muskets needs money>=12", False, "no error")
    except ValueError:
        check("muskets needs money>=12", True)
    g.money, g.people = 50, 60
    g.play_turn({"internal": "fur", "military": "raid", "diplo": "probe",
                 "muskets": True})
    check("muskets taken", g.muskets and g.muskets_turn == 14)
    check("muskets fx", g.army == 40 + 2 - 1 + 20 + 2 - 1 + 25,
          "army=%d" % g.army)
    check("muskets diplo -5", g.diplo == 49,
          "diplo=%d" % g.diplo)
    # British demand every 10 turns after the muskets: -2 diplo.
    demands = []
    for _ in range(11):
        g.play_turn(_base_choice(g))
        if g.history[-1]["demand_this_turn"]:
            demands.append(g.turn - 1)
    check("muskets demand every 10", demands == [24],
          "demands at %r" % demands)


def test_prohibition():
    g = _alliance_ready_game()
    g.play_turn({"internal": "fur", "military": "raid", "diplo": "probe",
                 "alliance": True})
    g.prophet = False  # the steady hop already won the prophet
    try:
        g.validate_choice({"internal": "fur", "military": "raid",
                           "diplo": "probe", "prohibition": True})
        check("prohibition needs prophet", False, "no error")
    except ValueError:
        check("prohibition needs prophet", True)
    g.prophet = True
    g.people = 54
    try:
        g.validate_choice({"internal": "fur", "military": "raid",
                           "diplo": "probe", "prohibition": True})
        check("prohibition needs people>=55", False, "no error")
    except ValueError:
        check("prohibition needs people>=55", True)
    g.people = 60
    g.money = 50
    g.play_turn({"internal": "fur", "military": "raid", "diplo": "probe",
                 "prohibition": True})
    check("prohibition taken", g.prohibition)
    # Next turn: whiskey flips to +3 people / -3 money, army stable;
    # the manual ban action is locked (absent from the list).
    st = g.state_for_strategy()
    check("ban locked after prohibition",
          "ban" not in [a["id"] for a in st["actions"]["internal"]])
    before = (g.money, g.people, g.army)
    g.play_turn({"internal": "fur", "military": "raid", "diplo": "probe"})
    check("prohibition auto people +3",
          g.people == before[1] + 3 - 2 - 1 - 2, "people=%d" % g.people)
    check("prohibition auto money -5",
          g.money == before[0] + 7 + 2 - 2 - 5, "money=%d" % g.money)
    check("prohibition army stable", g.army == before[2] + 2,
          "army=%d" % g.army)


def test_alliance_collapse():
    g = _alliance_ready_game()
    g.play_turn({"internal": "fur", "military": "raid", "diplo": "probe",
                 "alliance": True})
    # Force people to the break line: relief is off, whiskey + probe
    # drain it; set people 16 directly and play a turn.
    g.people = 16
    g.play_turn({"internal": "fur", "military": "raid", "diplo": "probe"})
    check("alliance breaks at people<=15",
          g.alliance_lost and not g.alliance,
          "alliance=%s lost=%s people=%d"
          % (g.alliance, g.alliance_lost, g.people))
    check("alliance break fx", g.army == 40 + 2 - 1 + 20 + 2 - 1 - 10,
          "army=%d" % g.army)
    try:
        g.validate_choice({"internal": "fur", "military": "raid",
                           "diplo": "probe", "alliance": True})
        check("broken alliance cannot retake", False, "no error")
    except ValueError:
        check("broken alliance cannot retake", True)


def test_thames():
    # Army 55 survives; 54 dies; alliance + 45 survives.
    for army, alliance, want in ((55, False, "survived"),
                                 (53, False, "died"),
                                 (45, True, "survived"),
                                 (43, True, "died")):
        g = sim.Game(rng=_NeverCollapseRng())
        _play_to(g, 73)
        _neutralize(g)
        g.money, g.people, g.army, g.diplo = 50, 60, army, 50
        g.alliance = alliance
        g.alliance_turn = 13 if alliance else None
        g.play_turn({"internal": "fur", "military": "raid", "diplo": "probe"})
        check("thames army=%d alliance=%s -> %s" % (army, alliance, want),
              g.thames_outcome == want,
              "got %s fail=%s" % (g.thames_outcome, g.fail_reason))
        if want == "died":
            check("thames death not rescuable", g.fail_reason == "泰晤士河战死"
                  and not g.rescue_used)


def test_rescue():
    # Money collapse on T72 is rescued once; a second collapse dies.
    g = sim.Game(rng=_NeverCollapseRng())
    _play_to(g, 72)
    _neutralize(g)
    g.money, g.people, g.army, g.diplo = 0, 60, 60, 50
    g.play_turn({"internal": "relief", "military": "drill", "diplo": "probe"})
    check("rescue T72 money", g.rescue_used and g.rescue_turn == 72
          and not g.over and g.money == 0, "money=%d" % g.money)
    g.money = 0
    g.play_turn({"internal": "relief", "military": "drill", "diplo": "probe"})
    check("second collapse dies", g.over and g.fail_reason == "国库见底")
    # T73 (final turn): no rescue.
    g = sim.Game(rng=_NeverCollapseRng())
    _play_to(g, 73)
    _neutralize(g)
    g.money, g.people, g.army, g.diplo = 0, 60, 60, 50
    g.play_turn({"internal": "relief", "military": "drill", "diplo": "probe"})
    check("rescue banned on T73", g.over and not g.rescue_used
          and g.fail_reason == "国库见底")


def test_epilogue():
    check("epilogue army 39 -> 0",
          sim.epilogue_outcome(39, 80, "capture")["batches_captured"] == 0)
    check("epilogue army 40 -> 1",
          sim.epilogue_outcome(40, 80, "capture")["batches_captured"] == 1)
    check("epilogue army 60 -> 2",
          sim.epilogue_outcome(60, 80, "capture")["batches_captured"] == 2)
    check("epilogue army 80 -> 3",
          sim.epilogue_outcome(80, 80, "capture")["batches_captured"] == 3)
    check("epilogue diplo<50 keeps 0",
          sim.epilogue_outcome(80, 49, "capture")["batches_kept"] == 0)
    check("epilogue diplo>=50 keeps all",
          sim.epilogue_outcome(80, 50, "capture")["batches_kept"] == 3)
    check("epilogue bonus +5/batch",
          sim.epilogue_outcome(80, 50, "capture")["bonus"] == 15)
    check("epilogue release -> 0",
          sim.epilogue_outcome(80, 80, "release")["batches_kept"] == 0)


def test_grade():
    check("rating lines set", sim.RATING_SOLID == 304
          and sim.RATING_STEADY == 250,
          "solid=%d steady=%d" % (sim.RATING_SOLID, sim.RATING_STEADY))
    check("grade solid", sim.grade(100, 100, 97, 100)["rating"] == "根基已固")
    check("grade solid line", sim.grade(84, 84, 84, 85)["rating"] == "根基已固")
    check("grade steady line", sim.grade(70, 70, 70, 68)["rating"] == "勉强稳住")
    check("grade weak", sim.grade(50, 50, 50, 50)["rating"] == "根基不稳")
    check("grade money shortfall downgrades",
          sim.grade(0, 100, 100, 100)["rating"] == "根基不稳")
    check("grade people shortfall downgrades",
          # v2.10 lines (304/250): total 259 lands on 勉强稳住, and the
          # people shortfall (19 < 20) downgrades one tier to 根基不稳.
          # (v2.5's (100, 19, 100, 100) totalled 319, which was below
          # the old solid line 337; under the new lines 319 is solid,
          # so the same input only downgrades to 勉强稳住.)
          sim.grade(100, 19, 100, 40)["rating"] == "根基不稳")
    check("grade no double downgrade",
          sim.grade(0, 19, 100, 100)["rating"] == "根基不稳")


def test_anchors():
    # Detroit-eve T32: army >= 45 holds (+3 people, +1 army); else pressed.
    # The manual turn uses the ambush (raid is locked T30-33): ambush
    # nets army +1-1 = 0 after whiskey, so 45 holds and 44 is pressed.
    for army, want in ((45, "detroit_eve_held"), (44, "detroit_eve_pressed")):
        g = sim.Game(rng=_NeverCollapseRng())
        _play_to(g, 32)
        _neutralize(g)
        g.money, g.people, g.army, g.diplo = 50, 60, army, 50
        g.play_turn({"internal": "fur", "military": "ambush", "diplo": "probe"})
        check("detroit-eve army=%d -> %s" % (army, want),
              g.history[-1]["card_event"] == want,
              g.history[-1]["card_event"])
    # Meigs T58: army >= 50 holds; else pressed. Raid is available
    # here (the lock is T30-33 only); raid nets army +2-1 = +1.
    for army, want in ((49, "meigs_held"), (48, "meigs_pressed")):
        g = sim.Game(rng=_NeverCollapseRng())
        _play_to(g, 58)
        _neutralize(g)
        g.money, g.people, g.army, g.diplo = 50, 60, army, 50
        g.play_turn({"internal": "fur", "military": "raid", "diplo": "probe"})
        check("meigs army=%d -> %s" % (army, want),
              g.history[-1]["card_event"] == want,
              g.history[-1]["card_event"])


def test_probe_collapse():
    g = sim.Game(rng=_AlwaysCollapseRng())
    g.play_turn({"internal": "fur", "military": "raid", "diplo": "probe"})
    check("probe collapse zeroes diplo", g.probe_collapsed
          and g.diplo == 35, "diplo=%d" % g.diplo)
    g = sim.Game(rng=_NeverCollapseRng())
    g.play_turn({"internal": "fur", "military": "raid", "diplo": "probe"})
    check("probe no collapse", not g.probe_collapsed and g.diplo == 37)


def test_blocked_fallback_overflow():
    # Army 100: every military action blocked; fallback is raid
    # (smallest capped loss 2, tie with fortify -> largest other gain:
    # raid +2 money beats fortify +0... fortify has defense +1, not
    # money, so raid wins on other-gain).
    g = sim.Game(rng=_NeverCollapseRng())
    g.army = 100
    st = g.state_for_strategy()
    mil = st["actions"]["military"]
    check("army 100 all military blocked",
          all(a["blocked"] for a in mil))
    fb = [a for a in mil if a["fallback"]]
    check("army 100 fallback is raid", len(fb) == 1 and fb[0]["id"] == "raid",
          "%r" % fb)
    # Diplo 100: fallback is the prophet (largest other-gain: +2
    # people for -3 money; the probe would be a pure -2/-2 drain).
    g.diplo = 100
    st = g.state_for_strategy()
    dip = st["actions"]["diplo"]
    fb = [a for a in dip if a["fallback"]]
    check("diplo 100 fallback is prophet", len(fb) == 1 and fb[0]["id"] == "prophet",
          "%r" % fb)
    # Overflow conversion: army 99 + drill (+5) -> army 100, people +1.
    # People: 50, whiskey -3 (v2.9), probe -2, overflow +1.
    g = sim.Game(rng=_NeverCollapseRng())
    g.army, g.people = 99, 50
    g.play_turn({"internal": "fur", "military": "drill", "diplo": "probe"})
    check("overflow converts to people +1",
          g.army == 100 and g.people == 50 - 3 - 2 + 1,
          "army=%d people=%d" % (g.army, g.people))


def test_v210_turn_varying_actions():
    # Chapters (frozen ch.1, 5 chapters, historical names).
    check("chapter T1", sim.chapter_name(1) == "先知镇与提佩卡诺")
    check("chapter T4", sim.chapter_name(4) == "先知镇与提佩卡诺")
    check("chapter T5", sim.chapter_name(5) == "招募盟友与美国收买")
    check("chapter T25", sim.chapter_name(25) == "招募盟友与美国收买")
    check("chapter T26", sim.chapter_name(26) == "宣战、入侵与底特律")
    check("chapter T37", sim.chapter_name(37) == "宣战、入侵与底特律")
    check("chapter T38", sim.chapter_name(38) == "昆斯顿与约克被烧")
    check("chapter T57", sim.chapter_name(57) == "昆斯顿与约克被烧")
    check("chapter T58", sim.chapter_name(58) == "梅格斯堡、伊利湖与泰晤士河")
    check("chapter T73", sim.chapter_name(73) == "梅格斯堡、伊利湖与泰晤士河")
    # Chapter 1 frozen: T1-4 base fx, raid available, ambush absent.
    check("ch1 patrol fx", sim.effective_fx("patrol", 4)["people"] == 2)
    check("ch1 raid unlocked", sim.action_unlocked("raid", 4, False))
    check("ch1 ambush absent", not sim.action_unlocked("ambush", 4, False))
    # Ambush gate: T26-37 only, fx +1/+1/-1 (strictly weaker than raid).
    check("ambush T25 locked", not sim.action_unlocked("ambush", 25, False))
    check("ambush T26 open", sim.action_unlocked("ambush", 26, False))
    check("ambush T37 open", sim.action_unlocked("ambush", 37, False))
    check("ambush T38 locked", not sim.action_unlocked("ambush", 38, False))
    check("ambush fx", sim.effective_fx("ambush", 30)
          == {"money": 1, "army": 1, "people": -1})
    check("ambush weaker than raid",
          sim.effective_fx("ambush", 30)["money"]
          < sim.effective_fx("raid", 30)["money"]
          and sim.effective_fx("ambush", 30)["army"]
          < sim.effective_fx("raid", 30)["army"])
    # Raid lock T30-33: absent inside, present at the boundaries.
    check("raid T29 open", sim.action_unlocked("raid", 29, False))
    check("raid T30 locked", not sim.action_unlocked("raid", 30, False))
    check("raid T33 locked", not sim.action_unlocked("raid", 33, False))
    check("raid T34 open", sim.action_unlocked("raid", 34, False))
    # Lock window, live game at T30: raid gone, ambush first in line,
    # military still has 5 actions (drill/recruit/patrol/fortify/ambush).
    g = sim.Game(rng=_NeverCollapseRng())
    _play_to(g, 30)
    _neutralize(g)
    g.money, g.people, g.army, g.diplo = 50, 60, 40, 50
    mil_ids = [a["id"] for a in g.state_for_strategy()["actions"]["military"]]
    check("T30 raid absent from list", "raid" not in mil_ids, "%r" % mil_ids)
    check("T30 ambush present", "ambush" in mil_ids, "%r" % mil_ids)
    check("T30 ambush first", mil_ids[0] == "ambush", "%r" % mil_ids)
    check("T30 military has 5", len(mil_ids) == 5, "%r" % mil_ids)
    # Play the ambush turn at T30 (fur +4, ambush +1/+1/-1, probe -2/+2/-2,
    # whiskey -3/-1, base cycle +1 people): money 53, people 55, army 40.
    g.play_turn({"internal": "fur", "military": "ambush", "diplo": "probe"})
    check("ambush turn money", g.money == 53, "money=%d" % g.money)
    check("ambush turn people", g.people == 55, "people=%d" % g.people)
    check("ambush turn army", g.army == 40, "army=%d" % g.army)
    # Patrol weakening T38-57 (narrowed from T38-73 by Kurt's call,
    # 2026-12-09): people +2 -> +1; rename follows the number.
    check("patrol T37 people 2", sim.effective_fx("patrol", 37)["people"] == 2)
    check("patrol T38 people 1", sim.effective_fx("patrol", 38)["people"] == 1)
    check("patrol T57 people 1", sim.effective_fx("patrol", 57)["people"] == 1)
    check("patrol T58 people 2 (restored)", sim.effective_fx("patrol", 58)["people"] == 2)
    check("patrol T37 name", sim.action_display_name("patrol", 37) == "巡逻村寨")
    check("patrol T38 renamed", sim.action_display_name("patrol", 38) == "村口巡逻")
    check("patrol T57 renamed", sim.action_display_name("patrol", 57) == "村口巡逻")
    check("patrol T58 name restored", sim.action_display_name("patrol", 58) == "巡逻村寨")
    # Drill weakening T58-73: army +5 -> +4.
    check("drill T57 army 5", sim.effective_fx("drill", 57)["army"] == 5)
    check("drill T58 army 4", sim.effective_fx("drill", 58)["army"] == 4)
    check("drill T73 army 4", sim.effective_fx("drill", 73)["army"] == 4)
    check("drill T57 name", sim.action_display_name("drill", 57) == "操练战士")
    check("drill T58 renamed", sim.action_display_name("drill", 58) == "败退中的操练")
    # Relief weakening T58-73: people +6 -> +5.
    check("relief T57 people 6", sim.effective_fx("relief", 57)["people"] == 6)
    check("relief T58 people 5", sim.effective_fx("relief", 58)["people"] == 5)
    check("relief T73 people 5", sim.effective_fx("relief", 73)["people"] == 5)
    check("relief T57 name", sim.action_display_name("relief", 57) == "分粮赈济")
    check("relief T58 renamed", sim.action_display_name("relief", 58) == "粮见底的赈济")
    # Renames restore outside the window; ids never change.
    check("names restore T57",
          sim.action_display_name("patrol", 37) == "巡逻村寨"
          and sim.action_display_name("drill", 57) == "操练战士"
          and sim.action_display_name("relief", 57) == "分粮赈济")
    # No decay rule: defense is untouched by passing turns (only the
    # T4 Tippecanoe event and fortify move it).
    g = sim.Game(rng=_NeverCollapseRng())
    _play_to(g, 58)
    _neutralize(g)
    g.money, g.people, g.army, g.diplo = 50, 60, 40, 50
    g.defense = 3
    g.play_turn({"internal": "fur", "military": "raid", "diplo": "probe"})
    check("no decay T58", g.defense == 3, "defense=%d" % g.defense)


def test_beam_replay(beam_path):
    with open(beam_path, encoding="utf-8") as handle:
        report = json.load(handle)
    if report["best_total"] is None:
        check("beam replay (beam empty)", False, "beam did not reach T73")
        return
    g = sim.Game(rng=_NeverCollapseRng())
    for entry in report["route"]:
        choice = {"internal": entry["internal"],
                  "military": entry["military"],
                  "diplo": entry["diplo"],
                  "alliance": entry["choice_alliance"],
                  "muskets": entry["choice_muskets"],
                  "prohibition": entry["choice_prohibition"]}
        if entry["turn"] == sim.BRIBE_TURN:
            choice["bribe"] = entry["bribe"]
        g.play_turn(choice)
        if g.over and g.turn < sim.NUM_TURNS:
            check("beam replay survives", False,
                  "died T%d %s" % (g.fail_turn, g.fail_reason))
            return
    res = g.result()
    best = report["best_state"]
    check("beam replay total", res["total"] == report["best_total"],
          "replay=%s beam=%s" % (res["total"], report["best_total"]))
    check("beam replay final",
          (res["final"]["money"], res["final"]["people"],
           res["final"]["army"], res["final"]["diplo"]) == tuple(best[:4]),
          "%r vs %r" % (res["final"], best[:4]))
    check("beam replay rating", res["rating"] == report["best_grade"]["rating"],
          "%s vs %s" % (res["rating"], report["best_grade"]["rating"]))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--beam", default=None)
    args = parser.parse_args()
    beam_path = args.beam
    if beam_path is None:
        for cand in ("beam_w10k.json", "beam_w5k.json"):
            if os.path.isfile(os.path.join(os.path.dirname(
                    os.path.abspath(__file__)), cand)):
                beam_path = os.path.join(os.path.dirname(
                    os.path.abspath(__file__)), cand)
                break
    test_dates()
    test_fur_yield()
    test_whiskey_and_ban()
    test_tippecanoe()
    test_bribe()
    test_alliance()
    test_muskets()
    test_prohibition()
    test_alliance_collapse()
    test_thames()
    test_rescue()
    test_epilogue()
    test_grade()
    test_anchors()
    test_probe_collapse()
    test_blocked_fallback_overflow()
    test_v210_turn_varying_actions()
    if beam_path is not None:
        test_beam_replay(beam_path)
    print("passed %d, failed %d" % (len(PASSED), len(FAILED)))
    if FAILED:
        for name in FAILED:
            print("FAILED:", name)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
