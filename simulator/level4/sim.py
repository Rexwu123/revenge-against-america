#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
《向美国复仇》第 4 关：阿尔及利亚 1815-1816（正常难度）平衡模拟器。

规则口径与网页原型 prototype/level4-algeria/index.html 保持一致（同一套行动表、
事件表、三张牌、绝境求生、尾声）。改数值时两边一起改，并重跑 run_all。

- T1 = 1815-04-07（奥马尔·阿迦靠政变继位迪伊），10 天/回合，共 63 回合，
  T63 含 1816-12-23 第二份条约。
- 开局：金钱 55 / 民心 50 / 军事 45 / 外交 20，港口炮台 2/5。
- 每回合内政 + 军事 + 外交各选 1 个行动；卡牌不占行动点。
- 赢：活到 T63 条约，阿尔及尔没被炮轰、迪伊还在位、纳贡制没被废、迪凯特的
  条约没被迫签下来。
- 输：金钱 <0、民心 <=0、军事 <0、外交 <0、T7 接受迪凯特最后通牒、
  T10 旗舰丢了被迫签约、T51 英荷舰队炮轰阿尔及尔、禁卫军废黜/杀死迪伊、
  战役事件中军事过低导致防线崩溃。
- 绝境求生：一局一次，T63 禁用，只救金钱/民心崩盘（同前几关口径）。
- 尾声 T64-T67「俘获美国商船」：一次决断，军事定俘获规模，
  外交定能不能保住成果，尾声分不计入主线评级。
- 评级线按系列方法：低噪声近最优最高合计的 85%/70%（见 balance-report）。

用法：
    python3 sim.py --strategy balanced --games 3000 --seed 0
    python3 sim.py --all --games 3000 --seed 0 --json run_all_3k.json
