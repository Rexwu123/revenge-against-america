# FILE: coast_guard_economy.py
# 打法名：岸防经济流
# 思路：岸防与经济并重；coast<3时fort，coast>=3后内政audit/tax攒钱、军事fleet赚钱效用，外交ottoman；民心<40才赈济。
# 适用：需要兼顾岸防与财政的稳定局面，适合开局与中期
def choose(state):
    t = state.get("turn", 1)
    money = state.get("money", 45)
    people = state.get("people", 65)
    army = state.get("army", 35)
    diplo = state.get("diplo", 20)
    coast = state.get("coast", 2)
    clues = state.get("clues", 0)
    chart_used = state.get("chart_used", False)

    # --- 内政 ---
    if coast < 3:
        # 内政供钱修炮台：tax/levy 赚钱（fort 是军事行动，不能当内政选）
        internal = "tax" if _not_blocked(state, "internal", "tax") else _first_available(state, "internal", ["tax", "levy", "audit"])
    elif people < 40:
        internal = "relief" if _not_blocked(state, "internal", "relief") else _first_available(state, "internal", ["relief", "audit", "tax"])
    else:
        if money < 30:
            internal = "levy" if _not_blocked(state, "internal", "levy") else _first_available(state, "internal", ["levy", "audit", "tax"])
        else:
            internal = "audit" if _not_blocked(state, "internal", "audit") else _first_available(state, "internal", ["audit", "tax", "levy"])

    # --- 军事 ---
    if coast < 3:
        military = "fort" if _not_blocked(state, "military", "fort") else _first_available(state, "military", ["fort", "drill", "fleet"])
    else:
        military = "fleet" if _not_blocked(state, "military", "fleet") else _first_available(state, "military", ["fleet", "stock", "drill"])

    # --- 外交 ---
    if diplo < 30:
        diplo_act = "ottoman" if _not_blocked(state, "diplo", "ottoman") else _first_available(state, "diplo", ["ottoman", "neighbors", "probe"])
    else:
        diplo_act = "neighbors" if _not_blocked(state, "diplo", "neighbors") else _first_available(state, "diplo", ["neighbors", "ottoman", "probe"])

    chart = (coast >= 3 and clues >= 2 and not chart_used and army < 100)

    return {"internal": internal, "military": military, "diplo": diplo_act, "chart": chart}


def _not_blocked(state, cat, aid):
    acts = state.get("actions", {}).get(cat, [])
    for a in acts:
        if a.get("id") == aid:
            return not a.get("blocked", False)
    return True


def _first_available(state, cat, ids):
    acts = state.get("actions", {}).get(cat, [])
    act_map = {a.get("id"): a for a in acts}
    for aid in ids:
        a = act_map.get(aid)
        if a is None or not a.get("blocked", False):
            return aid
    # fallback
    for a in acts:
        if a.get("fallback", False):
            return a.get("id")
    return ids[0]
