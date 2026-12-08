# FILE: people_diplo_balance.py
# 打法名：民心外交平衡流
# 思路：民心与外交双保；内政看民心（<60 relief，否则 levy），外交看diplo（<30 ottoman，否则 neighbors），军事drill/stock轮换，任一项低于安全线时优先补那项。
# 适用：民心与外交容易同时下滑的局面，适合防守型节奏
def choose(state):
    clues = state.get("clues", 0)
    chart_used = state.get("chart_used", False)
    coast = state.get("coast", 2)
    people = state.get("people", 65)
    diplo = state.get("diplo", 20)
    army = state.get("army", 35)
    money = state.get("money", 45)

    # 内政：民心优先
    if people < 60:
        internal = "relief" if _nb(state, "internal", "relief") else _fb(state, "internal", ["relief", "smallrelief", "levy"])
    else:
        internal = "levy" if _nb(state, "internal", "levy") else _fb(state, "internal", ["levy", "audit", "tax"])

    # 外交：外交优先
    if diplo < 30:
        diplo_act = "ottoman" if _nb(state, "diplo", "ottoman") else _fb(state, "diplo", ["ottoman", "neighbors", "probe"])
    else:
        diplo_act = "neighbors" if _nb(state, "diplo", "neighbors") else _fb(state, "diplo", ["neighbors", "ottoman", "probe"])

    # 军事：drill/stock轮换，安全线优先
    if army < 25:
        military = "drill" if _nb(state, "military", "drill") else _fb(state, "military", ["drill", "stock", "fleet"])
    else:
        t = state.get("turn", 1)
        if t % 2 == 1:
            military = "drill" if _nb(state, "military", "drill") else _fb(state, "military", ["drill", "stock"])
        else:
            military = "stock" if _nb(state, "military", "stock") else _fb(state, "military", ["stock", "drill"])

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
