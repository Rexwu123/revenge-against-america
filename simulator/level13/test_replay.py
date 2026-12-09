#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第 13 关阿富汗回归测试：python3 test_replay.py"""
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
    check("T1 date", sim.turn_date(1) == date(2000, 1, 1))
    check("sanctions in T36", sim.turn_date(36) <= date(2000, 12, 19)
          < sim.turn_date(36) + timedelta(days=10))
    check("bamiyan in T43", sim.turn_date(43) <= date(2001, 3, 1)
          < sim.turn_date(43) + timedelta(days=10))
    check("nine-eleven in T62", sim.turn_date(62) <= date(2001, 9, 11)
          < sim.turn_date(62) + timedelta(days=10))
    check("ultimatum in T63", sim.turn_date(63) <= date(2001, 9, 20)
          < sim.turn_date(63) + timedelta(days=10))
    check("invasion in T65", sim.turn_date(65) <= date(2001, 10, 7)
          < sim.turn_date(65) + timedelta(days=10))
    check("kabul in T69", sim.turn_date(69) <= date(2001, 11, 13)
          < sim.turn_date(69) + timedelta(days=10))
    check("tora bora in T71", sim.turn_date(71) <= date(2001, 12, 6)
          < sim.turn_date(71) + timedelta(days=10))
    check("interim in T73", sim.turn_date(73) <= date(2001, 12, 22)
          < sim.turn_date(73) + timedelta(days=10))
    check("anaconda in T80", sim.turn_date(80) <= date(2002, 3, 2)
          < sim.turn_date(80) + timedelta(days=10))
    check("loya jirga in T90", sim.turn_date(90) <= date(2002, 6, 11)
          < sim.turn_date(90) + timedelta(days=10))
    check("T109 date", sim.turn_date(109) == date(2002, 12, 16))

    # 开局数值（任务书给定）
    g = fresh()
    check("initial", (g.money, g.people, g.army, g.diplo) == (25, 45, 40, 15))
    check("defense start", g.defense == 1)

    # 牌链：动员 2 次 + T63 拒绝最后通牒后退入山区牌可打
    g = fresh(1)
    g.play_turn({"internal": "mobilize", "military": "drill",
                 "diplo": "contact_tribes"})
    g.play_turn({"internal": "mobilize", "military": "drill",
                 "diplo": "contact_tribes"})
    check("mobilize count", g.mobilize_count == 2)
    g.turn = 63
    check("at T63", g.turn == 63)
    g.event(choice_refuse=True)
    check("refused offer", g.refused_offer)
    g.people = max(g.people, 55)
    check("retreat ready T63", g.card_ready("retreat"))
    army_before, money_before = g.army, g.money
    people_before = g.people
    check("play retreat", g.play_card("retreat"))
    check("retreat fx", g.army == min(100, army_before + 20)
          and g.money == money_before - 8
          and g.people == min(100, people_before + 15))
    g.contacts = 2
    g.money = max(g.money, 45)
    g.people = max(g.people, 55)
    check("tribal ready", g.card_ready("tribal"))
    army_before, money_before = g.army, g.money
    check("play tribal", g.play_card("tribal"))
    check("tribal fx", g.army == min(100, army_before + 20)
          and g.money == money_before - 12 and g.diplo >= 15)

    # 接受最后通牒即输
    g = fresh(2)
    g.turn = 63
    g.event(choice_refuse=False)
    check("accept offer loses", not g.alive and g.death_cause == "surrendered")

    # 没拿退入山区牌：T65 入侵即输
    g = fresh(3)
    g.turn = 65
    g.event()
    check("no retreat -> invaded", not g.alive
          and g.death_cause == "invaded")

    # 隐藏牌：部落联盟 + 山地伏击>=3 + 防线<=3，T71 托拉博拉守住
    g = fresh(4)
    g.cards["retreat"] = True
    g.cards["tribal"] = True
    g.trap_prep = 3
    g.defense = 3
    g.army = 50
    g.turn = 71
    check("tora bora ready", g.card_ready("tora_bora"))
    check("play tora bora", g.play_card("tora_bora"))
    check("tora bora safe holds", g.event() == "tora_bora_safe" and g.alive)

    # 防线堆到 4 则隐藏牌不可打
    g = fresh(5)
    g.cards["retreat"] = True
    g.cards["tribal"] = True
    g.trap_prep = 3
    g.defense = 4
    g.turn = 40
    check("tora bora blocked by fortify", not g.card_ready("tora_bora"))

    # 隐藏牌也要求已有部落联盟：只有退入山区不够
    g = fresh(6)
    g.cards["retreat"] = True
    g.trap_prep = 3
    g.defense = 3
    g.turn = 40
    check("tora bora needs tribal", not g.card_ready("tora_bora"))

    # 无部落联盟无陷阱：T71 被堵在山外被捕
    g = fresh(7)
    g.turn = 71
    check("captured", g.event() == "captured" and not g.alive
          and g.death_cause == "captured")

    # 有部落联盟牌：T71 部落顶住
    g = fresh(8)
    g.cards["retreat"] = True
    g.cards["tribal"] = True
    g.turn = 71
    check("tribal holds", g.event() == "tribal_holds" and g.alive)

    # 支尔格大会：民心/金钱见底才爆发骚乱
    g = fresh(9)
    g.turn = 90
    g.people, g.money = 15, 3
    check("unrest when broke", g.event() == "unrest" and not g.alive)
    g = fresh(10)
    g.turn = 90
    g.people, g.money = 40, 30
    check("loya jirga survivable", g.event() == "loya_jirga" and g.alive)

    # 绝境求生：救金钱崩盘，T109 禁用
    g = fresh(11)
    g.money = -3
    g.check_fail()
    check("rescue saves money", g.alive and g.rescue_used and g.money == 0)
    g = fresh(12)
    g.turn = sim.NUM_TURNS
    g.money = -3
    g.check_fail()
    check("rescue banned T109", not g.alive and g.death_cause == "bankrupt")

    # 非法行动报错
    g = fresh(13)
    try:
        g.play_turn({"internal": "drill", "military": "drill",
                     "diplo": "contact_tribes"})
        check("illegal action raises", False)
    except ValueError:
        check("illegal action raises", True)

    # 尾声：军事定规模，外交定保住（阈值 30/15，按幸存者分布校准）；
    # 部落公开庇护是加分
    g = fresh(14)
    g.army, g.diplo, g.people = 95, 50, 60
    check("epilogue best + tribal shelter",
          g.epilogue("ambush") == ("俘获整支巡逻队，部落公开庇护", 20))
    g.army, g.diplo = 95, 10
    check("epilogue lost ground", g.epilogue("ambush") == ("到手又丢了", 0))
    g.army, g.diplo = 95, 20
    check("epilogue one step down",
          g.epilogue("ambush") == ("俘获大部巡逻队", 10))
    g.army, g.diplo = 20, 60
    check("epilogue empty", g.epilogue("ambush") == ("空手而归", 0))
    check("epilogue consolidate", g.epilogue("consolidate") == ("全身而退", 0))

    # 评级线 287/237（最优 338 的 85%/70%），短板只降一档
    check("grade hi", sim.grade(287, 50, 50, 90, 44) == "根基已固")
    check("grade mid", sim.grade(237, 50, 50, 90, 3) == "根基不稳")
    check("grade mid clean", sim.grade(237, 40, 50, 80, 23) == "勉强稳住")
    check("grade low", sim.grade(236, 40, 50, 80, 22) == "根基不稳")
    check("grade shortboard", sim.grade(320, 0, 70, 100, 90) == "勉强稳住")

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
