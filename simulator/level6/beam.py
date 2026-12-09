#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
第 6 关菲律宾束搜索（beam search）：确定性口径下求近最优合计，
验收 A1：宽 5,000 与宽 10,000 两次最优都 ≤ 基线 314。

确定性口径：随机冲击不触发、袭扰不被伏击、谈判不谈崩、
马尼拉围攻持续招募不触发（等价于 rng 恒返回 0.99）。
状态位与 sim.py 对齐；self_check() 把最优路径回放到 sim.Game 核对。
"""
import itertools
import random

import sim

# state: (money, people, army, diplo, front, tech, mob_luzon, mob_visayas,
#         refused, contacts, pass_prep, cards_mask, rescue_used)
# cards_mask: 1=siege 2=guerrilla 4=tirad


def _combos(turn):
    cats = []
    for cat in ("internal", "military", "diplo"):
        cats.append([a["id"] for a in sim.ACTIONS[cat]
                     if sim.action_unlocked(a["id"], turn)])
    raw = []
    for picks in itertools.product(*cats):
        if turn > 30 and "pass_prep" in picks:
            continue  # T30 后关口布防无用且被操练严格支配
        fx = [0, 0, 0, 0]
        for aid in picks:
            f = sim.effective_fx(aid, turn)
            for i in range(4):
                fx[i] += f[i]
        # 有益副作用标记（fortify 可能破坏隐藏牌，单独区分不参与支配）
        flags = tuple(aid in picks for aid in
                      ("mobilize_luzon", "mobilize_visayas", "pass_prep",
                       "upgrade", "local_forces", "raid_supply"))
        raw.append((picks, tuple(fx), flags, "fortify_front" in picks))
    # 支配剪枝：fx 全面不差且有益副作用不缺、fortify 标记相同者支配对方
    combos = []
    for i, (picks, fx, flags, fort) in enumerate(raw):
        dominated = False
        for j, (_p2, fx2, flags2, fort2) in enumerate(raw):
            if i == j or fort != fort2:
                continue
            if all(fx2[k] >= fx[k] for k in range(4)) and \
                    all(flags2[k] >= flags[k] for k in range(6)) and \
                    (fx2 != fx or flags2 != flags):
                dominated = True
                break
        if not dominated:
            combos.append((picks, fx))
    return combos


def _card_ready(st, card, turn):
    money, people, army, diplo, front, tech, ml, mv, refused, contacts, prep, mask, rescue = st
    if card == "siege":
        return not mask & 1 and ml and mv and people >= 50 and refused
    if card == "guerrilla":
        return not mask & 2 and mask & 1 and contacts >= 2 and money >= 18 and people >= 50
    if card == "tirad":
        return not mask & 4 and mask & 2 and prep >= 3 and front <= 3 and turn <= 30
    return False


def _play_card(st, card):
    money, people, army, diplo, front, tech, ml, mv, refused, contacts, prep, mask, rescue = st
    if card == "siege":
        people += 8; army += 12; mask |= 1
    elif card == "guerrilla":
        money -= 15; army += 15; diplo += 2; mask |= 2
    elif card == "tirad":
        people += 5; army += 5; mask |= 4
    return (min(100, money), min(100, people), min(100, army), min(100, diplo),
            front, tech, ml, mv, refused, contacts, prep, mask, rescue)


_EVENT_TURNS = {1, 3, 5, 8, 12, 20, 28, 30, 40, 50, 57, 66, 77, 85, 96, 105, 116, 120}


def _battle(st, need_good, need_ok, good, ok, bad, floor=None):
    money, people, army, diplo, front, tech, ml, mv, refused, contacts, prep, mask, rescue = st
    eff = army + tech * 2
    if floor is not None and eff < floor:
        return None
    if eff >= need_good:
        fx = good
    elif eff >= need_ok:
        fx = list(ok)
        if mask & 2:
            fx[2] += 2
        fx = tuple(fx)
    else:
        fx = bad
    return (money + fx[0], people + fx[1], army + fx[2], diplo + fx[3],
            front, tech, ml, mv, refused, contacts, prep, mask, rescue)


def _event(st, turn):
    money, people, army, diplo, front, tech, ml, mv, refused, contacts, prep, mask, rescue = st
    eff = army + tech * 2
    if turn == 1:
        return _battle(st, 46, 36, (0, 4, -2, 0), (0, -2, -5, 0), (0, -6, -8, 0))
    if turn == 3:
        return (money, people + 3, army, diplo - 2, front, tech, ml, mv,
                True, contacts, prep, mask, rescue)
    if turn == 5:
        if eff < 20:
            return None
        score = eff + front * 8
        if front >= 4 and eff >= 50:
            return (money, people + 5, army - 4, diplo, front, tech, ml, mv, refused, contacts, prep, mask, rescue)
        if score >= 72:
            return (money, people + 2, army - 6, diplo, max(0, front - 1), tech, ml, mv, refused, contacts, prep, mask, rescue)
        return (money, people - 7, army - 7, diplo, max(0, front - 1), tech, ml, mv, refused, contacts, prep, mask, rescue)
    if turn == 8:
        return _battle(st, 52, 40, (0, 4, -3, 0), (0, -2, -6, 0), (0, -6, -9, 0))
    if turn == 12:
        return _battle(st, 54, 42, (0, 4, -3, 0), (0, -2, -6, 0), (0, -6, -9, 0))
    if turn == 20:
        return (money, people - 4, army - 3, diplo, front, tech, ml, mv, refused, contacts, prep, mask, rescue)
    if turn == 28:
        return _battle(st, 58, 44, (0, 3, -4, 0), (0, -3, -7, 0), (0, -7, -10, 0), floor=24)
    if turn == 30:
        if mask & 4:
            if eff < 20:
                return None
            return (money + 6, people + 8, army - 4, diplo + 5, front, tech, ml, mv, refused, contacts, prep, mask, rescue)
        score = eff + front * 8
        if front >= 4 and eff >= 55:
            return (money, people + 5, army - 5, diplo, front, tech, ml, mv, refused, contacts, prep, mask, rescue)
        if score >= 95:
            return (money, people + 3, army - 8, diplo, max(0, front - 1), tech, ml, mv, refused, contacts, prep, mask, rescue)
        return (money, people - 8, army - 10, diplo, max(0, front - 1), tech, ml, mv, refused, contacts, prep, mask, rescue)
    if turn == 40:
        if mask & 2:
            return (money + 2, people + 3, army, diplo, front, tech, ml, mv, refused, contacts, prep, mask, rescue)
        return (money - 3, people - 4, army - 3, diplo, front, tech, ml, mv, refused, contacts, prep, mask, rescue)
    if turn == 50:
        if people >= 55:
            return (money, people + 2, army, diplo + 2, front, tech, ml, mv, refused, contacts, prep, mask, rescue)
        return (money, people - 5, army - 4, diplo, front, tech, ml, mv, refused, contacts, prep, mask, rescue)
    if turn == 57:
        if diplo >= 45:
            return (money + 3, people + 2, army, diplo + 2, front, tech, ml, mv, refused, contacts, prep, mask, rescue)
        return (money, people - 2, army, diplo - 3, front, tech, ml, mv, refused, contacts, prep, mask, rescue)
    if turn == 66:
        return (money, people - 3, army, diplo - 3, front, tech, ml, mv, refused, contacts, prep, mask, rescue)
    if turn == 77:
        if eff >= 42 or (mask & 2 and eff >= 32 and people >= 30):
            return (money, people + 4, army - 6, diplo, front, tech, ml, mv, refused, contacts, prep, mask, rescue)
        return None
    if turn == 85:
        return _battle(st, 56, 44, (0, 3, -3, 0), (0, -3, -6, 0), (0, -6, -9, 0), floor=26)
    if turn == 96:
        return (money, people + 4, army, diplo - 3, front, tech, ml, mv, refused, contacts, prep, mask, rescue)
    if turn == 105:
        return (money - 3, people - 5, army - 3, diplo, front, tech, ml, mv, refused, contacts, prep, mask, rescue)
    if turn == 116:
        return _battle(st, 54, 42, (0, 3, -3, 0), (0, -3, -6, 0), (0, -6, -9, 0), floor=28)
    if turn == 120:
        return _battle(st, 52, 42, (0, 3, -3, 0), (0, -3, -6, 0), (0, -6, -9, 0), floor=28)
    return st


def _transition(st, picks, fx, turn):
    money, people, army, diplo, front, tech, ml, mv, refused, contacts, prep, mask, rescue = st
    money += fx[0]; people += fx[1]; army += fx[2]; diplo += fx[3]
    for aid in picks:
        if aid == "mobilize_luzon":
            ml = True
        elif aid == "mobilize_visayas":
            mv = True
        elif aid == "fortify_front":
            front = min(sim.FRONT_MAX, front + 1)
        elif aid == "pass_prep":
            prep += 1
        elif aid == "upgrade":
            if tech >= sim.TECH_MAX:
                money += 3; army -= 1  # 满级 fx 应为 (-3,0,3,0)，修正组合 fx 的 (-6,0,4,0)
            else:
                tech += 1
        elif aid == "local_forces":
            contacts += 1
        elif aid == "raid_supply":
            if mask & 2:
                money += 2
    if mask & 2 and turn % 6 == 0:
        army += 2
    up = sim.upkeep(turn)
    money += up[0]; people += up[1]; army += up[2]; diplo += up[3]
    st = (money, people, army, diplo, front, tech, ml, mv, refused,
          contacts, prep, mask, rescue)
    if turn in _EVENT_TURNS:
        st = _event(st, turn)
    if st is None:
        return None
    money, people, army, diplo, front, tech, ml, mv, refused, contacts, prep, mask, rescue = st
    # check_fail（含绝境求生）
    if (money < 0 or people <= 0) and not rescue and turn < sim.NUM_TURNS:
        rescue = True
        if money < 0 and people <= 0:
            money, people = 0, 1
        elif money < 0:
            money, people = 0, max(1, people - 2)
        else:
            people, money = 1, max(0, money - 2)
    if money < 0 or people <= 0 or army < 0 or diplo < 0:
        return None
    return (min(100, money), min(100, people), min(100, army), min(100, diplo),
            front, tech, ml, mv, refused, contacts, prep, mask, rescue)


def _score(st, turn):
    money, people, army, diplo, front, tech, ml, mv, refused, contacts, prep, mask, rescue = st
    total = money + people + army + diplo
    bonus = bin(mask).count("1") * 12 + tech * 4 + front * 2
    if not mask & 1 and turn <= 30:
        bonus += (6 if ml else 0) + (6 if mv else 0) + (6 if refused else 0)
    if mask & 1 and not mask & 2 and turn <= 30:
        bonus += min(contacts, 2) * 5
    if mask & 2 and not mask & 4 and turn <= 30:
        bonus += min(prep, 3) * 5 - (10 if front > 3 else 0)
    penalty = sum(max(0, 25 - v) for v in (money, people, army, diplo)) * 0.7
    return total + bonus - penalty


def beam_search(width=5000):
    init = (sim.INITIAL["money"], sim.INITIAL["people"], sim.INITIAL["army"],
            sim.INITIAL["diplo"], sim.FRONT_START, 0, False, False, False,
            0, 0, 0, False)
    layers = [[(init, -1, None, ())]]  # (state, parent_idx, picks, cards_played)
    for turn in range(1, sim.NUM_TURNS + 1):
        # 预计算组合的快速形式：fx 四元组 + 副作用位标记
        combos = []
        for picks, fx in _combos(turn):
            flags = 0
            if "mobilize_luzon" in picks: flags |= 1
            if "mobilize_visayas" in picks: flags |= 2
            if "fortify_front" in picks: flags |= 4
            if "pass_prep" in picks: flags |= 8
            if "upgrade" in picks: flags |= 16
            if "local_forces" in picks: flags |= 32
            if "raid_supply" in picks: flags |= 64
            combos.append((picks, fx[0], fx[1], fx[2], fx[3], flags))
        up = sim.upkeep(turn)
        cand = {}
        for idx, (st, _p, _picks, _cards) in enumerate(layers[-1]):
            variants = [(st, ())]
            base, played = st, []
            for card in ("siege", "tirad"):
                if _card_ready(base, card, turn):
                    base = _play_card(base, card)
                    played.append(card)
            variants = [(base, tuple(played))]
            if _card_ready(base, "guerrilla", turn):
                variants.append((_play_card(base, "guerrilla"),
                                 tuple(played + ["guerrilla"])))
            for vst, cards_played in variants:
                money0, people0, army0, diplo0, front0, tech0, ml0, mv0, \
                    refused0, contacts0, prep0, mask0, rescue0 = vst
                for picks, fx0, fx1, fx2, fx3, flags in combos:
                    money = money0 + fx0; people = people0 + fx1
                    army = army0 + fx2; diplo = diplo0 + fx3
                    front, tech, ml, mv = front0, tech0, ml0, mv0
                    contacts, prep = contacts0, prep0
                    if flags & 1: ml = True
                    if flags & 2: mv = True
                    if flags & 4 and front < sim.FRONT_MAX: front += 1
                    if flags & 8: prep += 1
                    if flags & 16:
                        if tech >= sim.TECH_MAX:
                            money += 3; army -= 1
                        else:
                            tech += 1
                    if flags & 32: contacts += 1
                    if flags & 64 and mask0 & 2: money += 2
                    if mask0 & 2 and turn % 6 == 0: army += 2
                    money += up[0]; people += up[1]
                    army += up[2]; diplo += up[3]
                    nst = (money, people, army, diplo, front, tech, ml, mv,
                           refused0, contacts, prep, mask0, rescue0)
                    if turn in _EVENT_TURNS:
                        nst = _event(nst, turn)
                        if nst is None:
                            continue
                        (money, people, army, diplo, front, tech, ml, mv,
                         refused, contacts, prep, mask, rescue) = nst
                    else:
                        refused, mask, rescue = refused0, mask0, rescue0
                    if (money < 0 or people <= 0) and not rescue \
                            and turn < sim.NUM_TURNS:
                        rescue = True
                        if money < 0 and people <= 0:
                            money, people = 0, 1
                        elif money < 0:
                            money, people = 0, max(1, people - 2)
                        else:
                            people, money = 1, max(0, money - 2)
                    if money < 0 or people <= 0 or army < 0 or diplo < 0:
                        continue
                    if money > 100: money = 100
                    if people > 100: people = 100
                    if army > 100: army = 100
                    if diplo > 100: diplo = 100
                    nst = (money, people, army, diplo, front, tech, ml, mv,
                           refused, contacts, prep, mask, rescue)
                    key = (((((((((((front * 4 + tech) * 2 + ml) * 2 + mv)
                            * 2 + refused) * 3
                           + (contacts if contacts < 2 else 2)) * 4
                           + (prep if prep < 3 else 3)) * 8 + mask) * 2
                           + rescue) * 17 + money // 6) * 17
                           + people // 6) * 17 + army // 6) * 17 + diplo // 6
                    sc = money + people + army + diplo \
                        + bin(mask).count("1") * 12 + tech * 4 + front * 2
                    if turn <= 30:
                        if not mask & 1:
                            sc += (6 if ml else 0) + (6 if mv else 0) \
                                + (6 if refused else 0)
                        elif not mask & 2:
                            sc += (contacts if contacts < 2 else 2) * 5
                        elif not mask & 4:
                            sc += (prep if prep < 3 else 3) * 5 \
                                - (10 if front > 3 else 0)
                    if money < 25: sc -= (25 - money) * 0.7
                    if people < 25: sc -= (25 - people) * 0.7
                    if army < 25: sc -= (25 - army) * 0.7
                    if diplo < 25: sc -= (25 - diplo) * 0.7
                    old = cand.get(key)
                    if old is None or sc > old[0]:
                        cand[key] = (sc, nst, idx, picks, cards_played)
        if not cand:
            return {"width": width, "best_total": None, "survived": False}
        ranked = sorted(cand.values(), key=lambda x: -x[0])[:width]
        layers.append([(nst, idx, picks, cards)
                       for _sc, nst, idx, picks, cards in ranked])
    final = layers[-1]
    best_i = max(range(len(final)), key=lambda i: sum(final[i][0][:4]))
    best = final[best_i][0]
    path = []
    i = best_i
    for turn in range(sim.NUM_TURNS, 0, -1):
        st, parent, picks, cards = layers[turn][i]
        path.append((turn, picks, cards))
        i = parent
    path.reverse()
    return {"width": width, "best_total": sum(best[:4]),
            "final": {"money": best[0], "people": best[1],
                      "army": best[2], "diplo": best[3]},
            "cards_mask": best[11], "tech": best[5], "path": path,
            "survived": True}


class _StubRng(random.Random):
    def random(self):
        return 0.99


def self_check(width=1000):
    """最优路径回放到 sim.Game（确定性 rng），核对合计一致。"""
    result = beam_search(width)
    if not result["survived"]:
        return False
    game = sim.Game(_StubRng(0))
    for turn, picks, cards in result["path"]:
        for card in cards:
            if not game.play_card(card):
                return False
        game.play_turn({"internal": picks[0], "military": picks[1],
                        "diplo": picks[2]}, choice_refuse=True)
        if not game.alive:
            return False
    return game.total() == result["best_total"]


if __name__ == "__main__":
    import argparse, json
    ap = argparse.ArgumentParser(description="第 6 关束搜索")
    ap.add_argument("--width", type=int, default=5000)
    args = ap.parse_args()
    r = beam_search(args.width)
    r.pop("path", None)
    print(json.dumps(r, ensure_ascii=False, indent=2))
