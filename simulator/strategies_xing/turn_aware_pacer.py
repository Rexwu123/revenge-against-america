# FILE: turn_aware_pacer.py
# 打法名：回合节奏流
# 思路：按回合分段配速；T1-5打基础（tax+drill+neighbors），T6-12补短板（看哪项最低补哪项），T13-17冲岸防与外交（fort+ottoman），T18-20收尾保线（只选不让任一项跌破20的行动）。
# 适用：需要分阶段调整策略的长局，适合有节奏感的玩家
def choose(state):
    t = state.get("turn", 1)
    money = state.get("money", 45)
    people = state.get("people", 65)
    army = state.get("army", 35)
    diplo = state.get("diplo", 20)
    coast = state.get("coast", 2)

    # 默认值：保证任何分支都不会漏设某一类行动
    internal = _fb(state, "internal", ["audit", "tax", "levy"])
    military = _fb(state, "military", ["stock", "drill", "fleet"])
    diplo_act = _fb(state, "diplo", ["neighbors", "ottoman", "probe"])

    if t <= 5:
        # 打基础
        internal = "tax" if _nb(state, "internal", "tax") else _fb(state, "internal", ["tax", "levy", "audit"])
        military = "drill" if _nb(state, "military", "drill") else _fb(state, "military", ["drill", "stock", "fleet"])
        diplo_act = "neighbors" if _nb(state, "diplo", "neighbors") else _fb(state, "diplo", ["neighbors", "ottoman", "probe"])
    elif t <= 12:
        # 补短板
        vals = {"money": money, "people": people, "army": army, "diplo": diplo}
        lowest = min(vals, key=vals.get)
        second = sorted(vals, key=vals.get)[1]
        if lowest == "money":
            internal = "levy" if _nb(state, "internal", "levy") else _fb(state, "internal", ["levy", "tax", "audit"])
        elif lowest == "people":
            internal = "smallrelief" if _nb(state, "internal", "smallrelief") else _fb(state, "internal", ["smallrelief", "relief", "tax"])
        elif lowest == "army":
            military = "drill" if _nb(state, "military", "drill") else _fb(state, "military", ["drill", "stock", "fleet"])
        else:
            diplo_act = "ottoman" if _nb(state, "diplo", "ottoman") else _fb(state, "diplo", ["ottoman", "neighbors", "probe"])
        # 补第二低
        if second == "money" and lowest != "money":
            internal = "levy" if _nb(state, "internal", "levy") else _fb(state, "internal", ["levy", "tax", "audit"])
        elif second == "people" and lowest != "people":
            internal = "smallrelief" if _nb(state, "internal", "smallrelief") else _fb(state, "internal", ["smallrelief", "relief", "tax"])
        elif second == "army" and lowest != "army":
            military = "drill" if _nb(state, "military", "drill") else _fb(state, "military", ["drill", "stock", "fleet"])
        elif second == "diplo" and lowest != "diplo":
            diplo_act = "ottoman" if _nb(state, "diplo", "ottoman") else _fb(state, "diplo", ["ottoman", "neighbors", "probe"])
    elif t <= 17:
        # 冲岸防与外交
        if coast < 5:
            military = "fort" if _nb(state, "military", "fort") else _fb(state, "military", ["fort", "drill", "stock"])
        else:
            military = "drill" if _nb(state, "military", "drill") else _fb(state, "military", ["drill", "stock", "fleet"])
        diplo_act = "ottoman" if _nb(state, "diplo", "ottoman") else _fb(state, "diplo", ["ottoman", "neighbors", "probe"])
        internal = "tax" if _nb(state, "internal", "tax") else _fb(state, "internal", ["tax", "levy", "audit"])
    else:
        # 收尾保线
        internal = _safe_internal(state, money, people)
        military = _safe_military(state, army, coast)
        diplo_act = _safe_diplo(state, diplo)

    chart = (coast >= 3 and state.get("clues", 0) >= 2 and not state.get("chart_used", False) and army < 100)
    return {"internal": internal, "military": military, "diplo": diplo_act, "chart": chart}


def _safe_internal(state, money, people):
    if people < 30:
        return "relief" if _nb(state, "internal", "relief") else _fb(state, "internal", ["relief", "smallrelief", "tax"])
    if money < 10:
        return "levy" if _nb(state, "internal", "levy") else _fb(state, "internal", ["levy", "audit", "tax"])
    return "audit" if _nb(state, "internal", "audit") else _fb(state, "internal", ["audit", "tax", "levy"])


def _safe_military(state, army, coast):
    if army < 25:
        return "drill" if _nb(state, "military", "drill") else _fb(state, "military", ["drill", "stock", "fleet"])
    return "stock" if _nb(state, "military", "stock") else _fb(state, "military", ["stock", "fleet", "drill"])


def _safe_diplo(state, diplo):
    if diplo < 20:
        return "ottoman" if _nb(state, "diplo", "ottoman") else _fb(state, "diplo", ["ottoman", "neighbors", "probe"])
    return "neighbors" if _nb(state, "diplo", "neighbors") else _fb(state, "diplo", ["neighbors", "ottoman", "probe"])


def _nb(state, cat, aid):
    for a in state.get("actions", {}).get(cat, []):
        if a.get("id") == aid:
            return not a.get("blocked", False)
    return True


def _fb(state, cat, ids):
    act_map = {a.get("id"): a for a in state.get("actions", {}).get(cat, [])}
    for aid in ids:
        a = act_map.get(aid)
        if a is None or not a.get("blocked", False):
            return aid
    for a in state.get("actions", {}).get(cat, []):
        if a.get("fallback", False):
            return a.get("id")
    return ids[0]
