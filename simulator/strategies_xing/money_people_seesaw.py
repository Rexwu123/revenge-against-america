# FILE: money_people_seesaw.py
# 打法名：金钱民心跷跷板流
# 思路：金钱与民心跷跷板；money高（>=50）就花钱赈济换民心，money低（<30）就tax/levy赚钱，民心高（>=70）就tax，民心低（<45）就relief；军事stock为主。
# 适用：金钱与民心波动交替的局面，适合弹性调控
def choose(state):
    clues = state.get("clues", 0)
    chart_used = state.get("chart_used", False)
    coast = state.get("coast", 2)
    army = state.get("army", 35)
    money = state.get("money", 45)
    people = state.get("people", 65)

    # 内政：跷跷板核心
    if money >= 50:
        internal = "relief" if _nb(state, "internal", "relief") else _fb(state, "internal", ["relief", "smallrelief", "tax"])
    elif money < 30:
        if people >= 70:
            internal = "tax" if _nb(state, "internal", "tax") else _fb(state, "internal", ["tax", "levy", "audit"])
        elif people < 45:
            internal = "relief" if _nb(state, "internal", "relief") else _fb(state, "internal", ["relief", "smallrelief", "tax"])
        else:
            internal = "levy" if _nb(state, "internal", "levy") else _fb(state, "internal", ["levy", "tax", "audit"])
    elif people >= 70:
        internal = "tax" if _nb(state, "internal", "tax") else _fb(state, "internal", ["tax", "levy", "audit"])
    elif people < 45:
        internal = "relief" if _nb(state, "internal", "relief") else _fb(state, "internal", ["relief", "smallrelief", "tax"])
    else:
        internal = "audit" if _nb(state, "internal", "audit") else _fb(state, "internal", ["audit", "tax", "levy"])

    # 军事：stock为主
    military = "stock" if _nb(state, "military", "stock") else _fb(state, "military", ["stock", "fleet", "drill"])

    # 外交：看diplo
    diplo = state.get("diplo", 20)
    if diplo < 25:
        diplo_act = "ottoman" if _nb(state, "diplo", "ottoman") else _fb(state, "diplo", ["ottoman", "neighbors", "probe"])
    else:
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
