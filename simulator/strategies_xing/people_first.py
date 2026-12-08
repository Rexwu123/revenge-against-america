# FILE: people_first.py
# 打法名：民心优先流
# 思路：赈济为主，民心<70就选relief，50-70选smallrelief，民心>=70才考虑tax；军事优先fleet/stock（加民心），外交优先neighbors。
# 适用：民心脆弱、需要以赈济稳民心的局面。
def choose(state):
    turn = state.get("turn", 1)
    money = state.get("money", 45)
    people = state.get("people", 65)
    army = state.get("army", 35)
    coast = state.get("coast", 2)
    clues = state.get("clues", 0)
    chart_used = state.get("chart_used", False)
    actions = state.get("actions", {})

    def pick(category, prefer_ids, fallback_id):
        pool = actions.get(category, [])
        if not pool:
            return fallback_id
        blocked = [a for a in pool if a.get("blocked", False)]
        available = [a for a in pool if not a.get("blocked", False)]
        if not available:
            for a in blocked:
                if a.get("fallback", False):
                    return a["id"]
            return blocked[0]["id"]
        for pid in prefer_ids:
            for a in available:
                if a["id"] == pid:
                    return a["id"]
        return available[0]["id"]

    # 内政：民心<70就选relief，50-70选smallrelief，民心>=70才考虑tax
    if people < 50:
        internal = pick("internal", ["relief", "smallrelief", "audit"], "relief")
    elif people < 70:
        internal = pick("internal", ["smallrelief", "relief", "audit"], "smallrelief")
    else:
        internal = pick("internal", ["tax", "levy", "audit"], "tax")

    # 军事：优先fleet/stock（加民心）
    military = pick("military", ["fleet", "stock", "drill"], "fleet")

    # 外交：优先neighbors
    diplo = pick("diplo", ["neighbors", "ottoman", "probe"], "neighbors")

    chart = (coast >= 3 and clues >= 2 and not chart_used and army < 100)
    return {"internal": internal, "military": military, "diplo": diplo, "chart": chart}
