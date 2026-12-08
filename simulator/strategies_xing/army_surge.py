# FILE: army_surge.py
# 打法名：军队冲刺流
# 思路：军队冲刺；军事drill+fort交替把军队冲到80+，内政tax供钱，外交arms补军队；民心只用smallrelief维持在25以上。
# 适用：需要快速堆军队应对军事压力的局面
def choose(state):
    clues = state.get("clues", 0)
    chart_used = state.get("chart_used", False)
    army = state.get("army", 35)
    people = state.get("people", 65)
    money = state.get("money", 45)
    coast = state.get("coast", 2)

    # 内政：tax供钱，民心低才smallrelief
    if people < 25:
        internal = "smallrelief" if _nb(state, "internal", "smallrelief") else _fb(state, "internal", ["smallrelief", "tax", "levy"])
    else:
        internal = "tax" if _nb(state, "internal", "tax") else _fb(state, "internal", ["tax", "levy", "audit"])

    # 军事：drill+fort交替冲军队
    if army < 80:
        if coast < 5:
            military = "fort" if _nb(state, "military", "fort") else _fb(state, "military", ["fort", "drill", "stock"])
        else:
            military = "drill" if _nb(state, "military", "drill") else _fb(state, "military", ["drill", "stock", "fleet"])
    else:
        military = "drill" if _nb(state, "military", "drill") else _fb(state, "military", ["drill", "stock"])

    # 外交：arms补军队
    if army < 60:
        diplo_act = "arms" if _nb(state, "diplo", "arms") else _fb(state, "diplo", ["arms", "ottoman", "neighbors"])
    else:
        diplo_act = "arms" if _nb(state, "diplo", "arms") else _fb(state, "diplo", ["arms", "neighbors", "ottoman"])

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
