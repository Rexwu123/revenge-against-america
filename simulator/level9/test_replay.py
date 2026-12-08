#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第 9 关多米尼加回归测试：python3 test_replay.py"""
import random
import sys
from datetime import date, timedelta

import sim

FAILED = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        FAILED.append(name)


def fresh(seed=0):
    return sim.Game(random.Random(seed))


def main():
    # 时间锚点
    check("T1 date", sim.turn_date(1) == date(1963, 9, 25))
    check("uprising in T58", sim.turn_date(58) <= date(1965, 4, 24)
          < sim.turn_date(58) + timedelta(days=10))
    check("US landing in T59", sim.turn_date(59) <= date(1965, 4, 28)
          < sim.turn_date(59) + timedelta(days=10))
    check("ceasefire in T71", sim.turn_date(71) <= date(1965, 9, 3)
          < sim.turn_date(71) + timedelta(days=10))
    check("T101 date", sim.turn_date(101) == date(1966, 6, 21))

    # 开局数值（任务书给定）
    g = fresh()
    check("initial", (g.money, g.people, g.army, g.diplo) == (35, 65, 30, 30))
    check("defense start", g.defense == 1)

    # 牌链：动员 2 次 + T15 拒绝劝降后武装平民牌可打
    g = fresh(1)
    g.play_turn({"internal": "mobilize", "military": "drill",
                 "diplo": "contact_latin"})
    g.play_turn({"internal": "mobilize", "military": "drill",
                 "diplo": "contact_latin"})
    for _ in range(12):
        g.play_turn({"internal": "tax", "military": "drill",
                     "diplo": "europe"})
    # 到 T15：拒绝劝降
    check("at T15", g.turn == 15)
    g.play_turn({"internal": "tax", "military": "drill", "diplo": "europe"},
                choice_refuse=True)
    check("refused offer", g.refused_offer)
    g.people = max(g.people, 55)
    check("civilians ready T16", g.card_ready("civilians"))
    army_before, money_before = g.army, g.money
    people_before = g.people
    check("play civilians", g.play_card("civilians"))
    check("civilians fx", g.army == min(100, army_before + 20)
          and g.money == money_before - 8
          and g.people == min(100, people_before + 15))
    g.contacts = 2
    g.money = max(g.money, 55)
    g.people = max(g.people, 55)
    check("mediation ready", g.card_ready("mediation"))
    army_before, money_before = g.army, g.money
    check("play mediation", g.play_card("mediation"))
    check("mediation fx", g.army == min(100, army_before + 20)
          and g.money == money_before - 12 and g.diplo >= 30)

    # 接受劝降即输
    g = fresh(2)
    g.turn = 15
    g.event(choice_refuse=False)
    check("accept offer loses", not g.alive and g.death_cause == "surrendered")

    # 没拿武装平民牌：T58 起义被镇压即输
    g = fresh(3)
    g.turn = 58
    g.event()
    check("no civilians -> uprising crushed", not g.alive
          and g.death_cause == "uprising_crushed")

    # 隐藏牌：武装平民牌 + 埋伏>=3 + 防线<=3，T71 巷战陷阱发动
    g = fresh(4)
    g.cards["civilians"] = True
    g.trap_prep = 3
    g.defense = 3
    g.army = 50
    g.turn = 71
    check("trap ready", g.card_ready("trap"))
    check("play trap", g.play_card("trap"))
    check("trap sprung holds", g.event() == "trap_sprung" and g.alive)

    # 防线堆到 4 则隐藏牌不可打
    g = fresh(5)
    g.cards["civilians"] = True
    g.trap_prep = 3
    g.defense = 4
    g.turn = 40
    check("trap blocked by barricade", not g.card_ready("trap"))

    # 无调解无陷阱：T71 被围死直接输
    g = fresh(6)
    g.turn = 71
    check("encircled", g.event() == "encircled" and not g.alive
          and g.death_cause == "encircled")

    # 有调解牌：T71 停火守住
    g = fresh(7)
    g.cards["civilians"] = True
    g.cards["mediation"] = True
    g.turn = 71
    check("mediation holds", g.event() == "mediation_holds" and g.alive)

    # 效忠派清洗：民心/金钱见底才被连根拔起
    g = fresh(8)
    g.turn = 30
    g.people, g.money = 15, 3
    check("purged when broke", g.event() == "purged" and not g.alive)
    g = fresh(9)
    g.turn = 30
    g.people, g.money = 40, 30
    check("purge survivable", g.event() == "loyalist_purge" and g.alive)

    # 绝境求生：救金钱崩盘，T101 禁用
    g = fresh(10)
    g.money = -3
    g.check_fail()
    check("rescue saves money", g.alive and g.rescue_used and g.money == 0)
    g = fresh(11)
    g.turn = sim.NUM_TURNS
    g.money = -3
    g.check_fail()
    check("rescue banned T101", not g.alive and g.death_cause == "bankrupt")

    # 非法行动报错
    g = fresh(12)
    try:
        g.play_turn({"internal": "drill", "military": "drill",
                     "diplo": "contact_latin"})
        check("illegal action raises", False)
    except ValueError:
        check("illegal action raises", True)

    # 尾声：军事定规模，外交定保住；博什回国参选是加分
    g = fresh(13)
    g.army, g.diplo, g.people = 95, 50, 60
    check("epilogue best + Bosch", g.epilogue("breakthrough")
          == ("突破整条封锁线，博什回国参选", 20))
    g.army, g.diplo = 95, 10
    check("epilogue lost ground", g.epilogue("breakthrough") == ("到手又丢了", 0))
    g.army, g.diplo = 20, 60
    check("epilogue empty", g.epilogue("breakthrough") == ("空手而归", 0))
    check("epilogue consolidate", g.epilogue("consolidate") == ("全身而退", 0))

    # 评级线 317/261（最优 373 的 85%/70%），短板只降一档
    check("grade hi", sim.grade(317, 50, 50, 90, 44) == "根基已固")
    check("grade mid", sim.grade(261, 50, 50, 90, 3) == "根基不稳")
    check("grade mid clean", sim.grade(261, 40, 50, 80, 23) == "勉强稳住")
    check("grade low", sim.grade(260, 40, 50, 80, 22) == "根基不稳")
    check("grade shortboard", sim.grade(350, 0, 70, 100, 90) == "勉强稳住")

    # 整局冒烟
    ok = True
    for strategy in sim.REASONABLE + ["no_cards", "random"]:
        for seed in range(20):
            r = sim.run_game(strategy, seed)
            if r["survived"] and "epilogue" not in r:
                ok = False
    check("full-game smoke 160 games", ok)

    if FAILED:
        print("FAILED:", FAILED)
        sys.exit(1)
    print("ALL PASS")


if __name__ == "__main__":
    main()
