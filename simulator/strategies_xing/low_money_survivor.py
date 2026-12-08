# FILE: low_money_survivor.py
# 打法名：极限省钱求生流
# 思路：极限省钱；每回合三类都选本类最便宜的未被禁行动（内政audit/levy优先，军事stock，外交probe），只在某项低于安全线（people<25/army<15/diplo<10）时才花一次钱补那项。
# 适用：资源极度紧张、必须精打细算的局面
def choose(state):
    clues = state.get("clues", 0)
    chart_used = state.get("chart_used", False)
    coast = state.get("coast", 2)
    people = state.get("people", 65)
    army = state.get("army", 35)
    diplo = state.get("diplo", 20)
    money = state.get("money", 45)

    # 内政：最便宜优先
    internal = "audit" if _nb(state, "internal", "audit") else _fb(state, "internal", ["audit", "levy", "tax"])

    # 军事：最便宜stock
    military = "stock" if _nb(state, "military", "stock") else _fb(state, "military", ["stock", "fleet", "drill"])

    # 外交：最便宜probe
    diplo_act = "probe" if _nb(state, "diplo", "probe") else _fb(state, "diplo", ["probe", "neighbors", "ottoman"])

    # 安全线检查：只补一项
    if people < 25:
        internal = "smallrelief" if _nb(state, "internal", "smallrelief") else _fb(state, "internal", ["smallrelief", "relief", "audit"])
    elif army < 15:
        military = "drill" if _nb(state, "military", "drill") else _fb(state, "military", ["drill", "stock", "fleet"])
    elif diplo < 10:
        diplo_act = "neighbors" if _nb(state, "diplo", "neighbors") else _fb(state, "diplo", ["neighbors", "ottoman", "probe"])

    chart = (coast >= 3 and clues >= 2 and not chart_used and army < 100)
    return {"internal": internal, "military": military, "diplo": diplo_act, "chart": chart}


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
