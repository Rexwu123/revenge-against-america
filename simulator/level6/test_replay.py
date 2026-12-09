#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第 6 关菲律宾回归测试：python3 test_replay.py"""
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
    check("T1 date", sim.turn_date(1) == date(1899, 2, 14))
    t124 = sim.turn_date(124)
    check("T124 contains war end", t124 <= date(1902, 7, 4) < t124 + timedelta(days=10))
    check("Malolos in T5", sim.turn_date(5) <= date(1899, 3, 31)
          < sim.turn_date(5) + timedelta(days=10))
    check("Tirad Pass in T30", sim.turn_date(30) <= date(1899, 12, 2)
          < sim.turn_date(30) + timedelta(days=10))
    check("Capture in T77", sim.turn_date(77) <= date(1901, 3, 23)
          < sim.turn_date(77) + timedelta(days=10))
    check("Balangiga in T96", sim.turn_date(96) <= date(1901, 9, 28)
          < sim.turn_date(96) + timedelta(days=10))

    # 开局数值（任务书给定）
    g = fresh()
    check("initial", (g.money, g.people, g.army, g.diplo) == (35, 70, 35, 25))

    # 牌链：动员吕宋+米沙鄢、联络地方部队两次、T3 拒绝和约后围攻牌可打
    g = fresh(1)
    g.play_turn({"internal": "mobilize_luzon", "military": "drill",
                 "diplo": "local_forces"})
    g.play_turn({"internal": "mobilize_visayas", "military": "drill",
                 "diplo": "local_forces"})
    g.play_turn({"internal": "tax", "military": "drill", "diplo": "church"},
                choice_refuse=True)
    check("refused peace", g.refused_peace)
    check("siege ready T4", g.card_ready("siege"))
    check("play siege", g.play_card("siege"))
    g.money = max(g.money, 25)
    g.people = max(g.people, 55)
    check("guerrilla ready", g.card_ready("guerrilla"))
    army_before, money_before = g.army, g.money
    check("play guerrilla", g.play_card("guerrilla"))
    check("guerrilla fx", g.army == min(100, army_before + 15)
          and g.money == money_before - 15)

    # 接受和约即输
    g = fresh(2)
    g.turn = 3
    g.event(choice_refuse=False)
    check("surrendered loses", not g.alive and g.death_cause == "surrendered")

    # 小科技分支：毛瑟 -> 火炮 -> 通讯，每级有效军事 +2，满级封顶
    g = fresh(3)
    for _ in range(3):
        g.play_turn({"internal": "tax", "military": "upgrade",
                     "diplo": "recognition"})
    check("tech max", g.tech == 3)
    check("tech bonus", g.effective_army() == g.army + 6)
    g.play_turn({"internal": "tax", "military": "upgrade",
                 "diplo": "recognition"})
    check("tech capped", g.tech == 3)

    # 隐藏牌：游击战 + 关口布防>=3 + 正面防线<=3，T30 陷阱触发
    g = fresh(4)
    g.cards["guerrilla"] = True
    g.pass_prep = 3
    g.front = 3
    g.turn = 30
    check("tirad ready", g.card_ready("tirad"))
    check("play tirad", g.play_card("tirad"))
    check("tirad trap holds", g.event() == "tirad_trap" and g.alive)

    # 死守正面防线（防线 4）则隐藏牌不可打
    g = fresh(5)
    g.cards["guerrilla"] = True
    g.pass_prep = 3
    g.front = 4
    g.turn = 20
    check("tirad blocked by fortress", not g.card_ready("tirad"))

    # T77 被俘关口：军事不足被俘，足够则逃脱
    g = fresh(6)
    g.turn = 77
    g.army = 20
    check("captured", g.event() == "captured" and not g.alive)
    g = fresh(7)
    g.turn = 77
    g.army = 50
    check("capture evaded", g.event() == "capture_evaded" and g.alive)

    # 绝境求生：救金钱崩盘，T124 禁用
    g = fresh(8)
    g.money = -3
    g.check_fail()
    check("rescue saves money", g.alive and g.rescue_used and g.money == 0)
    g = fresh(9)
    g.turn = sim.NUM_TURNS
    g.money = -3
    g.check_fail()
    check("rescue banned T124", not g.alive and g.death_cause == "bankrupt")

    # 非法行动报错
    g = fresh(10)
    try:
        g.play_turn({"internal": "drill", "military": "drill",
                     "diplo": "recognition"})
        check("illegal action raises", False)
    except ValueError:
        check("illegal action raises", True)

    # 尾声：军事定规模，外交定保住
    g = fresh(11)
    g.army, g.diplo = 80, 30
    check("epilogue best", g.epilogue("ambush") == ("大仇得报", 15))
    g.army, g.diplo = 80, 10
    check("epilogue lost loot", g.epilogue("ambush") == ("到手又丢了", 0))
    g.army, g.diplo = 20, 60
    check("epilogue empty", g.epilogue("ambush") == ("空手而归", 0))
    check("epilogue consolidate", g.epilogue("consolidate") == ("全身而退", 0))

    # 评级线 337/277（束最优 397 的 ⌊85%⌋/⌊70%⌋，补丁 1），短板只降一档
    check("grade hi", sim.grade(337, 60, 70, 90, 47) == "根基已固")
    check("grade mid", sim.grade(277, 50, 60, 80, 30) == "勉强稳住")
    check("grade low", sim.grade(276, 50, 60, 80, 29) == "根基不稳")
    check("grade shortboard", sim.grade(350, 0, 80, 100, 100) == "勉强稳住")

    # ---- 行动随回合变化（复制第 1 关 v2.8）test_v25_turn_varying_actions
    # 新增行动解锁：窗口外不生效 / 边界回合 / 窗口内生效
    check("smuggling locked T56", not sim.action_unlocked("smuggling", 56))
    check("smuggling unlock boundary T57", sim.action_unlocked("smuggling", 57))
    check("smuggling unlocked T124", sim.action_unlocked("smuggling", 124))
    check("exile locked T104", not sim.action_unlocked("exile_support", 104))
    check("exile unlock boundary T105", sim.action_unlocked("exile_support", 105))
    check("exile unlocked T124", sim.action_unlocked("exile_support", 124))
    # 上锁窗口：窗口外 / 边界 / 窗口内
    check("trade open T84", sim.action_unlocked("trade", 84))
    check("trade lock boundary T85", not sim.action_unlocked("trade", 85))
    check("trade locked T88", not sim.action_unlocked("trade", 88))
    check("trade reopen boundary T89", sim.action_unlocked("trade", 89))
    # 效果变化：窗口外原值 / 边界 / 窗口内差额（只改一个数字）
    check("raid fx before window", sim.effective_fx("raid_supply", 76) == [3, -1, 2, -2])
    check("raid fx boundary T77", sim.effective_fx("raid_supply", 77) == [2, -1, 2, -2])
    check("raid fx after window", sim.effective_fx("raid_supply", 105) == [3, -1, 2, -2])
    check("tax fx before window", sim.effective_fx("tax", 104) == [7, -2, 0, 0])
    check("tax fx boundary T105", sim.effective_fx("tax", 105) == [6, -2, 0, 0])
    check("tax fx T124", sim.effective_fx("tax", 124) == [6, -2, 0, 0])
    check("relief fx before window", sim.effective_fx("relief", 115) == [-6, 7, 0, 0])
    check("relief fx boundary T116", sim.effective_fx("relief", 116) == [-7, 7, 0, 0])
    check("relief fx T124", sim.effective_fx("relief", 124) == [-7, 7, 0, 0])
    # 改名：窗口外原名 / 窗口内新名（数值同步变化）
    check("raid name before", sim.action_display_name("raid_supply", 76) == "袭扰美军补给线")
    check("raid name in window", sim.action_display_name("raid_supply", 77) == "袭扰美军护航队")
    check("raid name after", sim.action_display_name("raid_supply", 105) == "袭扰美军补给线")
    check("tax name in window", sim.action_display_name("tax", 105) == "最后摊派")
    check("tax name before", sim.action_display_name("tax", 104) == "征收战争税")
    check("relief name in window", sim.action_display_name("relief", 116) == "赈济清剿难民")
    # 第 1 章冻结：T1-29 无解锁/上锁/效果/改名变化
    frozen = all(
        sim.action_unlocked(a["id"], t) == (a["id"] not in sim.ACTION_UNLOCK_TURN)
        and sim.effective_fx(a["id"], t) == list(a["fx"])
        and sim.action_display_name(a["id"], t) == a["name"]
        for t in (1, 15, 29) for cat in sim.ACTIONS.values() for a in cat)
    check("chapter1 frozen", frozen)
    # 卡牌前置行动永不上锁
    check("card prereq never locked", all(
        sim.action_unlocked(aid, t)
        for aid in ("mobilize_luzon", "mobilize_visayas",
                    "local_forces", "pass_prep")
        for t in range(1, 125)))
    # 每列每回合至少 3 个可选行动
    check("each column >=3 options", all(
        sum(1 for a in acts if sim.action_unlocked(a["id"], t)) >= 3
        for t in range(1, 125) for acts in sim.ACTIONS.values()))
    # 新增行动严格弱于现有行动
    check("smuggling weaker than trade", all(
        x <= y for x, y in zip(sim.effective_fx("smuggling", 57),
                               sim.effective_fx("trade", 57))))
    check("exile weaker than intel", all(
        x <= y for x, y in zip(sim.effective_fx("exile_support", 105),
                               sim.effective_fx("intel", 105))))
    # 上锁行动不能选
    g = fresh(21); g.turn = 85
    try:
        g.play_turn({"internal": "trade", "military": "drill",
                     "diplo": "recognition"})
        check("locked action raises", False)
    except ValueError:
        check("locked action raises", True)
    # 分章
    check("chapter names", sim.chapter_of(1).startswith("正规战")
          and sim.chapter_of(30).startswith("游击战")
          and sim.chapter_of(57).startswith("塔夫脱")
          and sim.chapter_of(77).startswith("被俘")
          and sim.chapter_of(105).startswith("最后清剿"))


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