"""
import argparse
import json
import random
import statistics
from collections import Counter
from datetime import date, timedelta

NUM_TURNS = 63
START_DATE = date(1815, 4, 7)
INITIAL = {"money": 55, "people": 50, "army": 45, "diplo": 20}
FORT_START = 2
FORT_MAX = 5

# ---------------------------------------------------------------- 行动表
# fx 顺序：money, people, army, diplo
ACTIONS = {
    "internal": [
        {"id": "tax",            "name": "征收贡金与商税",     "fx": (7, -2, 0, 0)},
        {"id": "relief",         "name": "赈济贫民与修缮水井", "fx": (-6, 7, 0, 0)},
        {"id": "appease",        "name": "安抚禁卫军发饷",     "fx": (-5, 3, 1, 0)},
        {"id": "privateer_tax",  "name": "整顿私掠税入",       "fx": (6, 0, 0, -1)},
        {"id": "grain",          "name": "囤积粮食与火药",     "fx": (-4, 2, 1, 0)},
    ],
    "military": [
        {"id": "drill",          "name": "操练禁卫军与炮手",   "fx": (-3, 0, 4, 0)},
        {"id": "repair_fort",    "name": "修缮港口炮台",       "fx": (-5, 1, 2, 0)},
        {"id": "keep_flagship",  "name": "马舒达号留港待命",   "fx": (-2, 0, 1, 0)},
        {"id": "patrol",         "name": "地中海护航巡逻",     "fx": (-3, 2, 3, 0)},
        {"id": "coast_guard",    "name": "近岸警戒",           "fx": (-3, 2, 2, 0)},
        {"id": "hide_ships",     "name": "藏船布日与奥兰",     "fx": (-3, 0, 1, 0)},
    ],
    "diplo": [
        {"id": "contact",       "name": "联络突尼斯与的黎波里", "fx": (-3, 0, 1, 3)},
        {"id": "ottoman",       "name": "向奥斯曼宗主求援",     "fx": (-4, 0, 2, 2)},
        {"id": "negotiate",     "name": "与美方试探谈判",       "fx": (2, -1, 0, 3)},
        {"id": "europe",        "name": "联络欧洲中立国",       "fx": (-2, 3, 0, 2)},
        {"id": "intel",         "name": "情报网与假情报",       "fx": (-3, 0, 1, 2)},
    ],
}
ACTION_BY_ID = {a["id"]: a for cat in ACTIONS.values() for a in cat}
ACTION_CATEGORY = {a["id"]: cat for cat, acts in ACTIONS.items() for a in acts}

# ------------------------------------------------------------ 回合变化（v2.10，复制第 1 关 v2.8）
# 分章（历史锚点）：Ch1 T1-10 政变与迪凯特来袭（冻结：T7-T10 是旗舰牌
# 前提的三回合窗口 + 转折集群）；Ch2 T11-31 六国开战与禁卫军骚动；
# Ch3 T32-50 欧洲施压与英荷集结；Ch4 T51-63 炮轰与第二份条约。
# 改动预算：新行动 1（近岸警戒，T49-51 军事，全面弱于巡逻：金钱/民心
# 相同、军事 +2 < +3）；锁定窗口 1（巡逻 T49-51，英荷舰队集结并炮轰，
# 护航船队无法出海；巡逻不是任何牌的前提，军事列仍有 5 个可选行动）；
# 效果削弱 2（各改一个数）；改名 2；无衰减规则——炮台衰减会破坏正面
# 防御/隐藏牌互斥（炮台从 4 跌回 3 会重新解锁藏船牌），故不设衰减。
# 削弱全部避开金钱与民心（破产是头号死因，约占合理打法死亡的 60-70%；
# 民心是第二短板）：只削军事/外交。
# 注：谈判削弱（外交 +3 -> +2，T32-50）已砍——分阶段探针显示它单项
#  代价 2.7 个百分点存活（谈判是主力外交行动，19 回合累计丢 10+ 外交），
#  与巡逻锁定叠加会把存活压到 30% 下限之下；外交列的回合变化由奥斯曼
#  削弱承担。
COAST_GUARD_START, COAST_GUARD_END = 49, 51
PATROL_LOCK_START, PATROL_LOCK_END = 49, 51
DRILL_WEAK_START, DRILL_WEAK_END = 51, 63
OTTOMAN_WEAK_START, OTTOMAN_WEAK_END = 32, 50


def action_unlocked(action_id, turn):
    """行动是否在该回合可选（锁定窗口 / 新行动出现窗口）。"""
    if action_id == "patrol":
        return not (PATROL_LOCK_START <= turn <= PATROL_LOCK_END)
    if action_id == "coast_guard":
        return COAST_GUARD_START <= turn <= COAST_GUARD_END
    return True


def action_display_name(action_id, turn):
    """行动在该回合的显示名（随时期改名，数值含义不变）。"""
    if action_id == "drill" and DRILL_WEAK_START <= turn <= DRILL_WEAK_END:
        return "炮火后的操练"
    if action_id == "ottoman" and OTTOMAN_WEAK_START <= turn <= OTTOMAN_WEAK_END:
        return "迟来的宗主援军"
    return ACTION_BY_ID[action_id]["name"]


def effective_fx(action_id, turn, flagship=False):
    """该回合该行动的实际效果（窗口削弱 + 旗舰私掠减半）。
    原内联在 play_turn / choose_actions 里的私掠规则收进此处，
    数值不变：旗舰留港后私掠税入减半（+6 -> +3）。返回 tuple。"""
    fx = list(ACTION_BY_ID[action_id]["fx"])
    if action_id == "drill" and DRILL_WEAK_START <= turn <= DRILL_WEAK_END:
        fx[2] = 3  # 炮轰之后禁卫军士气低落，操练效果打折：军事 +4 -> +3
    elif action_id == "ottoman" and OTTOMAN_WEAK_START <= turn <= OTTOMAN_WEAK_END:
        fx[2] = 1  # 维也纳会议后奥斯曼宗主自顾不暇，援军缩水：军事 +2 -> +1
    if action_id == "privateer_tax" and flagship:
        fx[0] = 3
    return tuple(fx)

# 随机冲击（每回合掷一次）：(概率上限, id, fx)
SHOCKS = [
    (0.15, "storm",        (-5, 0, 0, 0)),
    (0.25, "plague",       (0, -4, -3, 0)),
    (0.32, "prize_ship",   (5, 1, 0, 0)),
    (0.39, "volunteers",   (0, 1, 3, 0)),
    (0.47, "desertion",    (0, -2, -4, 0)),
]

CARD_NAMES = {
    "flagship": "旗舰保卫战（希望牌）",
    "alliance": "巴巴里联盟",
    "hide_port": "空港藏船（隐藏牌）",
}


def turn_date(turn):
    return START_DATE + timedelta(days=(turn - 1) * 10)


def is_summer(turn):
    """夏季（6-8 月）：暑热与疫病，民心更吃紧。"""
    return turn_date(turn).month in (6, 7, 8)


def upkeep(turn):
    """每回合战争消耗：军饷、民心磨损、军队损耗、外交维护。
    正常难度：开局外交只有 20，消耗不比第 5 关低。
    T32 起欧洲列强施压全面加重，T49 起英荷舰队集结阶段全面加重。"""
    if turn >= 49:
        return (-4, -2, -2, -2)
    if turn >= 32:
        return (-4, -1, -2, -2)
    if is_summer(turn):
        return (-3, -2, -2, -1)
    return (-3, -1, -2, -1)


class Game:
    def __init__(self, rng):
        self.rng = rng
        self.turn = 1
        self.money, self.people, self.army, self.diplo = (
            INITIAL["money"], INITIAL["people"], INITIAL["army"], INITIAL["diplo"])
        self.fort = FORT_START
        self.flagship_safe = False
        self.fort_repaired = False
        self.refused_ultimatum = False
        self.flagship_lost = False
        self.contacts = 0
        self.hide_prep = 0
        self.appease_count = 0
        self.us_pause = 0
        self.cards = {"flagship": False, "alliance": False, "hide_port": False}
        self.card_turns = {}
        self.bombarded = False
        self.rescue_used = False
        self.rescue_turn = None
        self.alive = True
        self.death_turn = None
        self.death_cause = None
        self.action_counts = Counter()
        self.log = []

    # ------------------------------------------------------------ 工具
    def apply(self, fx):
        self.money += fx[0]
        self.people += fx[1]
        self.army += fx[2]
        self.diplo += fx[3]

    def clamp(self):
        self.money = min(100, self.money)
        self.people = min(100, self.people)
        self.army = min(100, self.army)
        self.diplo = min(100, self.diplo)

    def total(self):
        return self.money + self.people + self.army + self.diplo

    def state(self):
        return {
            "turn": self.turn, "date": turn_date(self.turn).isoformat(),
            "money": self.money, "people": self.people,
            "army": self.army, "diplo": self.diplo,
            "fort": self.fort,
            "flagship_safe": self.flagship_safe,
            "fort_repaired": self.fort_repaired,
            "refused_ultimatum": self.refused_ultimatum,
            "contacts": self.contacts,
            "hide_prep": self.hide_prep,
            "cards": dict(self.cards),
            "rescue_used": self.rescue_used,
        }

    # ------------------------------------------------------------ 卡牌
    def card_ready(self, card):
        if self.cards[card]:
            return False
        if card == "flagship":
            # 1815 年 6 月 17 日前马舒达号不单独出海（留港）+ 炮台修好
            # + 军事 >=40 + 拒绝迪凯特第一次最后通牒
            return (self.flagship_safe and self.fort_repaired
                    and self.army >= 40 and self.refused_ultimatum)
        if card == "alliance":
            # 已有旗舰保卫战 + 成功联络突尼斯和的黎波里两次
            # + 金钱足够付战利品 + 民心 >=50
            return (self.cards["flagship"] and self.contacts >= 2
                    and self.money >= 30 and self.people >= 50)
        if card == "hide_port":
            # 隐藏牌：已有旗舰保卫战 + 提前藏船到次要港口 >=3 次
            # （该行动无即时回报）+ 故意不把阿尔及尔港守到死（炮台 <=3）
            # + 最晚在 T51 炮轰结算前的行动阶段打出
            return (self.cards["flagship"] and self.hide_prep >= 3
                    and self.fort <= 3 and self.turn <= 51
                    and not self.bombarded)
        return False

    def play_card(self, card):
        if not self.card_ready(card):
            return False
        self.cards[card] = True
        self.card_turns[card] = self.turn
        if card == "flagship":
            # 旗舰活过 1815 年 6 月，迪凯特丢了决定性胜利，美军攻势暂停 2 回合
            self.us_pause = 2
            self.apply((3, 5, 8, 0))
        elif card == "alliance":
            # 三城联合舰队：战利品分出去一大笔，军事 +25
            self.apply((-15, 0, 25, 3))
        elif card == "hide_port":
            # 藏船代价：港口贸易收入掉了，民心掉一截；舰队保存完整
            self.apply((-2, -4, 5, 0))
        self.clamp()
        return True

    # ------------------------------------------------------------ 事件
    def battle(self, name, need_good, need_ok, good_fx, ok_fx, bad_fx,
               floor=None):
        """战役事件：按军事分三档。军事过低时防线崩溃直接输。"""
        if floor is not None and self.army < floor:
            self.bombarded = True
            self.die("overrun")
            return "overrun"
        if self.army >= need_good:
            self.apply(good_fx)
            return "good"
        if self.army >= need_ok:
            # 旗舰保卫战在时，美军攻势受挫，苦战损失减轻
            fx = list(ok_fx)
            if self.cards["flagship"]:
                fx[2] += 2
            self.apply(tuple(fx))
            return "ok"
        self.apply(bad_fx)
        return "bad"

    def event(self, choice_refuse=True):
        """回合事件，在行动结算之后触发。返回事件 id 或 None。"""
        t = self.turn
        if t == 1:
            # 奥马尔·阿迦靠政变继位迪伊，禁卫军不稳
            self.apply((0, -3, 2, -2))
            return "omar_coup"
        if t == 5:
            # 1815 年 5 月 20 日迪凯特带 10 艘战舰从纽约出发
            self.apply((0, -2, 0, -2))
            return "decatur_sails"
        if t == 7:
            # 迪凯特第一次最后通牒：交出俘虏、废除纳贡。拒绝是旗舰牌的前提。
            if choice_refuse:
                self.refused_ultimatum = True
                self.apply((0, 3, 0, -2))
                return "refuse_ultimatum"
            self.die("forced_treaty")
            return "forced_treaty"
        if t == 8:
            # 1815 年 6 月 17 日加塔角海战：旗舰马舒达号命运在此一战
            if self.cards["flagship"]:
                self.apply((0, 4, -2, 0))
                return "gata_flagship_saved"
            r = self.battle("gata", 50, 40, (0, 4, -2, 0),
                            (0, -2, -5, 0), (0, -6, -8, 0))
            if r == "bad":
                self.flagship_lost = True
            return "gata_" + r
        if t == 9:
            # 1815 年 6 月 29 日迪凯特兵临阿尔及尔
            if self.us_pause > 0:
                return "decatur_paused"
            self.apply((-4, -4, 0, -3))
            return "decatur_at_algiers"
        if t == 10:
            # T10 格里埃号上的被迫签约
            if self.flagship_lost or not self.cards["flagship"]:
                self.die("forced_treaty")
                return "forced_treaty"
            self.apply((0, 2, 0, 2))
            return "treaty_avoided"
        if t == 15:
            # 同时与西班牙、荷兰、普鲁士、丹麦、俄国、那不勒斯开战
            self.apply((-4, -2, 0, 0))
            return "six_wars"
        if t == 21:
            # 禁卫军骚动：新迪伊靠政变上台，禁卫军随时可能再杀一个迪伊
            # 禁卫军骚动：只有民心或金钱真的见底时才会被废黜；
            # 安抚过禁卫军（发饷 >=3 次）或底子还厚时只是人心浮动
            if (self.people < 25 or self.money < 5) and self.appease_count < 3:
                self.die("deposed")
                return "deposed"
            self.apply((0, -3, 0, 0))
            return "janissary_unrest"
        if t == 26:
            self.apply((-4, -3, 0, 0))
            return "winter_supply"
        if t == 32:
            # 欧洲列强在维也纳会议后反要英荷来谈判
            self.apply((-3, 0, 0, -2))
            return "europe_pressure"
        if t == 36:
            # 春季谈判试探：外交够硬才能占上风
            if self.diplo >= 45:
                self.apply((3, 2, 0, 2))
                return "spring_talks_good"
            self.apply((0, -2, 0, -3))
            return "spring_talks_failed"
        if t == 42:
            # 私掠船队战果：有旗舰牌则私掠仍有收获
            if self.cards["flagship"]:
                self.apply((2, 3, 0, 0))
                return "privateer_success"
            self.apply((-3, -4, -3, 0))
            return "privateer_losses"
        if t == 49:
            # 英荷联合舰队在地中海集结
            self.apply((0, -3, 0, -2))
            return "fleet_gathering"
        if t == 51:
            # 1816 年 8 月 27 日英荷舰队炮轰阿尔及尔 9 小时：本关第二道关口
            if self.cards["hide_port"]:
                if self.army < 20:
                    self.bombarded = True
                    self.die("bombarded")
                    return "bombarded"
                # 迪凯特兵临城下发现港口是空的，无船可俘，炮口没东西可打
                self.apply((6, 8, -4, 5))
                return "empty_port"
            if self.cards["alliance"]:
                self.apply((0, 5, -5, 0))
                return "alliance_deters"
            self.bombarded = True
            self.die("bombarded")
            return "bombarded"
        if t == 56:
            # 炮轰后的封锁与谈判
            if self.cards["alliance"]:
                self.apply((2, 3, 0, 0))
                return "alliance_holds"
            self.apply((-3, -4, -3, 0))
            return "blockade_pressure"
        if t == 60:
            # 第二份条约的谈判试探
            if self.diplo >= 50:
                self.apply((4, 0, 0, 3))
                return "treaty_talks_good"
            self.apply((-3, 0, 0, 0))
            return "treaty_talks_hard"
        if t == 63:
            # 1816 年 12 月美方最后施压
            r = self.battle("final_push", 56, 44, (0, 3, -3, 0),
                            (0, -3, -6, 0), (0, -6, -9, 0), floor=28)
            return "final_push_" + r
        return None

    def die(self, cause):
        self.alive = False
        self.death_turn = self.turn
        self.death_cause = cause

    def check_fail(self):
        if not self.alive:
            return
        money_dead = self.money < 0
        people_dead = self.people <= 0
        if (money_dead or people_dead) and not self.rescue_used \
                and self.turn < NUM_TURNS:
            # 绝境求生（同前几关口径）
            self.rescue_used = True
            self.rescue_turn = self.turn
            if money_dead and people_dead:
                self.money = 0
                self.people = 1
            elif money_dead:
                self.money = 0
                self.people = max(1, self.people - 2)
            else:
                self.people = 1
                self.money = max(0, self.money - 2)
            money_dead = self.money < 0
            people_dead = self.people <= 0
        if money_dead:
            self.die("bankrupt")
        elif people_dead:
            self.die("people_collapse")
        elif self.army < 0:
            self.die("army_collapse")
        elif self.diplo < 0:
            self.die("diplo_collapse")

    # ------------------------------------------------------------ 回合
    def play_turn(self, picks, choice_refuse=True):
        """picks: {'internal': id, 'military': id, 'diplo': id}"""
        assert self.alive and self.turn <= NUM_TURNS
        for cat in ("internal", "military", "diplo"):
            aid = picks[cat]
            if ACTION_CATEGORY.get(aid) != cat:
                raise ValueError(f"turn {self.turn}: {aid} is not a {cat} action")
            if not action_unlocked(aid, self.turn):
                raise ValueError(f"turn {self.turn}: {aid} is locked")
            self.action_counts[aid] += 1
            # 实际效果走 effective_fx（含窗口削弱与旗舰私掠减半）
            self.apply(effective_fx(aid, self.turn, self.cards["flagship"]))
            if aid == "repair_fort":
                self.fort_repaired = True
                self.fort = min(FORT_MAX, self.fort + 1)
            elif aid == "keep_flagship":
                self.flagship_safe = True
            elif aid == "hide_ships":
                self.hide_prep += 1
            elif aid == "contact":
                self.contacts += 1
            elif aid == "appease":
                self.appease_count += 1
            elif aid == "patrol":
                if self.rng.random() < 0.25:
                    self.apply((0, 0, -5, 0))  # 巡逻队遇上美舰
                elif self.cards["flagship"]:
                    self.apply((2, 0, 0, 0))   # 旗舰在，护航缴获更多
            elif aid == "negotiate":
                if self.rng.random() < 0.20:
                    self.apply((0, 0, 0, -4))  # 谈判谈崩
        # 卡牌持续效果
        if self.cards["flagship"] and self.turn % 4 == 0:
            if self.rng.random() < 0.7:
                self.apply((0, 1, 2, 0))       # 旗舰在港，舰队士气
        if self.cards["alliance"] and self.turn % 6 == 0:
            self.apply((-1, 0, 2, 0))          # 联盟舰队续供（要分战利品）
        # 美军攻势暂停 2 回合：T9-T10 压力事件已在 event() 里跳过，
        # 这里把暂停计数递减
        if self.us_pause > 0:
            self.us_pause -= 1
        # 战争消耗
        self.apply(upkeep(self.turn))
        # 随机冲击
        roll = self.rng.random()
        for cap, _sid, fx in SHOCKS:
            if roll < cap:
                self.apply(fx)
                break
        # 历史事件
        self.event(choice_refuse=choice_refuse)
        self.check_fail()
        self.clamp()
        if self.alive:
            self.turn += 1

    # ------------------------------------------------------------ 尾声
    def epilogue(self, choice="capture"):
        """T64-T67 俘获美国商船：一次决断。返回 (评级, 尾声分)。"""
        if choice == "consolidate":
            return ("全身而退", 0)
        # 军事定俘获规模（本关军事分布高于第 5 关：开局 45 + 联盟 +25，
        # 阈值上调 5 点以保留区分度）
        if self.army >= 80:
            scale = 3
        elif self.army >= 60:
            scale = 2
        elif self.army >= 40:
            scale = 1
        else:
            scale = 0
        # 外交定能不能保住成果
        if scale == 0:
            return ("空手而归", 0)
        if self.diplo >= 32:
            kept = scale
        elif self.diplo >= 18:
            kept = max(1, scale - 1)
        else:
            return ("到手又丢了", 0)
        score = kept * 5
        grade = {3: "俘获整支船队", 2: "俘获多艘商船", 1: "抓到一两艘"}[kept]
        return (grade, score)


def grade(total, money, people, army, diplo, lines=(311, 256)):
    """评级线按系列方法定：零模式束搜索最优合计 366 的 85%/70% 下取整
    = 311/256（v2.10；基线束宽 5000/10000 最优 364/369，改后束 361/366，
    取改后较高者 366。旧线 280/231 来自低噪声近最优 330，是低估，按补丁 1
    修正，不代表难度增加）。短板只降一档。"""
    hi, lo = lines
    if total >= hi:
        g = 2
    elif total >= lo:
        g = 1
    else:
        g = 0
    if money < 1 or people < 20 or army < 20 or diplo < 20:
        g = max(0, g - 1)
    return ("根基不稳", "勉强稳住", "根基已固")[g]


# ---------------------------------------------------------------- 打法
# 合理打法 = 带噪声的启发式（模拟真人合理但不完美的决策），
# 不同 persona 的权重与噪声不同。random 是对照组，不算合理打法。

PERSONAS = {
    #               money people army diplo 噪声  抢牌  炮台目标 藏船
    "balanced":       dict(w=(1.0, 1.1, 1.0, 0.9), noise=2.0, cards=True,  fort_target=3, hide=True),
    "flagship_first": dict(w=(0.95, 1.15, 1.05, 0.9), noise=1.7, cards=True,  fort_target=3, hide=True),
    "fortress":       dict(w=(1.05, 1.0, 1.0, 0.8), noise=2.1, cards=True,  fort_target=5, hide=False),
    "trade_diplo":    dict(w=(1.1, 1.05, 0.85, 1.0), noise=2.3, cards=True,  fort_target=3, hide=False),
    "people_first":   dict(w=(1.05, 1.2, 0.9, 0.85), noise=2.1, cards=True,  fort_target=3, hide=True),
    "army_rush":      dict(w=(1.0, 1.05, 1.2, 0.8), noise=2.2, cards=True,  fort_target=4, hide=False),
    "no_cards":       dict(w=(1.0, 1.1, 1.0, 0.9), noise=2.0, cards=False, fort_target=3, hide=False),
}
REASONABLE = ["balanced", "flagship_first", "fortress",
              "trade_diplo", "people_first", "army_rush"]


def choose_actions(game, persona, rng):
    cfg = PERSONAS[persona]
    picks = {}
    deficit = {
        "money": 1.8 if game.money < 20 else (0.6 if game.money > 70 else 1.0),
        "people": 1.9 if game.people < 40 else (0.6 if game.people > 75 else 1.0),
        "army": 1.5 if game.army < 48 else (0.55 if game.army > 80 else 1.0),
        "diplo": 1.4 if game.diplo < 30 else (0.5 if game.diplo > 75 else 0.9),
    }
    weights = [cfg["w"][i] * deficit[k]
               for i, k in enumerate(("money", "people", "army", "diplo"))]
    for cat, acts in ACTIONS.items():
        best, best_score = None, None
        for a in acts:
            if not action_unlocked(a["id"], game.turn):
                continue
            fx = effective_fx(a["id"], game.turn, game.cards["flagship"])
            score = sum(weights[i] * fx[i] for i in range(4))
            # 战略加成：牌链、炮台、藏船
            if cfg["cards"] and game.turn <= 10:
                if a["id"] == "keep_flagship" and not game.flagship_safe:
                    score += 12
                if a["id"] == "repair_fort" and not game.fort_repaired:
                    score += 12
                if a["id"] == "contact" and game.contacts < 2:
                    score += 12
            if a["id"] == "repair_fort":
                if game.fort < cfg["fort_target"] and game.turn < 51:
                    score += 10 if game.turn > 30 else 5
                elif game.fort >= FORT_MAX:
                    score -= 8
            if a["id"] == "hide_ships":
                if cfg["hide"] and game.hide_prep < 3 and 10 <= game.turn < 51:
                    score += 9
                elif game.hide_prep >= 3:
                    score -= 6
            if a["id"] in ("keep_flagship",) and game.turn > 10:
                score -= 3
            score += rng.gauss(0, cfg["noise"])
            if best_score is None or score > best_score:
                best, best_score = a["id"], score
        picks[cat] = best
    return picks


def run_game(strategy, seed):
    rng = random.Random(seed)
    game = Game(rng)
    while game.alive and game.turn <= NUM_TURNS:
        if strategy == "random":
            picks = {cat: rng.choice([a["id"] for a in acts
                                      if action_unlocked(a["id"], game.turn)])
                     for cat, acts in ACTIONS.items()}
            for card in ("flagship", "alliance", "hide_port"):
                if game.card_ready(card) and rng.random() < 0.5:
                    game.play_card(card)
            refuse = rng.random() >= 0.1
        else:
            if PERSONAS[strategy]["cards"]:
                for card in ("flagship", "alliance", "hide_port"):
                    if game.card_ready(card):
                        game.play_card(card)
            picks = choose_actions(game, strategy, rng)
            refuse = True
        game.play_turn(picks, choice_refuse=refuse)
    survived = game.alive and game.turn > NUM_TURNS
    result = {
        "strategy": strategy, "seed": seed, "survived": survived,
        "death_turn": game.death_turn, "death_cause": game.death_cause,
        "final": {"money": game.money, "people": game.people,
                  "army": game.army, "diplo": game.diplo},
        "total": game.total(),
        "cards": dict(game.cards), "card_turns": dict(game.card_turns),
        "fort": game.fort, "hide_prep": game.hide_prep,
        "rescue_used": game.rescue_used,
        "actions": dict(game.action_counts),
    }
    if survived:
        choice = "capture" if game.army >= 40 else "consolidate"
        g, score = game.epilogue(choice)
        result["epilogue"] = {"choice": choice, "grade": g, "score": score}
    return result


def summarize(strategy, games, seed0):
    results = [run_game(strategy, seed0 + i) for i in range(games)]
    survivors = [r for r in results if r["survived"]]
    deaths = [r for r in results if not r["survived"]]
    surv_actions = Counter()
    for r in survivors:
        surv_actions.update(r["actions"].keys())
    summary = {
        "strategy": strategy, "games": games,
        "survived": len(survivors),
        "survival_rate": round(len(survivors) / games, 4) if games else 0,
        "death_causes": dict(Counter(r["death_cause"] for r in deaths)),
        "median_death_turn": (statistics.median(
            [r["death_turn"] for r in deaths]) if deaths else None),
        "card_rates": {
            c: round(sum(1 for r in results if r["cards"][c]) / games, 4)
            for c in ("flagship", "alliance", "hide_port")},
        "card_rates_survivors": {
            c: (round(sum(1 for r in survivors if r["cards"][c])
                      / len(survivors), 4) if survivors else None)
            for c in ("flagship", "alliance", "hide_port")},
        "actions_in_survivors": sorted(surv_actions.keys()),
        "action_count_in_survivors": len(surv_actions),
        "survivor_total_mean": (round(statistics.mean(
            [r["total"] for r in survivors]), 1) if survivors else None),
        "survivor_total_max": (max(r["total"] for r in survivors)
                               if survivors else None),
        "survivor_final_mean": (
            {k: round(statistics.mean([r["final"][k] for r in survivors]), 1)
             for k in ("money", "people", "army", "diplo")}
            if survivors else None),
        "rescue_rate": round(
            sum(1 for r in results if r["rescue_used"]) / games, 4),
        "epilogue_grades": dict(Counter(
            r["epilogue"]["grade"] for r in survivors)),
    }
    return summary


def main():
    ap = argparse.ArgumentParser(description="第 4 关阿尔及利亚模拟器")
    ap.add_argument("--strategy", default="balanced",
                    choices=list(PERSONAS) + ["random"])
    ap.add_argument("--all", action="store_true", help="跑全部打法")
    ap.add_argument("--games", type=int, default=3000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--json", default=None, help="把汇总写入该 JSON 文件")
    ap.add_argument("--optimal", action="store_true",
                    help="低噪声近最优搜索：6 persona × 噪声 0.15/0.3/0.6 × 1000 局，"
                         "取幸存者最高合计，用于按 85%/70% 定评级线")
    args = ap.parse_args()

    if args.optimal:
        best = None
        best_info = None
        total_games = 0
        for persona in REASONABLE:
            for noise in (0.15, 0.3, 0.6):
                old = PERSONAS[persona]["noise"]
                PERSONAS[persona]["noise"] = noise
                for i in range(1000):
                    r = run_game(persona, 10000 + i)
                    total_games += 1
                    if r["survived"] and (best is None or r["total"] > best):
                        best = r["total"]
                        best_info = {"strategy": persona, "noise": noise,
                                     "seed": 10000 + i, "final": r["final"],
                                     "cards": r["cards"]}
                PERSONAS[persona]["noise"] = old
        hi = round(best * 0.85)
        lo = round(best * 0.70)
        print(json.dumps({"optimal_games": total_games, "optimal_total": best,
                          "best": best_info, "grade_lines": [hi, lo]},
                         ensure_ascii=False, indent=2))
        return

    strategies = (REASONABLE + ["no_cards", "random"]) if args.all \
        else [args.strategy]
    summaries = [summarize(s, args.games, args.seed) for s in strategies]
    reasonable = [s for s in summaries if s["strategy"] in REASONABLE]
    report = {"games_per_strategy": args.games, "seed": args.seed,
              "strategies": summaries}
    if reasonable:
        tot_games = sum(s["games"] for s in reasonable)
        tot_surv = sum(s["survived"] for s in reasonable)
        report["reasonable_aggregate"] = {
            "strategies": REASONABLE, "games": tot_games,
            "survived": tot_surv,
            "survival_rate": round(tot_surv / tot_games, 4),
            "card_rates": {
                c: round(sum(s["card_rates"][c] * s["games"]
                             for s in reasonable) / tot_games, 4)
                for c in ("flagship", "alliance", "hide_port")},
            "actions_in_survivors": sorted(set().union(
                *[set(s["actions_in_survivors"]) for s in reasonable])),
        }
        report["reasonable_aggregate"]["action_count_in_survivors"] = len(
            report["reasonable_aggregate"]["actions_in_survivors"])
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
