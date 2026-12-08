"""Replay + rule unit tests for the Tripoli simulator (sim.py).

Acceptance test 1: replay the known optimal route from
verification-optimal-run-2026-12-08.md and check EVERY turn's end-of-turn
values (money/people/army/diplo, coast, clues, total) against the doc table.

NOTE on the route: the doc table uses drill (操练新兵) on T1 and stock
(囤积火药粮草) on T2-T12. The shorthand "T1-12 tax/stock/neighbors" would
give T1 = 47/65/37/24, not the doc's 46/63/40/24; drill on T1 is what
reproduces the doc numbers, so the replay below follows the doc table
exactly: T1 tax/drill/neighbors, T2-12 tax/stock/neighbors,
T13-15 levy/stock/neighbors, T16-19 levy/stock/probe (0 collapses),
T20 levy/stock/neighbors.

v1.6 (A+B1+C+E): the action sequence is unchanged, but the prices are
re-priced -- start money 50 (was 45), blockade -2 (was -3). Money each
turn is therefore old money + 5 + (turn-2) from T3 onward; people, army,
diplo, coast, clues are unchanged. Final total 216, final rating
根基已固 with no shortfall.

v1.8 (fix #3): T17 good cannon is staged by coast tier and the chart gives
+3 army (was +2). The replay route below never reaches coast 3 and never
uses the chart, so EXPECTED is unchanged; only test_chart's army-98 case
moves 57 -> 58 (chart itself now overflows at 98).

v1.9 (fix #4: timeline): T5/T9 event fx are swapped -- the Enterprise battle
(army -3 / people -2) moves T5 -> T9 so its Aug 1 date matches the turn
date (Aug 2), and the storm (money -2 / people +2) moves T9 -> T5 as a
summer gale. 20-turn totals are unchanged, so only T5-T8 intermediate
states move (T5 51/56/48/40, T6 51/55/50/42, T7 49/51/52/46,
T8 47/50/54/50); T9 onward is identical to before, final total still 216.

v2.1 (teaching forgiveness): T7/T8 one-shot event choices (default A, so
the replay above is unchanged) and a once-per-game rescue (绝境求生) at the
failure check. test_event_choices / test_rescue lock both in.

v2.2: the rescue is banned on turn 20 -- a T20 money/people collapse ends
the game directly instead of being rescued. test_rescue_t20_ban locks it
in (T20 money/people collapse fails; the same setup on T19 still rescues).

v2.3-149 (full game, NUM_TURNS = 149): the rescue ban moves to the final
turn, now T149 -- T20 collapses ARE rescued again (test_rescue_t149_ban).
New tests: test_replay_243 (the v2.2 beam-optimal 20-turn route, 3/55/85/100,
total 243, still 根基已固 under the 208/172 lines), test_philadelphia
(T91 grounding / coast gate / pause / upkeep / ransom), test_ottoman
(tribute / relief / Derna boost / prerequisites), test_derna_lure
(hold / trap / survivable fall / defeat), test_epilogue (army/diplo bands),
and test_full_game_dates (turn dates for the anchors). The T1-T20 replay
table (EXPECTED) is unchanged.

v2.4-p21 (Kurt-approved 2026-12-08): the privateer unlock moves from
T36 to T21 (test_privateer re-based: not offered T20, offered T21, the
T21/T20 exact end states; T1-T20 are untouched). No other test changes.

Run: python3 test_replay.py   (exit 0 = all pass)
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim

# (turn, internal, military, diplo, money, people, army, diplo, coast, clues, total)
EXPECTED = [
    (1, "tax", "drill", "neighbors", 51, 63, 40, 24, 2, 0, 178),
    (2, "tax", "stock", "neighbors", 53, 61, 42, 28, 2, 0, 184),
    (3, "tax", "stock", "neighbors", 53, 58, 44, 32, 2, 0, 187),
    (4, "tax", "stock", "neighbors", 53, 55, 46, 36, 2, 0, 190),
    (5, "tax", "stock", "neighbors", 51, 56, 48, 40, 2, 0, 195),
    (6, "tax", "stock", "neighbors", 51, 55, 50, 42, 2, 0, 198),
    (7, "tax", "stock", "neighbors", 49, 51, 52, 46, 2, 0, 198),
    (8, "tax", "stock", "neighbors", 47, 50, 54, 50, 2, 1, 201),
    (9, "tax", "stock", "neighbors", 45, 47, 53, 54, 2, 1, 199),
    (10, "tax", "stock", "neighbors", 41, 46, 55, 56, 2, 1, 198),
    (11, "tax", "stock", "neighbors", 39, 48, 57, 60, 2, 1, 204),
    (12, "tax", "stock", "neighbors", 37, 45, 59, 64, 2, 1, 205),
    (13, "levy", "stock", "neighbors", 34, 45, 63, 70, 2, 2, 212),
    (14, "levy", "stock", "neighbors", 34, 44, 65, 76, 2, 2, 219),
    (15, "levy", "stock", "neighbors", 31, 42, 67, 82, 2, 3, 222),
    (16, "levy", "stock", "probe", 29, 36, 69, 86, 2, 3, 220),
    (17, "levy", "stock", "probe", 27, 29, 67, 90, 1, 3, 213),
    (18, "levy", "stock", "probe", 28, 23, 69, 94, 1, 3, 214),
    (19, "levy", "stock", "probe", 26, 19, 71, 98, 1, 4, 214),
    (20, "levy", "stock", "neighbors", 23, 20, 73, 100, 1, 4, 216),
]

# v2.2 beam-optimal 20-turn route (beam_v22_w200k.json): T1-12
# tax/stock/neighbors, T13-16 levy/stock/neighbors, T17 levy/fort/neighbors,
# T18 audit/stock/neighbors + chart, T19 audit/stock/neighbors,
# T20 audit/stock/arms (arms is the diplo fallback at diplo 100).
# Ends 3/55/85/100, total 243, 根基已固 under the v2.3 208/172 lines.
# (turn, internal, military, diplo, chart, money, people, army, diplo, coast, clues)
ROUTE_243 = [
    (1, "tax", "stock", "neighbors", False, 52, 65, 37, 24, 2, 0),
    (2, "tax", "stock", "neighbors", False, 54, 63, 39, 28, 2, 0),
    (3, "tax", "stock", "neighbors", False, 54, 60, 41, 32, 2, 0),
    (4, "tax", "stock", "neighbors", False, 54, 57, 43, 36, 2, 0),
    (5, "tax", "stock", "neighbors", False, 52, 58, 45, 40, 2, 0),
    (6, "tax", "stock", "neighbors", False, 52, 57, 47, 42, 2, 0),
    (7, "tax", "stock", "neighbors", False, 50, 53, 49, 46, 2, 0),
    (8, "tax", "stock", "neighbors", False, 48, 52, 51, 50, 2, 1),
    (9, "tax", "stock", "neighbors", False, 46, 49, 50, 54, 2, 1),
    (10, "tax", "stock", "neighbors", False, 42, 48, 52, 56, 2, 1),
    (11, "tax", "stock", "neighbors", False, 40, 50, 54, 60, 2, 1),
    (12, "tax", "stock", "neighbors", False, 38, 47, 56, 64, 2, 1),
    (13, "levy", "stock", "neighbors", False, 35, 47, 60, 70, 2, 2),
    (14, "levy", "stock", "neighbors", False, 35, 46, 62, 76, 2, 2),
    (15, "levy", "stock", "neighbors", False, 32, 44, 64, 82, 2, 3),
    (16, "levy", "stock", "neighbors", False, 29, 42, 66, 88, 2, 3),
    (17, "levy", "fort", "neighbors", False, 24, 43, 73, 94, 3, 3),
    (18, "audit", "stock", "neighbors", True, 19, 46, 78, 98, 3, 3),
    (19, "audit", "stock", "neighbors", False, 13, 52, 80, 100, 3, 4),
    (20, "audit", "stock", "arms", False, 3, 55, 85, 100, 3, 4),
]


class FixedRng:
    """Deterministic RNG stub: random() always returns `value`."""

    def __init__(self, value):
        self.value = value

    def random(self):
        return self.value


FAILURES = []


def check(name, cond, detail=""):
    status = "PASS" if cond else "FAIL"
    print(f"[{status}] {name}" + (f" -- {detail}" if detail and not cond else ""))
    if not cond:
        FAILURES.append(name + (" -- " + detail if detail else ""))


def test_replay():
    """Full 20-turn replay, 0 probe collapses, checked turn by turn."""
    game = sim.Game(rng=FixedRng(0.99))  # 0.99 never < 0.2: probe never collapses
    for row in EXPECTED:
        (turn, internal, military, diplo,
         money, people, army, dip, coast, clues, total) = row
        choice = {"internal": internal, "military": military,
                  "diplo": diplo, "chart": False}
        game.play_turn(choice)
        got = (game.money, game.people, game.army, game.diplo,
               game.coast, game.clues)
        want = (money, people, army, dip, coast, clues)
        check(f"replay T{turn} {internal}/{military}/{diplo}",
              got == want, f"got {got}, want {want}")
        check(f"replay T{turn} total",
              game.money + game.people + game.army + game.diplo == total,
              f"got {game.money + game.people + game.army + game.diplo}, want {total}")
    res = game.result()
    check("replay survived", res["survived"], str(res))
    check("replay final total 216", res["total"] == 216, str(res["total"]))
    check("replay final 23/20/73/100",
          (res["final"]["money"], res["final"]["people"],
           res["final"]["army"], res["final"]["diplo"]) == (23, 20, 73, 100),
          str(res["final"]))
    check("replay base rating 根基已固", res["base_rating"] == "根基已固",
          str(res["base_rating"]))
    check("replay final rating 根基已固 (no shortfall: money 23, people 20)",
          res["rating"] == "根基已固", str(res["rating"]))
    check("replay no shortfalls", res["shortfalls"] == [], str(res["shortfalls"]))
    check("replay action counts",
          res["action_counts"] == {"tax": 12, "drill": 1, "stock": 19,
                                   "neighbors": 16, "levy": 8, "probe": 4},
          str(res["action_counts"]))
    check("replay chart never used", res["final"]["chart_used"] is False)


def test_tax_yield():
    check("tax yield T1-7 = 9",
          all(sim.tax_yield(t) == 9 for t in range(1, 8)))
    check("tax yield T8-12 = 7",
          all(sim.tax_yield(t) == 7 for t in range(8, 13)))
    check("tax yield T13-20 = 5",
          all(sim.tax_yield(t) == 5 for t in range(13, 21)))
    game = sim.Game(rng=FixedRng(0.99))
    game.turn = 8
    fx = next(a["fx"] for a in game.state_for_strategy()["actions"]["internal"]
              if a["id"] == "tax")
    check("state fx shows tax 7 on T8", fx == {"money": 7, "people": -4}, str(fx))


def test_blocked_vs_overflow():
    # army 99: stock is NOT blocked (blocked needs army >= 100); playing it
    # overflows (99+2 > 100) and converts to people +1.
    game = sim.Game(rng=FixedRng(0.99))
    game.army, game.money, game.people, game.diplo = 99, 50, 50, 50
    entries = {a["id"]: a for a in
               game.state_for_strategy()["actions"]["military"]}
    check("army 99: stock not blocked", entries["stock"]["blocked"] is False)
    check("army 99: no fallback in military",
          all(not a["fallback"] for a in entries.values()))
    game.play_turn({"internal": "audit", "military": "stock",
                    "diplo": "neighbors", "chart": False})
    # audit +3/+2, stock -4/+2/+2 with overflow people +1, neighbors -3/+4/+2
    check("army 99 + stock overflows to 100 (clamped)",
          game.army == 100, str(game.army))
    check("overflow converts to people +1 (50+2+2+2+1=57)",
          game.people == 57, str(game.people))

    # army 100: ALL military blocked; fallback is stock (smallest capped
    # loss 2; tie-breaks: fort 5, drill 5, fleet 4, stock 2).
    game = sim.Game(rng=FixedRng(0.99))
    game.army, game.money, game.people, game.diplo = 100, 50, 50, 50
    entries = {a["id"]: a for a in
               game.state_for_strategy()["actions"]["military"]}
    check("army 100: all military blocked",
          all(a["blocked"] for a in entries.values()))
    check("army 100: fallback is stock",
          entries["stock"]["fallback"] is True
          and sum(1 for a in entries.values() if a["fallback"]) == 1,
          str({k: (v["blocked"], v["fallback"]) for k, v in entries.items()}))
    game.play_turn({"internal": "audit", "military": "stock",
                    "diplo": "neighbors", "chart": False})
    check("fallback stock: army stays 100 (gain stripped)",
          game.army == 100, str(game.army))
    check("fallback stock: no overflow conversion (people 50+2+2+2=56)",
          game.people == 56, str(game.people))

    # diplo 100: all diplo blocked; fallback is arms (capped loss 2, tied
    # with probe, but arms has other gain army +3 vs probe 0).
    game = sim.Game(rng=FixedRng(0.99))
    game.army, game.money, game.people, game.diplo = 50, 50, 50, 100
    entries = {a["id"]: a for a in
               game.state_for_strategy()["actions"]["diplo"]}
    check("diplo 100: all diplo blocked",
          all(a["blocked"] for a in entries.values()))
    check("diplo 100: fallback is arms",
          entries["arms"]["fallback"] is True
          and sum(1 for a in entries.values() if a["fallback"]) == 1,
          str({k: (v["blocked"], v["fallback"]) for k, v in entries.items()}))
    game.play_turn({"internal": "audit", "military": "stock",
                    "diplo": "arms", "chart": False})
    check("fallback arms: diplo stays 100, army +3 (50+2+3=55)",
          game.diplo == 100 and game.army == 55,
          f"diplo={game.diplo} army={game.army}")


def test_probe_collapse():
    # RNG always 0.1 (< 0.2): probe collapses every time -> diplo +0.
    game = sim.Game(rng=FixedRng(0.1))
    game.play_turn({"internal": "audit", "military": "stock",
                    "diplo": "probe", "chart": False})
    # audit +3/+2, stock -4/+2/+2, probe collapsed -2/+0/-2, T1 event {}
    check("collapsed probe: diplo +0 (20 stays 20)",
          game.diplo == 20, str(game.diplo))
    check("collapsed probe: money 50+3-4-2=47", game.money == 47, str(game.money))
    check("collapsed probe: people 65+2+2-2=67", game.people == 67, str(game.people))
    check("collapse recorded in history",
          game.history[0]["probe_collapsed"] is True)
    # A single collapse on T16 of the optimal route leaves the final total
    # at 216 (v1.6 sensitivity note): replay with collapse only on T16.
    # The -2 diplo is absorbed by the T20 overflow clamp (diplo ends at 100
    # either way), so the total is unchanged.
    game = sim.Game(rng=FixedRng(0.99))
    for row in EXPECTED[:15]:
        game.play_turn({"internal": row[1], "military": row[2],
                        "diplo": row[3], "chart": False})
    game.rng = FixedRng(0.1)  # collapse on T16 only
    game.play_turn({"internal": "levy", "military": "stock",
                    "diplo": "probe", "chart": False})
    check("T16 collapse: diplo 84 not 86", game.diplo == 84, str(game.diplo))
    game.rng = FixedRng(0.99)
    for row in EXPECTED[16:]:
        game.play_turn({"internal": row[1], "military": row[2],
                        "diplo": row[3], "chart": False})
    check("one collapse still ends at total 216",
          game.result()["total"] == 216, str(game.result()["total"]))


def test_chart():
    # v1.8: chart gives +3 army. Coast 3, clues 2, army 98 -> chart overflows
    # (98+3 > 100): army 100, people +1 at chart time.
    game = sim.Game(rng=FixedRng(0.99))
    game.coast, game.clues, game.army, game.people = 3, 2, 98, 50
    check("chart allowed at coast 3 / clues 2 / army 98",
          sim.chart_allowed({"money": 50, "people": 50, "army": 98,
                             "diplo": 50, "coast": 3}, 2, False) is True)
    game.play_turn({"internal": "audit", "military": "stock",
                    "diplo": "neighbors", "chart": True})
    check("chart army 98 -> 100 (clamped)", game.army == 100, str(game.army))
    # NOTE: blocked is judged on TURN-START stats (army 98), so stock was
    # legal; after the chart army is 100, so stock overflows and converts:
    # people 50 +1 chart overflow +2 audit +2 stock +1 overflow +2 neighbors = 58.
    check("chart army 98: stock then overflows (people 58)",
          game.people == 58, str(game.people))
    check("chart marked used", game.chart_used is True and game.chart_turn == 1)
    # Second chart in the same game must be rejected.
    try:
        game.play_turn({"internal": "audit", "military": "stock",
                        "diplo": "neighbors", "chart": True})
        check("second chart rejected", False, "no error raised")
    except ValueError:
        check("second chart rejected", True)
    # army 99 -> chart gives army 100 AND people +1 (overflow conversion).
    # Then audit +2, stock +2 with overflow +1 (army already 100), neighbors
    # +2: people 50+1+2+2+1+2 = 58.
    game = sim.Game(rng=FixedRng(0.99))
    game.coast, game.clues, game.army, game.people = 3, 2, 99, 50
    game.play_turn({"internal": "audit", "military": "stock",
                    "diplo": "neighbors", "chart": True})
    check("chart army 99 -> people +1, then stock overflows (people 58)",
          game.people == 58, str(game.people))
    # army 100 -> chart not allowed.
    game = sim.Game(rng=FixedRng(0.99))
    game.coast, game.clues, game.army = 3, 2, 100
    check("chart not allowed at army 100",
          sim.chart_allowed({"money": 50, "people": 50, "army": 100,
                             "diplo": 50, "coast": 3}, 2, False) is False)
    try:
        game.play_turn({"internal": "audit", "military": "stock",
                        "diplo": "neighbors", "chart": True})
        check("chart at army 100 rejected", False, "no error raised")
    except ValueError:
        check("chart at army 100 rejected", True)


def test_failure_order_and_clamp():
    # money < 0 AND people <= 0 in the same turn -> 国库见底 wins.
    # v1.6: blockade is -2 (was -3), so the old probe setup ends money at
    # exactly 0; use neighbors (-3) instead of probe (-2) to push money to -1.
    # v2.1: preset rescue_used, otherwise the v2.1 rescue would intercept
    # this double collapse (that path is covered in test_rescue).
    game = sim.Game(rng=FixedRng(0.99))
    game.turn, game.money, game.people = 3, 0, 2
    game.rescue_used = True
    game.play_turn({"internal": "tax", "military": "drill",
                    "diplo": "neighbors", "chart": False})
    res = game.result()
    check("money+people both fail -> 国库见底",
          res["fail_reason"] == "国库见底" and res["fail_turn"] == 3, str(res))
    # people <= 0 exactly (not just < 0) fails: people 0 at check time.
    # v2.1: rescue preset as used, as above.
    game = sim.Game(rng=FixedRng(0.99))
    game.turn, game.money, game.people = 1, 50, 4
    game.rescue_used = True
    game.play_turn({"internal": "tax", "military": "drill",
                    "diplo": "probe", "chart": False})
    # tax people -4 -> 0, probe -2 -> -2; money fine -> 民心崩盘
    check("people 0 fails (民心崩盘)",
          game.result()["fail_reason"] == "民心崩盘",
          str(game.result()["fail_reason"]))
    # Illegal choices raise ValueError.
    game = sim.Game(rng=FixedRng(0.99))
    game.army = 100
    try:
        game.play_turn({"internal": "audit", "military": "drill",
                        "diplo": "neighbors", "chart": False})
        check("blocked non-fallback choice rejected", False, "no error raised")
    except ValueError:
        check("blocked non-fallback choice rejected", True)
    try:
        game.play_turn({"internal": "nope", "military": "stock",
                        "diplo": "neighbors", "chart": False})
        check("unknown action id rejected", False, "no error raised")
    except ValueError:
        check("unknown action id rejected", True)


def test_event_choices():
    # T7 A (replay row) vs B: B pays 3 money for +2 people ON TOP of the
    # base event (-2/-3), so it is -1 total vs A (-3+2).
    game_a = sim.Game(rng=FixedRng(0.99))
    for row in EXPECTED[:7]:
        game_a.play_turn({"internal": row[1], "military": row[2],
                          "diplo": row[3], "chart": False})
    check("T7 A ends 49/51/52/46 (replay row)",
          (game_a.money, game_a.people, game_a.army, game_a.diplo)
          == (49, 51, 52, 46),
          f"{game_a.money}/{game_a.people}/{game_a.army}/{game_a.diplo}")
    check("T7 A recorded", game_a.t7_event == "A")
    game_b = sim.Game(rng=FixedRng(0.99))
    for row in EXPECTED[:6]:
        game_b.play_turn({"internal": row[1], "military": row[2],
                          "diplo": row[3], "chart": False})
    game_b.play_turn({"internal": "tax", "military": "stock",
                      "diplo": "neighbors", "chart": False, "t7_event": "B"})
    check("T7 B ends 46/53/52/46 (A minus 3 money, plus 2 people)",
          (game_b.money, game_b.people, game_b.army, game_b.diplo)
          == (46, 53, 52, 46),
          f"{game_b.money}/{game_b.people}/{game_b.army}/{game_b.diplo}")
    check("T7 B total is A total - 1",
          game_b.money + game_b.people + game_b.army + game_b.diplo == 197)
    check("T7 B recorded", game_b.t7_event == "B")
    # T7 B at exactly money 3 at event time is affordable (boundary):
    # money 5, tax/stock/neighbors -> 5+9-4-3-2-2 = 3, then B -3 -> 0.
    game = sim.Game(rng=FixedRng(0.99))
    game.turn, game.money, game.people, game.army, game.diplo = 7, 5, 50, 50, 50
    game.play_turn({"internal": "tax", "military": "stock",
                    "diplo": "neighbors", "chart": False, "t7_event": "B"})
    check("T7 B at money 3 allowed, ends money 0 / people 48",
          game.money == 0 and game.people == 48,
          f"money={game.money} people={game.people}")
    check("T7 B at money 0 does not fail (0 is not < 0)",
          game.over is False)
    # T7 B with money < 3 at event time is rejected BEFORE any mutation.
    game = sim.Game(rng=FixedRng(0.99))
    game.turn, game.money, game.people, game.army, game.diplo = 7, 10, 50, 50, 50
    try:
        game.play_turn({"internal": "relief", "military": "fort",
                        "diplo": "arms", "chart": False, "t7_event": "B"})
        check("T7 B at money < 3 rejected", False, "no error raised")
    except ValueError:
        check("T7 B at money < 3 rejected", True)
    check("rejected T7 B leaves game untouched (turn 7, money 10)",
          game.turn == 7 and game.money == 10 and game.over is False,
          f"turn={game.turn} money={game.money}")
    # T7 B on the wrong turn, and an invalid value, are rejected.
    game = sim.Game(rng=FixedRng(0.99))
    try:
        game.play_turn({"internal": "tax", "military": "stock",
                        "diplo": "neighbors", "chart": False, "t7_event": "B"})
        check("T7 B on turn 1 rejected", False, "no error raised")
    except ValueError:
        check("T7 B on turn 1 rejected", True)
    try:
        game.play_turn({"internal": "tax", "military": "stock",
                        "diplo": "neighbors", "chart": False, "t7_event": "C"})
        check("invalid event choice rejected", False, "no error raised")
    except ValueError:
        check("invalid event choice rejected", True)
    # T8 B: same money/people/army/diplo as the replay row, but no clue.
    game = sim.Game(rng=FixedRng(0.99))
    for row in EXPECTED[:7]:
        game.play_turn({"internal": row[1], "military": row[2],
                        "diplo": row[3], "chart": False})
    game.play_turn({"internal": "tax", "military": "stock",
                    "diplo": "neighbors", "chart": False, "t8_event": "B"})
    check("T8 B ends 47/50/54/50 like A, but clues stay 0",
          (game.money, game.people, game.army, game.diplo, game.clues)
          == (47, 50, 54, 50, 0),
          f"{game.money}/{game.people}/{game.army}/{game.diplo} clues={game.clues}")
    check("T8 B recorded", game.t8_event == "B")
    # T8 B after a T7 B is banned.
    game = sim.Game(rng=FixedRng(0.99))
    for row in EXPECTED[:6]:
        game.play_turn({"internal": row[1], "military": row[2],
                        "diplo": row[3], "chart": False})
    game.play_turn({"internal": "tax", "military": "stock",
                    "diplo": "neighbors", "chart": False, "t7_event": "B"})
    try:
        game.play_turn({"internal": "tax", "military": "stock",
                        "diplo": "neighbors", "chart": False, "t8_event": "B"})
        check("T8 B after T7 B rejected", False, "no error raised")
    except ValueError:
        check("T8 B after T7 B rejected", True)


def test_rescue():
    # Money collapse at T10: rescued once, money pulled back to exactly 0,
    # people pays -2; the game continues.
    game = sim.Game(rng=FixedRng(0.99))
    game.turn, game.money, game.people, game.army, game.diplo = 10, 0, 50, 50, 50
    game.play_turn({"internal": "relief", "military": "fort",
                    "diplo": "arms", "chart": False})
    # money 0-7-6-7-2-2 = -24 -> rescue; people 50+13-1 = 62 -> -2 = 60.
    check("T10 money collapse rescued, game continues",
          game.over is False and game.fail_reason is None,
          f"over={game.over} fail={game.fail_reason}")
    check("rescue recorded once (turn 10, kind money)",
          game.rescue_used is True and game.rescue_turn == 10
          and game.rescue_detail == {"kind": "money", "cost": {"people": -2}},
          str(game.rescue_detail))
    check("rescued money is exactly 0", game.money == 0, str(game.money))
    check("rescue cost people -2 (62 -> 60)", game.people == 60, str(game.people))
    check("rescue in history", game.history[0]["rescue"] is not None
          and game.history[0]["rescue"]["kind"] == "money")
    check("rescued game keeps its played actions",
          game.action_counts == {"relief": 1, "fort": 1, "arms": 1},
          str(game.action_counts))
    # A second collapse ends the game directly -- no second rescue.
    game.money, game.people = 0, 50
    game.play_turn({"internal": "relief", "military": "fort",
                    "diplo": "arms", "chart": False})
    # money 0-7-6-7-2 = -22 (T11 event has no money fx).
    res = game.result()
    check("second collapse ends the game",
          game.over is True and res["fail_reason"] == "国库见底"
          and res["fail_turn"] == 11, str(res))
    check("rescue still marked used once", game.rescue_used is True
          and game.rescue_turn == 10)
    # People collapse: people pulled back to 1, money pays -2.
    game = sim.Game(rng=FixedRng(0.99))
    game.turn, game.money, game.people, game.army, game.diplo = 10, 50, 4, 50, 50
    game.play_turn({"internal": "tax", "military": "drill",
                    "diplo": "probe", "chart": False})
    # people 4-4-2-1 = -3 -> rescue; money 50+7-5-2-2-2 = 46 -> -2 = 44.
    check("people collapse rescued, people back to 1",
          game.over is False and game.people == 1, str(game.people))
    check("people rescue costs money -2 (46 -> 44)",
          game.money == 44, str(game.money))
    check("people rescue kind recorded",
          game.rescue_detail == {"kind": "people", "cost": {"money": -2}},
          str(game.rescue_detail))
    # Both collapsing at once: both pulled to the safe line, no cost.
    game = sim.Game(rng=FixedRng(0.99))
    game.turn, game.money, game.people, game.army, game.diplo = 3, 0, 2, 50, 50
    game.play_turn({"internal": "tax", "military": "drill",
                    "diplo": "neighbors", "chart": False})
    # money 0+9-5-3-2 = -1; people 2-4+2-1-2 = -3.
    check("both collapse rescued to money 0 / people 1, no cost",
          game.over is False and game.money == 0 and game.people == 1,
          f"money={game.money} people={game.people}")
    check("both-collapse rescue kind recorded",
          game.rescue_detail == {"kind": "both", "cost": None},
          str(game.rescue_detail))
    # Army collapse is NOT rescuable.
    game = sim.Game(rng=FixedRng(0.99))
    game.turn, game.money, game.people, game.army, game.diplo = 9, 50, 50, 0, 50
    game.play_turn({"internal": "tax", "military": "stock",
                    "diplo": "neighbors", "chart": False})
    # army 0+2-3 (T9 event) = -1; money/people fine.
    res = game.result()
    check("army collapse is not rescued",
          game.over is True and res["fail_reason"] == "军无战心"
          and game.rescue_used is False, str(res))
    # A rescued game that ends at money 0 is still downgraded one tier at
    # settlement (money < 1 shortfall): total 230 would be 根基已固, the
    # money-0 shortfall drops it to 勉强稳住. v2.3-149: settlement is at
    # T149 now (the same arithmetic, played on the treaty turn).
    # v2.4: T149 blockade is -1/0 (was -2/-1), so the setup money is 10
    # (was 11) to still land on exactly 0.
    game = sim.Game(rng=FixedRng(0.99))
    game.turn, game.money, game.people, game.army, game.diplo = 10, 0, 50, 50, 50
    game.play_turn({"internal": "relief", "military": "fort",
                    "diplo": "arms", "chart": False})
    check("rescue fired before settlement test", game.rescue_used is True)
    game.turn, game.money, game.people, game.army, game.diplo = 149, 10, 70, 80, 70
    game.play_turn({"internal": "smallrelief", "military": "stock",
                    "diplo": "probe", "chart": False})
    # money 10-3-4-2-1 = 0; people 70+6+2-2 = 76; army 82; diplo 72.
    res = game.result()
    check("rescued game ends money 0 / total 230",
          res["survived"] and res["total"] == 230
          and res["final"]["money"] == 0, str(res))
    check("money-0 shortfall downgrades 根基已固 -> 勉强稳住",
          res["base_rating"] == "根基已固" and res["rating"] == "勉强稳住",
          str(res))
    check("shortfall listed as money 0",
          res["shortfalls"] == [{"stat": "money", "value": 0, "line": 1}],
          str(res["shortfalls"]))
    check("T149 settlement carries the epilogue (army 82 / diplo 72)",
          res["epilogue"] == {"choice": "capture", "ships_captured": 3,
                              "ships_kept": 3, "bonus": 15,
                              "label": "俘获整支分舰队"},
          str(res["epilogue"]))
    check("epilogue bonus does not change the graded total",
          res["total"] == 230, str(res["total"]))


def test_replay_243():
    """v2.3 regression: the 243 beam-optimal route still replays exactly
    for T1-T20 (3/55/85/100, total 243, 根基已固 under the 208/172 lines).
    The game no longer settles at T20 (NUM_TURNS = 149), so the total and
    rating here come from grading the T20 position, which is the same
    arithmetic grade() applies at settlement."""
    game = sim.Game(rng=FixedRng(0.99))
    for row in ROUTE_243:
        (turn, internal, military, diplo, chart,
         money, people, army, dip, coast, clues) = row
        game.play_turn({"internal": internal, "military": military,
                        "diplo": diplo, "chart": chart})
        got = (game.money, game.people, game.army, game.diplo,
               game.coast, game.clues)
        want = (money, people, army, dip, coast, clues)
        check(f"243 replay T{turn} {internal}/{military}/{diplo}",
              got == want, f"got {got}, want {want}")
    res = game.result()
    check("243 replay ends 3/55/85/100",
          (res["final"]["money"], res["final"]["people"],
           res["final"]["army"], res["final"]["diplo"]) == (3, 55, 85, 100),
          str(res["final"]))
    check("243 replay total 243", res["total"] == 243, str(res["total"]))
    check("243 replay rating 根基已固 (>= 208, no shortfall)",
          res["base_rating"] == "根基已固" and res["rating"] == "根基已固"
          and res["shortfalls"] == [], str(res))
    check("243 replay game continues past T20 (149-turn game)",
          game.over is False and game.turn == 21,
          f"over={game.over} turn={game.turn}")


def test_full_game_dates():
    # Turn dates: T1 = 1801-05-14, +10 days/turn. Philadelphia grounds
    # 1803-10-31 = T91 EXACTLY (900 days after T1) -- the "~89" in the
    # task brief was off by two turns; the simulator uses 91.
    check("NUM_TURNS is 149", sim.NUM_TURNS == 149, str(sim.NUM_TURNS))
    check("EVENTS has 149 entries", len(sim.EVENTS) == 149,
          str(len(sim.EVENTS)))
    check("T1 date 1801-05-14",
          sim.turn_date(1).isoformat() == "1801-05-14")
    check("T91 date 1803-10-31 (Philadelphia grounds)",
          sim.turn_date(91).isoformat() == "1803-10-31")
    check("T101 date 1804-02-08 (Philadelphia burned, Feb 16 in-turn)",
          sim.turn_date(101).isoformat() == "1804-02-08")
    check("T118 date 1804-07-27 (first bombardment Aug 3 in-turn)",
          sim.turn_date(118).isoformat() == "1804-07-27")
    check("T145 date 1805-04-23 (Derna falls Apr 27 in-turn)",
          sim.turn_date(145).isoformat() == "1805-04-23")
    check("T149 date 1805-06-02 (treaty Jun 4 in-turn)",
          sim.turn_date(149).isoformat() == "1805-06-02")
    check("T91 event is the philadelphia marker",
          sim.EVENTS[90]["fx"] == "philadelphia")
    check("T118-121 events are bombard markers",
          all(sim.EVENTS[t - 1]["fx"] == "bombard"
              for t in (118, 119, 120, 121)))
    check("T145 event is the derna marker",
          sim.EVENTS[144]["fx"] == "derna")
    check("T149 event is the treaty marker",
          sim.EVENTS[148]["fx"] == "treaty")
    check("T37 anchor is the Morris squadron",
          sim.EVENTS[36]["fx"] == {"army": -2, "people": -1})
    check("T93 anchor is US reinforcements",
          sim.EVENTS[92]["fx"] == {"army": -2, "people": -2})
    money_net = sum(e.get("money", 0) for e in sim.BASE_CYCLE_21_149)
    people_net = sum(e.get("people", 0) for e in sim.BASE_CYCLE_21_149)
    check("base cycle nets money 0 / people -3 per 10 turns",
          (money_net, people_net) == (0, -3),
          f"money {money_net}, people {people_net}")


def _set_game(turn, money, people, army, diplo, coast=2, derna=2):
    game = sim.Game(rng=FixedRng(0.99))
    game.turn = turn
    game.money, game.people, game.army, game.diplo = money, people, army, diplo
    game.coast = coast
    game.derna = derna
    return game


def test_philadelphia():
    # T91, coast 3, take the prisoners. Tax at T91 yields 5 (T13+).
    game = _set_game(91, 50, 50, 50, 50, coast=3)
    game.play_turn({"internal": "tax", "military": "stock",
                    "diplo": "neighbors", "chart": False, "prisoner": True})
    # money 50+5-4-3-2 = 46; people 50-4+2+2-1 = 49; army 52; diplo 54.
    # No upkeep on T91 itself (upkeep starts T92, step 2 is before step 3).
    check("T91 coast 3 + prisoner: captured, ends 46/49/52/54",
          (game.money, game.people, game.army, game.diplo) == (46, 49, 52, 54)
          and game.prisoners_held is True
          and game.philadelphia_outcome == "captured",
          f"{game.money}/{game.people}/{game.army}/{game.diplo} "
          f"{game.philadelphia_outcome}")
    check("prisoner card recorded in history",
          game.history[0]["card_event"] == "prisoner_taken")
    # T92: pause skips the cycle event (people -1); blockade -2/-1 and
    # upkeep -1 still apply. T93: pause skips the reinforcement anchor.
    game.play_turn({"internal": "tax", "military": "stock",
                    "diplo": "neighbors", "chart": False})
    check("T92 pause: event skipped, ends 41/48/54/58",
          (game.money, game.people, game.army, game.diplo) == (41, 48, 54, 58)
          and game.history[1]["event_paused"] is True,
          f"{game.money}/{game.people}/{game.army}/{game.diplo}")
    game.play_turn({"internal": "tax", "military": "stock",
                    "diplo": "neighbors", "chart": False})
    check("T93 pause: reinforcement anchor skipped, ends 36/47/56/62",
          (game.money, game.people, game.army, game.diplo) == (36, 47, 56, 62)
          and game.history[2]["event_paused"] is True,
          f"{game.money}/{game.people}/{game.army}/{game.diplo}")
    # T94 (no pause): cycle {} -- upkeep still -1.
    game.play_turn({"internal": "tax", "military": "stock",
                    "diplo": "neighbors", "chart": False})
    check("T94 no pause, upkeep continues, ends 31/46/58/66",
          (game.money, game.people, game.army, game.diplo) == (31, 46, 58, 66)
          and game.history[3]["event_paused"] is False,
          f"{game.money}/{game.people}/{game.army}/{game.diplo}")
    # T95 ransom: accept pays +10 and releases (upkeep applied in step 2
    # first, since the prisoners are still held then).
    game.play_turn({"internal": "tax", "military": "stock",
                    "diplo": "neighbors", "chart": False, "ransom": "accept"})
    # money 31+5-4-3-2-1+10 = 36; people 46-4+2+2-1-2 (T95 cycle) = 43.
    check("T95 ransom accept: +10, released, ends 36/43/60/70",
          (game.money, game.people, game.army, game.diplo) == (36, 43, 60, 70)
          and game.prisoners_held is False
          and game.ransom_choice == "accept",
          f"{game.money}/{game.people}/{game.army}/{game.diplo} "
          f"held={game.prisoners_held}")
    # T95 ransom: refuse forgoes the +10 and keeps the prisoners.
    game = _set_game(91, 50, 50, 50, 50, coast=3)
    game.prisoners_held = True
    game.prisoner_turn = 91
    game.turn = 95
    game.play_turn({"internal": "tax", "military": "stock",
                    "diplo": "neighbors", "chart": False})
    # money 50+5-4-3-2-1 = 45; people 50-4+2+2-1-2 = 47.
    check("T95 ransom refuse (default): no +10, still held, ends 45/47",
          (game.money, game.people) == (45, 47)
          and game.prisoners_held is True
          and game.ransom_choice == "refuse",
          f"{game.money}/{game.people} held={game.prisoners_held}")
    # Coast 2 + fort on T91: predicted coast 3, grounding still happens.
    game = _set_game(91, 50, 50, 50, 50, coast=2)
    game.play_turn({"internal": "tax", "military": "fort",
                    "diplo": "neighbors", "chart": False, "prisoner": True})
    check("T91 coast 2 + fort: grounds, captured, ends 44/47/55/54",
          (game.money, game.people, game.army, game.diplo) == (44, 47, 55, 54)
          and game.prisoners_held is True,
          f"{game.money}/{game.people}/{game.army}/{game.diplo}")
    # Coast 2, no fort: Philadelphia escapes (army -2), no card.
    game = _set_game(91, 50, 50, 50, 50, coast=2)
    game.play_turn({"internal": "tax", "military": "stock",
                    "diplo": "neighbors", "chart": False})
    check("T91 coast 2, no fort: escapes, army -2, ends 46/49/50/54",
          (game.money, game.people, game.army, game.diplo) == (46, 49, 50, 54)
          and game.prisoners_held is False
          and game.philadelphia_outcome == "escaped",
          f"{game.money}/{game.people}/{game.army}/{game.diplo} "
          f"{game.philadelphia_outcome}")
    # Coast 3, decline the card: grounds but no prisoners, no upkeep.
    game = _set_game(91, 50, 50, 50, 50, coast=3)
    game.play_turn({"internal": "tax", "military": "stock",
                    "diplo": "neighbors", "chart": False})
    check("T91 coast 3, decline: grounded_declined, no prisoners",
          game.prisoners_held is False
          and game.philadelphia_outcome == "grounded_declined")
    # Illegal uses raise before any mutation.
    game = _set_game(91, 50, 50, 50, 50, coast=2)
    try:
        game.play_turn({"internal": "tax", "military": "stock",
                        "diplo": "neighbors", "chart": False, "prisoner": True})
        check("prisoner at coast 2 without fort rejected", False, "no error")
    except ValueError:
        check("prisoner at coast 2 without fort rejected", True)
    check("rejected prisoner leaves game untouched",
          game.turn == 91 and game.money == 50 and not game.prisoners_held)
    game = _set_game(90, 50, 50, 50, 50, coast=3)
    try:
        game.play_turn({"internal": "tax", "military": "stock",
                        "diplo": "neighbors", "chart": False, "prisoner": True})
        check("prisoner on T90 rejected", False, "no error")
    except ValueError:
        check("prisoner on T90 rejected", True)
    game = _set_game(95, 50, 50, 50, 50, coast=3)
    try:
        game.play_turn({"internal": "tax", "military": "stock",
                        "diplo": "neighbors", "chart": False,
                        "ransom": "accept"})
        check("ransom accept without prisoners rejected", False, "no error")
    except ValueError:
        check("ransom accept without prisoners rejected", True)


def test_ottoman():
    # T92, prisoners held, money 50, people 50: tribute -15, people -5,
    # Derna 2 -> 4, blockade lifted (no -2/-1), upkeep -1 still applies,
    # T92 event paused (prisoners held).
    game = _set_game(92, 50, 50, 50, 50, coast=3)
    game.prisoners_held = True
    game.prisoner_turn = 91
    game.play_turn({"internal": "tax", "military": "stock",
                    "diplo": "neighbors", "chart": False, "ottoman": True})
    # money 50-15+5-4-3-1 = 32; people 50-5-4+2+2 = 45.
    check("T92 ottoman: tribute paid, Derna 4, ends 32/45/52/54",
          (game.money, game.people, game.army, game.diplo) == (32, 45, 52, 54)
          and game.derna == 4 and game.ottoman_taken is True
          and game.ottoman_left == 23,
          f"{game.money}/{game.people}/{game.army}/{game.diplo} "
          f"derna={game.derna} left={game.ottoman_left}")
    # T93: still no blockade (relief), pause still skips the event.
    game.play_turn({"internal": "tax", "military": "stock",
                    "diplo": "neighbors", "chart": False})
    check("T93 ottoman relief: no blockade, ends 29/45/54/58",
          (game.money, game.people, game.army, game.diplo) == (29, 45, 54, 58)
          and game.ottoman_left == 22,
          f"{game.money}/{game.people}/{game.army}/{game.diplo} "
          f"left={game.ottoman_left}")
    # Relief expiry: ottoman_left 1 -> blockade skipped this turn, then 0;
    # next turn the blockade returns.
    game = _set_game(100, 50, 50, 50, 50, coast=3)
    game.ottoman_taken = True
    game.ottoman_left = 1
    game.play_turn({"internal": "tax", "military": "stock",
                    "diplo": "neighbors", "chart": False})
    # money 50+5-4-3 = 48 (no blockade); people 50-4+2+2+1 (T100 cycle) = 51.
    check("last relief turn: no blockade, ends 48/51, left 0",
          (game.money, game.people) == (48, 51) and game.ottoman_left == 0,
          f"{game.money}/{game.people} left={game.ottoman_left}")
    game.play_turn({"internal": "tax", "military": "stock",
                    "diplo": "neighbors", "chart": False})
    # T101 anchor (burning): money 48+5-4-3-2 = 44; people 51-4+2+2-1-2 = 48.
    check("relief expired: blockade returns at T101, ends 44/48",
          (game.money, game.people) == (44, 48),
          f"{game.money}/{game.people}")
    # Prerequisite failures raise before mutation.
    game = _set_game(92, 14, 50, 50, 50, coast=3)
    game.prisoners_held = True
    try:
        game.play_turn({"internal": "tax", "military": "stock",
                        "diplo": "neighbors", "chart": False, "ottoman": True})
        check("ottoman at money 14 rejected", False, "no error")
    except ValueError:
        check("ottoman at money 14 rejected", True)
    game = _set_game(92, 50, 39, 50, 50, coast=3)
    game.prisoners_held = True
    try:
        game.play_turn({"internal": "tax", "military": "stock",
                        "diplo": "neighbors", "chart": False, "ottoman": True})
        check("ottoman at people 39 rejected", False, "no error")
    except ValueError:
        check("ottoman at people 39 rejected", True)
    game = _set_game(92, 50, 50, 50, 50, coast=3)
    try:
        game.play_turn({"internal": "tax", "military": "stock",
                        "diplo": "neighbors", "chart": False, "ottoman": True})
        check("ottoman without prisoners rejected", False, "no error")
    except ValueError:
        check("ottoman without prisoners rejected", True)
    game = _set_game(97, 50, 50, 50, 50, coast=3)
    game.prisoners_held = True
    try:
        game.play_turn({"internal": "tax", "military": "stock",
                        "diplo": "neighbors", "chart": False, "ottoman": True})
        check("ottoman on T97 (after 1804) rejected", False, "no error")
    except ValueError:
        check("ottoman on T97 (after 1804) rejected", True)
    game = _set_game(92, 50, 50, 50, 50, coast=3)
    game.prisoners_held = True
    game.ottoman_taken = True
    try:
        game.play_turn({"internal": "tax", "military": "stock",
                        "diplo": "neighbors", "chart": False, "ottoman": True})
        check("second ottoman rejected", False, "no error")
    except ValueError:
        check("second ottoman rejected", True)


def test_derna_lure():
    # Derna reinforcement: -4 money, +1 defense (step 0, not an action).
    # v2.4: T50 blockade is 0 (was -2/-1): money 20-4+5-4-3 = 14, people
    # 50-4+2+2+1 (T50 cycle) = 51.
    game = _set_game(50, 20, 50, 50, 50)
    game.play_turn({"internal": "tax", "military": "stock",
                    "diplo": "neighbors", "chart": False,
                    "derna_reinforce": True})
    # money 20-4+5-4-3 = 14; people 50-4+2+2+1 (T50 cycle) = 51.
    check("Derna reinforce: -4 money, Derna 2 -> 3, ends 14/51",
          (game.money, game.people) == (14, 51) and game.derna == 3,
          f"{game.money}/{game.people} derna={game.derna}")
    game = _set_game(50, 20, 50, 50, 50, derna=5)
    try:
        game.play_turn({"internal": "tax", "military": "stock",
                        "diplo": "neighbors", "chart": False,
                        "derna_reinforce": True})
        check("reinforce at Derna 5 rejected", False, "no error")
    except ValueError:
        check("reinforce at Derna 5 rejected", True)
    game = _set_game(20, 20, 50, 50, 50)
    try:
        game.play_turn({"internal": "tax", "military": "stock",
                        "diplo": "neighbors", "chart": False,
                        "derna_reinforce": True})
        check("reinforce on T20 rejected", False, "no error")
    except ValueError:
        check("reinforce on T20 rejected", True)
    # Lure arming: -6 money, needs prisoners. (Prisoners are held here, so
    # the -1 upkeep also applies this turn.)
    game = _set_game(100, 20, 50, 50, 50)
    game.prisoners_held = True
    game.play_turn({"internal": "tax", "military": "stock",
                    "diplo": "neighbors", "chart": False, "lure_arm": True})
    # money 20-6+5-4-3-2-1 = 9; people 50-4+2+2-1+1 (T100 cycle) = 50.
    check("lure armed: -6 money, ends 9/50",
          (game.money, game.people) == (9, 50) and game.lure_armed is True,
          f"{game.money}/{game.people} lure={game.lure_armed}")
    game = _set_game(100, 20, 50, 50, 50)
    try:
        game.play_turn({"internal": "tax", "military": "stock",
                        "diplo": "neighbors", "chart": False, "lure_arm": True})
        check("lure without prisoners rejected", False, "no error")
    except ValueError:
        check("lure without prisoners rejected", True)
    # T145 Derna holds at defense 4: people +2, game continues.
    # v2.4: T145 blockade is -1/0 (was -2/-1): money 47, people 52.
    game = _set_game(145, 50, 50, 50, 50, derna=4)
    game.play_turn({"internal": "tax", "military": "stock",
                    "diplo": "neighbors", "chart": False})
    # money 50+5-4-3-1 = 47; people 50-4+2+2+2 = 52.
    check("T145 Derna 4 holds: +2 people, ends 47/52",
          (game.money, game.people) == (47, 52)
          and game.derna_outcome == "held" and game.derna_lost is False,
          f"{game.money}/{game.people} outcome={game.derna_outcome}")
    # T145 Derna falls, trap armed: +5/+3/+5, game continues, trap recorded.
    # v2.4: money 46, people 55 (blockade -1/0).
    game = _set_game(145, 50, 50, 50, 50, derna=2)
    game.lure_armed = True
    game.prisoners_held = True
    game.play_turn({"internal": "tax", "military": "stock",
                    "diplo": "neighbors", "chart": False})
    # money 50+5-4-3-1-1 (upkeep) = 46; people 50-4+2+2+5 = 55;
    # army 50+2+3 = 55; diplo 50+4+5 = 59.
    check("T145 trap triggers: ends 46/55/55/59",
          (game.money, game.people, game.army, game.diplo) == (46, 55, 55, 59)
          and game.trap_triggered is True and game.derna_lost is True
          and game.derna_outcome == "trap",
          f"{game.money}/{game.people}/{game.army}/{game.diplo} "
          f"outcome={game.derna_outcome}")
    # T149 treaty with the trap: +5 favorable-treaty money, and it lands
    # before the failure check (money is -1 after blockade + upkeep, then
    # +5 +10 = 14, so it survives; prisoners are still held here, so the
    # -1 upkeep AND the +10 treaty ransom also apply: 1-1-1+5+10 = 14).
    # v2.4: T149 blockade is -1/0.
    game.turn, game.money, game.people, game.army, game.diplo = \
        149, 10, 50, 50, 50
    game.play_turn({"internal": "smallrelief", "military": "stock",
                    "diplo": "probe", "chart": False})
    # money 10-3-4-2-1-1+5+10 = 14; people 50+6+2-2 = 56.
    res = game.result()
    check("T149 favorable treaty +5 and ransom +10: ends money 14, survived",
          res["survived"] and game.money == 14 and game.people == 56,
          f"money={game.money} people={game.people} "
          f"survived={res['survived']}")
    # T145 Derna falls, no trap, army >= 70: survivable, capital threatened.
    # v2.4: money 47, people 42 (blockade -1/0).
    game = _set_game(145, 50, 50, 75, 50, derna=2)
    game.play_turn({"internal": "tax", "military": "stock",
                    "diplo": "neighbors", "chart": False})
    # money 47; people 50-4+2+2-8 = 42; army 75+2-5 = 72.
    check("T145 fall, army 75: survivable, ends 47/42/72",
          (game.money, game.people, game.army) == (47, 42, 72)
          and game.derna_outcome == "fell_survived"
          and game.capital_threatened is True,
          f"{game.money}/{game.people}/{game.army} "
          f"outcome={game.derna_outcome}")
    # T146: Hamet advances, extra -2 people. (T146 cycle is money +1.)
    # v2.4: money 45, people 40 (blockade -1/0).
    game.play_turn({"internal": "tax", "military": "stock",
                    "diplo": "neighbors", "chart": False})
    # money 47+5-4-3-1+1 = 45; people 42-4+2+2-2 = 40.
    check("T146 capital threatened: extra -2 people, ends 45/40",
          (game.money, game.people) == (45, 40),
          f"{game.money}/{game.people}")
    # T145 Derna falls, no trap, army < 70: defeat, not rescuable.
    game = _set_game(145, 50, 50, 50, 50, derna=2)
    game.play_turn({"internal": "tax", "military": "stock",
                    "diplo": "neighbors", "chart": False})
    res = game.result()
    check("T145 fall, army 50: defeat 德尔纳失守, turn 145",
          game.over is True and res["fail_reason"] == "德尔纳失守"
          and res["fail_turn"] == 145 and game.rescue_used is False,
          str(res))


def test_epilogue():
    # Pure function: army sets the scale, diplo keeps the result.
    check("epilogue army 85 / diplo 60: 3 kept, bonus 15",
          sim.epilogue_outcome(85, 60, "capture")
          == {"choice": "capture", "ships_captured": 3, "ships_kept": 3,
              "bonus": 15, "label": "俘获整支分舰队"})
    check("epilogue army 80 is the 3-ship line",
          sim.epilogue_outcome(80, 50, "capture")["ships_captured"] == 3)
    check("epilogue army 79 drops to 2 ships",
          sim.epilogue_outcome(79, 50, "capture")["ships_captured"] == 2)
    check("epilogue army 60 is the 2-ship line",
          sim.epilogue_outcome(60, 50, "capture")["ships_captured"] == 2)
    check("epilogue army 59 drops to 1 ship",
          sim.epilogue_outcome(59, 50, "capture")["ships_captured"] == 1)
    check("epilogue army 40 is the 1-ship line",
          sim.epilogue_outcome(40, 50, "capture")["ships_captured"] == 1)
    check("epilogue army 39 captures nothing",
          sim.epilogue_outcome(39, 90, "capture")
          == {"choice": "capture", "ships_captured": 0, "ships_kept": 0,
              "bonus": 0, "label": "无功而返"})
    check("epilogue diplo 50 keeps, 49 loses",
          sim.epilogue_outcome(85, 50, "capture")["ships_kept"] == 3
          and sim.epilogue_outcome(85, 49, "capture")["ships_kept"] == 0)
    check("epilogue captured but not kept: 到手又丢了",
          sim.epilogue_outcome(85, 49, "capture")["label"] == "到手又丢了")
    check("epilogue release: 0 ships",
          sim.epilogue_outcome(85, 60, "release")
          == {"choice": "release", "ships_captured": 0, "ships_kept": 0,
              "bonus": 0, "label": "放走舰队"})
    # In-game: default is capture; release is honored on T149 only.
    game = _set_game(149, 50, 50, 85, 60)
    game.play_turn({"internal": "tax", "military": "stock",
                    "diplo": "neighbors", "chart": False})
    res = game.result()
    check("T149 default epilogue captures 3 (army 87 / diplo 64)",
          res["epilogue"] is not None
          and res["epilogue"]["ships_kept"] == 3
          and res["epilogue"]["bonus"] == 15, str(res["epilogue"]))
    game = _set_game(149, 50, 50, 85, 60)
    game.play_turn({"internal": "tax", "military": "stock",
                    "diplo": "neighbors", "chart": False,
                    "epilogue": "release"})
    res = game.result()
    check("T149 epilogue release keeps 0 ships",
          res["epilogue"] is not None
          and res["epilogue"]["ships_kept"] == 0
          and res["epilogue"]["label"] == "放走舰队",
          str(res["epilogue"]))
    # Treaty ransom: prisoners held at T149 pay +10 before grading.
    # v2.4: T149 blockade is -1/0 (was -2/-1): money 11, not 10.
    game = _set_game(149, 5, 50, 50, 50)
    game.prisoners_held = True
    game.play_turn({"internal": "tax", "military": "stock",
                    "diplo": "neighbors", "chart": False})
    # money 5+5-4-3-1-1 (upkeep) +10 (treaty ransom) = 11.
    res = game.result()
    check("T149 treaty ransom +10 (prisoners held)",
          res["survived"] and game.money == 11,
          f"money={game.money} survived={res['survived']}")


def test_rescue_t149_ban():
    # v2.3-149: the rescue is banned on the FINAL turn, now T149 -- a
    # final-turn collapse ends the game directly, because after T149 there
    # is no turn left to live. (v2.2 banned it on T20 when the game was 20
    # turns; T20 collapses are rescued again -- see the T20 checks below.)
    # T149 money collapse: NOT rescued.
    game = sim.Game(rng=FixedRng(0.99))
    game.turn, game.money, game.people, game.army, game.diplo = 149, 0, 50, 50, 50
    game.play_turn({"internal": "relief", "military": "fort",
                    "diplo": "arms", "chart": False})
    # money 0-7-6-7-1 (v2.4 T149 blockade) = -21 (T149 treaty fx is +0 here).
    res = game.result()
    check("T149 money collapse is NOT rescued (国库见底, turn 149)",
          game.over is True and res["fail_reason"] == "国库见底"
          and res["fail_turn"] == 149, str(res))
    check("T149 money collapse leaves rescue unused",
          game.rescue_used is False, str(game.rescue_used))
    # Same setup on T148: still rescued (turns 1-148 unchanged).
    # v2.4: T148 blockade is -1/0 (was -2/-1): money -21 -> rescue, people
    # 50+13-1 (T148 cycle) = 62 -> rescue cost -2 = 60.
    game = sim.Game(rng=FixedRng(0.99))
    game.turn, game.money, game.people, game.army, game.diplo = 148, 0, 50, 50, 50
    game.play_turn({"internal": "relief", "military": "fort",
                    "diplo": "arms", "chart": False})
    # money 0-7-6-7-1 = -21 -> rescue; people 50+13-1 (T148 cycle) = 62
    # -> rescue cost -2 = 60.
    check("T148 money collapse still rescued, game continues",
          game.over is False and game.rescue_used is True
          and game.rescue_turn == 148 and game.money == 0
          and game.people == 60,
          f"over={game.over} money={game.money} people={game.people} "
          f"rescue_turn={game.rescue_turn}")
    # T149 people collapse: NOT rescued.
    game = sim.Game(rng=FixedRng(0.99))
    game.turn, game.money, game.people, game.army, game.diplo = 149, 50, 4, 50, 50
    game.play_turn({"internal": "tax", "military": "drill",
                    "diplo": "probe", "chart": False})
    # people 4-4-2 = -2; money 50+5-5-2-1 (v2.4 T149 blockade) = 47, fine.
    res = game.result()
    check("T149 people collapse is NOT rescued (民心崩盘, turn 149)",
          game.over is True and res["fail_reason"] == "民心崩盘"
          and res["fail_turn"] == 149, str(res))
    check("T149 people collapse leaves rescue unused",
          game.rescue_used is False, str(game.rescue_used))
    # Same setup on T148: still rescued (people back to 1, money pays -2).
    # v2.4: T148 blockade is -1/0 (was -2/-1): money 48-1-2 = 45.
    game = sim.Game(rng=FixedRng(0.99))
    game.turn, game.money, game.people, game.army, game.diplo = 148, 50, 4, 50, 50
    game.play_turn({"internal": "tax", "military": "drill",
                    "diplo": "probe", "chart": False})
    check("T148 people collapse still rescued (people 1, money 45)",
          game.over is False and game.rescue_used is True
          and game.rescue_turn == 148 and game.people == 1
          and game.money == 45,
          f"over={game.over} people={game.people} money={game.money} "
          f"rescue_turn={game.rescue_turn}")
    # T20 money collapse IS rescued now (the ban moved to T149 with the
    # final turn). Same numbers as the old v2.2 T20 test.
    game = sim.Game(rng=FixedRng(0.99))
    game.turn, game.money, game.people, game.army, game.diplo = 20, 0, 50, 50, 50
    game.play_turn({"internal": "relief", "military": "fort",
                    "diplo": "arms", "chart": False})
    check("T20 money collapse is rescued again (ban moved to T149)",
          game.over is False and game.rescue_used is True
          and game.rescue_turn == 20 and game.money == 0,
          f"over={game.over} rescue={game.rescue_used} money={game.money}")


def test_blockade_calendar():
    """v2.4 rule A: the blockade follows a calendar from T21 on.
    T1-T20 (-2/-1 from T3) are unchanged (locked by test_replay and
    test_replay_243). Boundary turns, each from a fixed 50/50/50/50 state
    with tax/stock/neighbors (step 1: money 48, people 50):
    T21 -1/0, T35 -1/0, T36 0, T59 0, T60 -2/-1, T122 -2/-1, T123 -1/0,
    T149 -1/0. Cycle fx: T21 {} (idx 0), T35 people -2 (idx 4),
    T36 money +1 (idx 5), T59 {} (idx 8), T60 people +1 (idx 9),
    T122 anchor people +2, T123 money -1 (idx 2), T149 treaty +0."""
    check("blockade_fx T1-T2 is 0",
          sim.blockade_fx(1) == (0, 0) and sim.blockade_fx(2) == (0, 0))
    check("blockade_fx T3-T20 is -2/-1",
          all(sim.blockade_fx(t) == (-2, -1) for t in range(3, 21)))
    check("blockade_fx T21-T35 is -1/0",
          all(sim.blockade_fx(t) == (-1, 0) for t in range(21, 36)))
    check("blockade_fx T36-T59 is 0",
          all(sim.blockade_fx(t) == (0, 0) for t in range(36, 60)))
    check("blockade_fx T60-T122 is -2/-1",
          all(sim.blockade_fx(t) == (-2, -1) for t in range(60, 123)))
    check("blockade_fx T123-T149 is -1/0",
          all(sim.blockade_fx(t) == (-1, 0) for t in range(123, 150)))
    cases = [
        (21, (47, 50)), (35, (47, 48)), (36, (49, 50)), (59, (48, 50)),
        (60, (46, 50)), (122, (46, 51)), (123, (46, 50)), (149, (47, 50)),
    ]
    for turn, want in cases:
        game = _set_game(turn, 50, 50, 50, 50)
        game.play_turn({"internal": "tax", "military": "stock",
                        "diplo": "neighbors", "chart": False})
        check(f"blockade calendar T{turn} ends {want[0]}/{want[1]}",
              (game.money, game.people) == want,
              f"got {game.money}/{game.people}")
    # Ottoman relief still skips the calendar blockade entirely: T100
    # with one relief turn left ends money 48 (no -2), people 51.
    game = _set_game(100, 50, 50, 50, 50, coast=3)
    game.ottoman_taken = True
    game.ottoman_left = 1
    game.play_turn({"internal": "tax", "military": "stock",
                    "diplo": "neighbors", "chart": False})
    check("ottoman relief still skips the T100 calendar blockade",
          (game.money, game.people) == (48, 51) and game.ottoman_left == 0,
          f"{game.money}/{game.people} left={game.ottoman_left}")


def test_privateer():
    """v2.4 rule B, v2.4-p21 unlock T21 (was T36): military action
    'privateer' (私掠巡航, +3 money / +1 army / -1 people), unlocked at
    T21, under the same blocked / overflow / fallback rules as the other
    military actions."""
    game = _set_game(20, 50, 50, 50, 50)
    ids = [a["id"] for a in
           game.state_for_strategy()["actions"]["military"]]
    check("privateer not offered on T20", "privateer" not in ids, str(ids))
    game = _set_game(21, 50, 50, 50, 50)
    entries = {a["id"]: a for a in
               game.state_for_strategy()["actions"]["military"]}
    check("privateer offered on T21", "privateer" in entries)
    check("privateer fx is +3 money / +1 army / -1 people",
          entries["privateer"]["fx"] == {"money": 3, "army": 1, "people": -1},
          str(entries["privateer"]["fx"]))
    # Choosing it before T21 raises before any mutation.
    game = _set_game(20, 50, 50, 50, 50)
    try:
        game.play_turn({"internal": "tax", "military": "privateer",
                        "diplo": "neighbors", "chart": False})
        check("privateer on T20 rejected", False, "no error")
    except ValueError:
        check("privateer on T20 rejected", True)
    check("rejected privateer leaves game untouched",
          game.turn == 20 and game.money == 50 and not game.over)
    # Played on T21: tax +5/-4, privateer +3/+1/-1, neighbors -3/+4/+2;
    # blockade -1/0; event {} (T21 cycle idx 0).
    game = _set_game(21, 50, 50, 50, 50)
    game.play_turn({"internal": "tax", "military": "privateer",
                    "diplo": "neighbors", "chart": False})
    check("T21 privateer: ends 54/47/51/54",
          (game.money, game.people, game.army, game.diplo) == (54, 47, 51, 54),
          f"{game.money}/{game.people}/{game.army}/{game.diplo}")
    check("privateer counted in action counts",
          game.action_counts == {"tax": 1, "privateer": 1, "neighbors": 1},
          str(game.action_counts))
    # Army 99: privateer is NOT blocked (99+1 = 100, no overflow) and
    # does not overflow-convert: people move only by the action fx.
    game = _set_game(21, 50, 50, 99, 50)
    game.play_turn({"internal": "audit", "military": "privateer",
                    "diplo": "neighbors", "chart": False})
    # money 50+3+3-3-1 = 52; people 50+2-1+2 = 53; army 100; diplo 54.
    check("army 99 + privateer -> army 100, no overflow conversion",
          (game.money, game.people, game.army, game.diplo) == (52, 53, 100, 54),
          f"{game.money}/{game.people}/{game.army}/{game.diplo}")
    # Army 100: all military blocked; the fallback is privateer (capped
    # loss 1, smallest -- stock's is 2), whose army gain is stripped:
    # +3 money / -1 people, army stays 100.
    game = _set_game(21, 50, 50, 100, 50)
    entries = {a["id"]: a for a in
               game.state_for_strategy()["actions"]["military"]}
    check("army 100 (T21+): all military blocked",
          all(a["blocked"] for a in entries.values()))
    check("army 100 (T21+): fallback is privateer",
          entries["privateer"]["fallback"] is True
          and sum(1 for a in entries.values() if a["fallback"]) == 1,
          str({k: (v["blocked"], v["fallback"]) for k, v in entries.items()}))
    game.play_turn({"internal": "audit", "military": "privateer",
                    "diplo": "neighbors", "chart": False})
    # money 50+3+3-3-1 = 52; people 50+2-1+2 = 53; army 100; diplo 54.
    check("fallback privateer: army stays 100, money +3",
          (game.money, game.people, game.army) == (52, 53, 100),
          f"{game.money}/{game.people}/{game.army}")
    # At T20 (privateer locked) army 100 still falls back to stock --
    # the unlock must not change earlier turns.
    game = _set_game(20, 50, 50, 100, 50)
    entries = {a["id"]: a for a in
               game.state_for_strategy()["actions"]["military"]}
    check("army 100 on T20: fallback is still stock",
          entries["stock"]["fallback"] is True
          and sum(1 for a in entries.values() if a["fallback"]) == 1,
          str({k: (v["blocked"], v["fallback"]) for k, v in entries.items()}))


def main():
    test_replay()
    test_replay_243()
    test_tax_yield()
    test_blocked_vs_overflow()
    test_probe_collapse()
    test_chart()
    test_failure_order_and_clamp()
    test_event_choices()
    test_rescue()
    test_rescue_t149_ban()
    test_full_game_dates()
    test_philadelphia()
    test_ottoman()
    test_derna_lure()
    test_epilogue()
    test_blockade_calendar()
    test_privateer()
    print()
    if FAILURES:
        print(f"FAILED: {len(FAILURES)} check(s)")
        for failure in FAILURES:
            print("  - " + failure)
        return 1
    print("ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
