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

    # 评级线 338/278（束搜索最优 398 的 85%/70%，补丁 1 定），短板只降一档
    check("grade hi", sim.grade(338, 50, 50, 90, 44) == "根基已固")
    check("grade hi boundary", sim.grade(337, 50, 50, 90, 44) == "勉强稳住")
    check("grade mid", sim.grade(278, 50, 50, 90, 3) == "根基不稳")
    check("grade mid clean", sim.grade(278, 40, 50, 80, 23) == "勉强稳住")
    check("grade low", sim.grade(277, 40, 50, 80, 22) == "根基不稳")
    check("grade shortboard", sim.grade(350, 0, 70, 100, 90) == "勉强稳住")

    # ---- 行动随回合变化（复制第 1 关 v2.8 结构）----
    st = {"money": 50, "people": 60, "army": 30, "diplo": 30, "defense": 2}
    # 新增行动 1：街区民兵夜训（军事，T31–57，军事 <70）
    check("night_drill in T31", sim.action_unlocked("night_drill", 31, st))
    check("night_drill in T57", sim.action_unlocked("night_drill", 57, st))
    check("night_drill out T30", not sim.action_unlocked("night_drill", 30, st))
    check("night_drill out T58", not sim.action_unlocked("night_drill", 58, st))
    st_hi = dict(st, army=80)
    check("night_drill locked army>=70",
          not sim.action_unlocked("night_drill", 40, st_hi))
    check("night_drill strictly weaker than arm_civilians",
          sim.effective_fx("night_drill", 40) == (-4, 1, 2, 0)
          and sim.effective_fx("arm_civilians", 40) == (-4, 1, 3, 0))
    # 新增行动 2：向大选观察员申诉（外交，T85–101，外交 <90）
    check("observers in T85", sim.action_unlocked("observers", 85, st))
    check("observers in T101", sim.action_unlocked("observers", 101, st))
    check("observers out T84", not sim.action_unlocked("observers", 84, st))
    st_hi_d = dict(st, diplo=95)
    check("observers locked diplo>=90",
          not sim.action_unlocked("observers", 90, st_hi_d))
    check("observers strictly weaker than europe",
          sim.effective_fx("observers", 90) == (-2, 2, 0, 1)
          and sim.effective_fx("europe", 90) == (-2, 3, 0, 2))
    # 上锁窗口：操练宪政军 T71–75 上锁（停火协议），5 回合
    check("drill locked T71", not sim.action_unlocked("drill", 71, st))
    check("drill locked T75", not sim.action_unlocked("drill", 75, st))
    check("drill free T70", sim.action_unlocked("drill", 70, st))
    check("drill free T76", sim.action_unlocked("drill", 76, st))
    g = fresh(20)
    g.turn = 73
    try:
        g.play_turn({"internal": "tax", "military": "drill",
                     "diplo": "europe"})
        check("locked drill raises", False)
    except ValueError:
        check("locked drill raises", True)
    g = fresh(21)
    g.turn = 20
    try:
        g.play_turn({"internal": "tax", "military": "night_drill",
                     "diplo": "europe"})
        check("night_drill out of window raises", False)
    except ValueError:
        check("night_drill out of window raises", True)
    # 每列每回合至少留 3 个可选行动（上锁不锁掉整列）
    ok_cols = True
    for t in range(1, 102):
        for cat, ids in sim.available_actions(t, st).items():
            if len(ids) < 3:
                ok_cols = False
    check(">=3 available per column every turn", ok_cols)
    ok_cols_hi = True
    for t in range(1, 102):
        for cat, ids in sim.available_actions(
                t, {"money": 50, "people": 60, "army": 99, "diplo": 99,
                    "defense": 2}).items():
            if len(ids) < 3:
                ok_cols_hi = False
    check(">=3 available per column (army/diplo 99)", ok_cols_hi)
    # 牌前置行动永不上锁（T58–T71 之间也不锁）
    ok_cards = True
    for t in range(1, 102):
        for aid in ("mobilize", "contact_latin", "ambush"):
            if not sim.action_unlocked(aid, t, st):
                ok_cards = False
    check("card-prereq actions never locked", ok_cards)
    # 效果变化 1：向平民发枪 T58–70 军事 +3→+2（只改一个数字）
    check("arm_civilians fx T58", sim.effective_fx("arm_civilians", 58) == (-4, 1, 2, 0))
    check("arm_civilians fx T70", sim.effective_fx("arm_civilians", 70) == (-4, 1, 2, 0))
    check("arm_civilians fx T57", sim.effective_fx("arm_civilians", 57) == (-4, 1, 3, 0))
    check("arm_civilians fx T71", sim.effective_fx("arm_civilians", 71) == (-4, 1, 3, 0))
    # 效果变化 2：巡逻与侦察 T71–84 军事 +3→+2
    check("patrol fx T71", sim.effective_fx("patrol", 71) == (-3, 2, 2, 0))
    check("patrol fx T84", sim.effective_fx("patrol", 84) == (-3, 2, 2, 0))
    check("patrol fx T70", sim.effective_fx("patrol", 70) == (-3, 2, 3, 0))
    check("patrol fx T85", sim.effective_fx("patrol", 85) == (-3, 2, 3, 0))
    # 效果变化 3：赈济贫民 T85–101 民心 +7→+6
    check("relief fx T85", sim.effective_fx("relief", 85) == (-6, 6, 0, 0))
    check("relief fx T101", sim.effective_fx("relief", 101) == (-6, 6, 0, 0))
    check("relief fx T84", sim.effective_fx("relief", 84) == (-6, 7, 0, 0))
    # 改名：名改了数值一定也变了，窗口外恢复原名
    check("rename arm_civilians T58",
          sim.action_display_name("arm_civilians", 58) == "登陆后的街头发枪")
    check("rename arm_civilians T57",
          sim.action_display_name("arm_civilians", 57) == "向平民发枪")
    check("rename patrol T71",
          sim.action_display_name("patrol", 71) == "停火巡逻")
    check("rename patrol T85",
          sim.action_display_name("patrol", 85) == "巡逻与侦察")
    check("rename relief T85",
          sim.action_display_name("relief", 85) == "反攻下的赈济")
    check("rename relief T84",
          sim.action_display_name("relief", 84) == "赈济贫民与分发粮食")
    # 第 1 章冻结：T1–14 没有任何回合变化生效
    frozen = True
    for t in range(1, 15):
        for aid in sim.ACTION_BY_ID:
            if sim.effective_fx(aid, t) != sim.ACTION_BY_ID[aid]["fx"]:
                frozen = False
            if sim.action_display_name(aid, t) != sim.ACTION_BY_ID[aid]["name"]:
                frozen = False
            if aid in ("drill", "mobilize", "contact_latin", "ambush") \
                    and not sim.action_unlocked(aid, t, st):
                frozen = False
        if sim.action_unlocked("night_drill", t, st) \
                or sim.action_unlocked("observers", t, st):
            frozen = False
    check("chapter 1 frozen T1-14", frozen)
    # 窗口内实战：T73 军事行动不能选操练，但能选巡逻（停火巡逻，军事 +2）
    g = fresh(22)
    g.turn = 73
    g.money, g.people, g.army, g.diplo = 60, 60, 40, 40
    army_before = g.army
    g.play_turn({"internal": "tax", "military": "patrol",
                 "diplo": "europe"})
    check("patrol T73 in game",
          g.alive and g.action_counts["patrol"] == 1)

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
