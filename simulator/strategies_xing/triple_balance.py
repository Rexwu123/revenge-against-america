# FILE: triple_balance.py
# 打法名：三维均衡守线流
# 思路：三维均衡守线；每回合先算 money/people/army/diplo 四项，优先补最低的那一项对应的行动，其次补第二低的；四项都>=40时选性价比最高的行动；全程不让任一项低于25。
# 适用：追求四项均衡、不让任何指标崩盘的全能型局面
def choose(state):
    money = state.get("money", 45)
    people = state.get("people", 65)
    army = state.get("army", 35)
    diplo = state.get("diplo", 20)
    coast = state.get("coast", 2)

    vals = {"money": money, "people": people, "army": army, "diplo": diplo}
    sorted_vals = sorted(vals.items(), key=lambda x: x[1])
    lowest_key, lowest_val = sorted_vals[0]
    second_key, second_val = sorted_vals[1]

    internal = _fb(state, "internal", ["audit", "tax", "levy"])
    military = _fb(state, "military", ["stock", "drill", "fleet"])
    diplo_act = _fb(state, "diplo", ["neighbors", "ottoman", "probe"])

    # 优先补最低
    if lowest_key == "money":
        internal = "levy" if _nb(state, "internal", "levy") else _fb(state, "internal", ["levy", "tax", "audit"])
    elif lowest_key == "people":
        if money >= 10:
            internal = "relief" if _nb(state, "internal", "relief") else _fb(state, "internal", ["relief", "smallrelief", "tax"])
        else:
            internal = "smallrelief" if _nb(state, "internal", "smallrelief") else _fb(state, "internal", ["smallrelief", "audit", "tax"])
    elif lowest_key == "army":
        military = "drill" if _nb(state, "military", "drill") else _fb(state, "military", ["drill", "stock", "fleet"])
    else:
        diplo_act = "ottoman" if _nb(state, "diplo", "ottoman") else _fb(state, "diplo", ["ottoman", "neighbors", "probe"])

    # 其次补第二低（不同类别才补）
    if second_key != lowest_key:
        if second_key == "money":
            if internal == "audit":
                internal = "levy" if _nb(state, "internal", "levy") else _fb(state, "internal", ["levy", "tax", "audit"])
        elif second_key == "people":
            if internal == "audit":
                if money >= 10:
                    internal = "smallrelief" if _nb(state, "internal", "smallrelief") else _fb(state, "internal", ["smallrelief", "relief", "tax"])
                else:
                    internal = "audit" if _nb(state, "internal", "audit") else _fb(state, "internal", ["audit", "tax", "levy"])
        elif second_key == "army":
            if military == "stock":
                military = "drill" if _nb(state, "military", "drill") else _fb(state, "military", ["drill", "stock", "fleet"])
        elif second_key == "diplo":
            if diplo_act == "neighbors":
                diplo_act = "ottoman" if _nb(state, "diplo", "ottoman") else _fb(state, "diplo", ["ottoman", "neighbors", "probe"])

    # 四项都>=40时选性价比最高的
    if money >= 40 and people >= 40 and army >= 40 and diplo >= 40:
        internal = "audit" if _nb(state, "internal", "audit") else _fb(state, "internal", ["audit", "tax", "levy"])
        military = "stock" if _nb(state, "military", "stock") else _fb(state, "military", ["stock", "fleet", "drill"])
        diplo_act = "neighbors" if _nb(state, "diplo", "neighbors") else _fb(state, "diplo", ["neighbors", "ottoman", "probe"])

    # 硬守线：任何项<25强制补
    if people < 25 and money >= 10:
        internal = "relief" if _nb(state, "internal", "relief") else _fb(state, "internal", ["relief", "smallrelief", "tax"])
    if army < 25:
        military = "drill" if _nb(state, "military", "drill") else _fb(state, "military", ["drill", "stock", "fleet"])
    if diplo < 15:
        diplo_act = "ottoman" if _nb(state, "diplo", "ottoman") else _fb(state, "diplo", ["ottoman", "neighbors", "probe"])

    chart = (coast >= 3 and state.get("clues", 0) >= 2 and not state.get("chart_used", False) and army < 100)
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
