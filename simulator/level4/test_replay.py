#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第 4 关阿尔及利亚回归测试：python3 test_replay.py"""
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
    check("T1 date", sim.turn_date(1) == date(1815, 4, 7))
    t63 = sim.turn_date(63)
    check("T63 contains treaty", t63 <= date(1816, 12, 23) < t63 + timedelta(days=10))
    check("Gata in T8", sim.turn_date(8) <= date(1815, 6, 17)
          < sim.turn_date(8) + timedelta(days=10))
    check("Bombardment in T51", sim.turn_date(51) <= date(1816, 8, 27)
          < sim.turn_date(51) + timedelta(days=10))

    # 开局数值（任务书给定）
    g = fresh()
    check("initial", (g.money, g.people, g.army, g.diplo) == (55, 50, 45, 20))
    check("fort start", g.fort == 2)

    # 牌链：留港 + 修炮台 + T7 拒绝最后通牒后旗舰牌可打
    g = fresh(1)
    g.play_turn({"internal": "tax", "military": "keep_flagship",
                 "diplo": "contact"})
    g.play_turn({"internal": "tax", "military": "repair_fort",
                 "diplo": "contact"})
    for _ in range(4):
        g.play_turn({"internal": "tax", "military": "drill",
                     "diplo": "europe"})
    # 到 T7：拒绝最后通牒
    check("at T7", g.turn == 7)
    g.play_turn({"internal": "tax", "military": "drill", "diplo": "europe"},
                choice_refuse=True)
    check("refused ultimatum", g.refused_ultimatum)
    check("flagship ready T8", g.card_ready("flagship"))
    check("play flagship", g.play_card("flagship"))
    check("flagship pauses US", g.us_pause == 2)
    g.money = max(g.money, 35)
    g.people = max(g.people, 55)
    check("alliance ready", g.card_ready("alliance"))
    army_before, money_before = g.army, g.money
    check("play alliance", g.play_card("alliance"))
    check("alliance fx", g.army == min(100, army_before + 25)
          and g.money == money_before - 15)

    # 接受最后通牒即输
    g = fresh(2)
    g.turn = 7
    g.event(choice_refuse=False)
    check("accept ultimatum loses", not g.alive and g.death_cause == "forced_treaty")

    # 没拿旗舰牌：T10 被迫签约即输
    g = fresh(3)
    g.turn = 10
    g.event()
    check("no flagship -> forced treaty", not g.alive and g.death_cause == "forced_treaty")

    # 隐藏牌：旗舰牌 + 藏船>=3 + 炮台<=3，T51 空港发动
    g = fresh(4)
    g.cards["flagship"] = True
    g.hide_prep = 3
    g.fort = 3
    g.turn = 51
    check("hide_port ready", g.card_ready("hide_port"))
    check("play hide_port", g.play_card("hide_port"))
    check("empty port holds", g.event() == "empty_port" and g.alive)

    # 炮台堆到 4 则隐藏牌不可打
    g = fresh(5)
    g.cards["flagship"] = True
    g.hide_prep = 3
    g.fort = 4
    g.turn = 40
    check("hide blocked by fortress", not g.card_ready("hide_port"))

    # 无联盟无藏船：T51 炮轰直接输
    g = fresh(6)
    g.turn = 51
    check("bombarded", g.event() == "bombarded" and not g.alive
          and g.death_cause == "bombarded")

    # 有联盟牌：T51 威慑守住
    g = fresh(7)
    g.cards["flagship"] = True
    g.cards["alliance"] = True
    g.turn = 51
    check("alliance deters", g.event() == "alliance_deters" and g.alive)

    # 禁卫军骚动：民心/金钱见底且没安抚过才被废黜
    g = fresh(8)
    g.turn = 21
    g.people, g.money = 20, 3
    check("deposed when broke", g.event() == "deposed" and not g.alive)
    g = fresh(9)
    g.turn = 21
    g.people, g.money = 40, 30
    check("unrest survivable", g.event() == "janissary_unrest" and g.alive)

    # 绝境求生：救金钱崩盘，T63 禁用
    g = fresh(10)
    g.money = -3
    g.check_fail()
    check("rescue saves money", g.alive and g.rescue_used and g.money == 0)
    g = fresh(11)
    g.turn = sim.NUM_TURNS
    g.money = -3
    g.check_fail()
    check("rescue banned T63", not g.alive and g.death_cause == "bankrupt")

    # 非法行动报错
    g = fresh(12)
    try:
        g.play_turn({"internal": "drill", "military": "drill", "diplo": "contact"})
        check("illegal action raises", False)
    except ValueError:
        check("illegal action raises", True)

    # 尾声：军事定规模，外交定保住
    g = fresh(13)
    g.army, g.diplo = 85, 35
    check("epilogue best", g.epilogue("capture") == ("俘获整支船队", 15))
    g.army, g.diplo = 85, 10
    check("epilogue lost loot", g.epilogue("capture") == ("到手又丢了", 0))
    g.army, g.diplo = 20, 60
    check("epilogue empty", g.epilogue("capture") == ("空手而归", 0))
    check("epilogue consolidate", g.epilogue("consolidate") == ("全身而退", 0))

    # 评级线 311/256（零模式束最优 366 的 85%/70% 下取整），短板只降一档
    check("grade hi", sim.grade(311, 80, 70, 90, 71) == "根基已固")
    check("grade hi shortboard", sim.grade(311, 100, 15, 100, 96) == "勉强稳住")
    check("grade hi minus 1", sim.grade(310, 80, 70, 90, 70) == "勉强稳住")
    check("grade steady", sim.grade(256, 60, 60, 70, 66) == "勉强稳住")
    check("grade steady shortboard", sim.grade(256, 60, 10, 100, 86) == "根基不稳")
    check("grade steady minus 1", sim.grade(255, 60, 60, 70, 65) == "根基不稳")
    check("grade low", sim.grade(230, 40, 50, 80, 60) == "根基不稳")

    # 回合变化 v2.10：锁定窗口 / 新行动 / 削弱 / 改名
    check("patrol locked T49-51",
          not sim.action_unlocked("patrol", 49)
          and not sim.action_unlocked("patrol", 51)
          and sim.action_unlocked("patrol", 48)
          and sim.action_unlocked("patrol", 52))
    check("coast_guard only T49-51",
          sim.action_unlocked("coast_guard", 49)
          and sim.action_unlocked("coast_guard", 51)
          and not sim.action_unlocked("coast_guard", 48)
          and not sim.action_unlocked("coast_guard", 52))
    check("drill weak T51-63",
          sim.effective_fx("drill", 55)[2] == 3
          and sim.effective_fx("drill", 40)[2] == 4)
    check("ottoman weak T32-50",
          sim.effective_fx("ottoman", 40)[2] == 1
          and sim.effective_fx("ottoman", 20)[2] == 2)
    check("privateer_tax flagship half",
          sim.effective_fx("privateer_tax", 10, True)[0] == 3
          and sim.effective_fx("privateer_tax", 10, False)[0] == 6)
    check("rename drill", sim.action_display_name("drill", 55) == "炮火后的操练"
          and sim.action_display_name("drill", 40) == "操练禁卫军与炮手")
    check("rename ottoman",
          sim.action_display_name("ottoman", 40) == "迟来的宗主援军"
          and sim.action_display_name("ottoman", 20) == "向奥斯曼宗主求援")
    # 锁定的行动打不出去；新行动在窗口内能打
    g = fresh(20)
    g.turn = 50
    try:
        g.play_turn({"internal": "tax", "military": "patrol", "diplo": "contact"})
        check("locked patrol raises", False)
    except ValueError:
        check("locked patrol raises", True)
    g = fresh(21)
    g.turn = 50
    g.play_turn({"internal": "tax", "military": "coast_guard", "diplo": "contact"})
    check("coast_guard playable T50",
          g.alive and g.turn == 51 and g.action_counts["coast_guard"] == 1)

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
