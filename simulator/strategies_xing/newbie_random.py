# FILE: newbie_random.py
# 打法名：新手乱点流
# 思路：每回合随机选未被禁行动，但像真人：前期内政70%概率选tax、军事60%概率选drill；后期随机均匀；chart条件满足时50%概率打。
# 适用：模拟新手随机操作、用于对照基准。
import random

def choose(state):
    turn = state.get("turn", 1)
    money = state.get("money", 45)
    people = state.get("people", 65)
    army = state.get("army", 35)
    coast = state.get("coast", 2)
    clues = state.get("clues", 0)
    chart_used = state.get("chart_used", False)
    actions = state.get("actions", {})

    def pick(category, bias_id, bias_prob):
        pool = actions.get(category, [])
        if not pool:
            return {"internal": "audit", "military": "stock", "diplo": "neighbors"}.get(category, "audit")
        available = [a for a in pool if not a.get("blocked", False)]
        if not available:
            for a in pool:
                if a.get("fallback", False):
                    return a["id"]
            return pool[0]["id"]
        if bias_id and random.random() < bias_prob:
            for a in available:
                if a["id"] == bias_id:
                    return a["id"]
        return random.choice(available)["id"]

    if turn <= 7:
        internal = pick("internal", "tax", 0.7)
        military = pick("military", "drill", 0.6)
        diplo = pick("diplo", None, 0.0)
    else:
        internal = pick("internal", None, 0.0)
        military = pick("military", None, 0.0)
        diplo = pick("diplo", None, 0.0)

    chart = (coast >= 3 and clues >= 2 and not chart_used and army < 100)
    if chart and random.random() < 0.5:
        chart = True
    else:
        chart = False
    return {"internal": internal, "military": military, "diplo": diplo, "chart": chart}
