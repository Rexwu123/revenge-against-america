#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第 11 关巴拿马回归测试：python3 test_replay.py"""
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
    check("T1 date", sim.turn_date(1) == date(1988, 1, 1))
    check("indictment in T4", sim.turn_date(4) <= date(1988, 2, 4)
          < sim.turn_date(4) + timedelta(days=10))
    check("march coup in T8", sim.turn_date(8) <= date(1988, 3, 16)
          < sim.turn_date(8) + timedelta(days=10))
    check("election in T50", sim.turn_date(50) <= date(1989, 5, 7)
          < sim.turn_date(50) + timedelta(days=10))
    check("giroldi coup in T65", sim.turn_date(65) <= date(1989, 10, 3)
          < sim.turn_date(65) + timedelta(days=10))
    check("invasion in T72", sim.turn_date(72) <= date(1989, 12, 20)
          < sim.turn_date(72) + timedelta(days=10))
    check("nunciature in T73", sim.turn_date(73) <= date(1989, 12, 24)
          < sim.turn_date(73) + timedelta(days=10))
    check("T76 date", sim.turn_date(76) == date(1990, 1, 20))

    # 开局数值（任务书给定）
    g = fresh()
    check("initial", (g.money, g.people, g.army, g.diplo) == (50, 40, 35, 20))
    check("defense start", g.defense == 1)

    # 牌链：动员 2 次 + T18 拒绝劝降后化整为零牌可打
    g = fresh(1)
    g.play_turn({"internal": "mobilize", "military": "drill",
                 "diplo": "contact_latin"})
    g.play_turn({"internal": "mobilize", "military": "drill",
                 "diplo": "contact_latin"})
    for _ in range(15):
        g.play_turn({"internal": "tax", "military": "drill",
                     "diplo": "europe"})
    # 到 T18：拒绝劝降
    check("at T18", g.turn == 18)
    g.play_turn({"internal": "tax", "military": "drill", "diplo": "europe"},
                choice_refuse=True)
    check("refused offer", g.refused_offer)
    g.people = max(g.people, 55)
    check("guerrilla ready T19", g.card_ready("guerrilla"))
    army_before, money_before = g.army, g.money
    people_before = g.people
    check("play guerrilla", g.play_card("guerrilla"))
    check("guerrilla fx", g.army == min(100, army_before + 20)
          and g.money == money_before - 8
          and g.people == min(100, people_before + 15))
    g.contacts = 2
    g.money = max(g.money, 55)
    g.people = max(g.people, 55)
    check("canal ready", g.card_ready("canal"))
    army_before, money_before = g.army, g.money
    check("play canal", g.play_card("canal"))
    check("canal fx", g.army == min(100, army_before + 20)
          and g.money == money_before - 12 and g.diplo >= 20)

    # 接受劝降即输
    g = fresh(2)
    g.turn = 18
    g.event(choice_refuse=False)
    check("accept offer loses", not g.alive and g.death_cause == "surrendered")

    # 没拿化整为零牌：T72 入侵即输
    g = fresh(3)
    g.turn = 72
    g.event()
    check("no guerrilla -> invaded", not g.alive
          and g.death_cause == "invaded")

    # 隐藏牌：化整为零牌 + 撤退通道>=3 + 防线<=3，T73 使馆关口守住
    g = fresh(4)
    g.cards["guerrilla"] = True
    g.trap_prep = 3
    g.defense = 3
    g.army = 50
    g.turn = 73
    check("nunciature ready", g.card_ready("nunciature"))
    check("play nunciature", g.play_card("nunciature"))
    check("nunciature safe holds", g.event() == "nunciature_safe" and g.alive)

    # 防线堆到 4 则隐藏牌不可打
    g = fresh(5)
    g.cards["guerrilla"] = True
    g.trap_prep = 3
    g.defense = 4
    g.turn = 40
    check("nunciature blocked by fortify", not g.card_ready("nunciature"))

    # 无运河杠杆无使馆：T73 被堵在总统府被捕
    g = fresh(6)
    g.turn = 73
    check("captured", g.event() == "captured" and not g.alive
          and g.death_cause == "captured")

    # 有运河杠杆牌：T73 谈判守住
    g = fresh(7)
    g.cards["guerrilla"] = True
    g.cards["canal"] = True
    g.turn = 73
    check("canal holds", g.event() == "canal_holds" and g.alive)

    # 大选被宣布无效：民心/金钱见底才爆发骚乱
    g = fresh(8)
    g.turn = 50
    g.people, g.money = 15, 3
    check("unrest when broke", g.event() == "unrest" and not g.alive)
    g = fresh(9)
    g.turn = 50
    g.people, g.money = 40, 30
    check("election survivable", g.event() == "election_annulled" and g.alive)

    # 绝境求生：救金钱崩盘，T76 禁用
    g = fresh(10)
    g.money = -3
    g.check_fail()
    check("rescue saves money", g.alive and g.rescue_used and g.money == 0)
    g = fresh(11)
    g.turn = sim.NUM_TURNS
    g.money = -3
    g.check_fail()
    check("rescue banned T76", not g.alive and g.death_cause == "bankrupt")

    # 非法行动报错
    g = fresh(12)
    try:
        g.play_turn({"internal": "drill", "military": "drill",
                     "diplo": "contact_latin"})
        check("illegal action raises", False)
    except ValueError:
        check("illegal action raises", True)

    # 尾声：军事定规模，外交定保住；古巴公开接纳是加分
    g = fresh(13)
    g.army, g.diplo, g.people = 95, 50, 60
    check("epilogue best + Cuba", g.epilogue("escape")
          == ("整支队伍逃往古巴，卡斯特罗公开接纳", 20))
    g.army, g.diplo = 95, 10
    check("epilogue lost ground", g.epilogue("escape") == ("到手又丢了", 0))
    g.army, g.diplo = 20, 60
    check("epilogue empty", g.epilogue("escape") == ("空手而归", 0))
    check("epilogue consolidate", g.epilogue("consolidate") == ("全身而退", 0))

    # 评级线 311/256（最优 366 的 85%/70%），短板只降一档
    check("grade hi", sim.grade(311, 50, 50, 90, 44) == "根基已固")
    check("grade mid", sim.grade(256, 50, 50, 90, 3) == "根基不稳")
    check("grade mid clean", sim.grade(256, 40, 50, 80, 23) == "勉强稳住")
    check("grade low", sim.grade(255, 40, 50, 80, 22) == "根基不稳")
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
