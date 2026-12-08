# FILE: fort_specialist.py
# 打法名：岸防专精流
# 思路：尽早修满岸防，军事前5回合无条件fort直到coast>=5，内政tax+levy供钱，民心<30才赈济一次；外交ottoman补diplo。
# 适用：专注岸防建设、赌T17炮击事件翻盘的局面。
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

    # 内政：tax+levy供钱，民心<30才赈济一次
    if people < 30:
        internal = pick("internal", ["relief", "smallrelief", "tax"], "tax")
    else:
        internal = pick("internal", ["tax", "levy", "audit"], "tax")

    # 军事：前5回合无条件fort直到coast>=5
    if turn <= 5 and coast < 5:
        military = pick("military", ["fort", "stock", "fleet"], "fort")
    elif coast < 5:
        military = pick("military", ["fort", "stock", "fleet"], "fort")
    else:
        military = pick("military", ["stock", "fleet", "drill"], "stock")

    # 外交：ottoman补diplo
    diplo = pick("diplo", ["ottoman", "neighbors", "probe"], "ottoman")

    chart = (coast >= 3 and clues >= 2 and not chart_used and army < 100)
    return {"internal": internal, "military": military, "diplo": diplo, "chart": chart}
