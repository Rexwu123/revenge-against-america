# FILE: gambler_allin.py
# 打法名：赌徒流
# 思路：前期all-in岸防赌暗礁图和炮击，前6回合军事必选fort直到岸防>=4，内政tax+levy供钱，民心掉到30也不赈济。
# 适用：高风险高回报、赌固定事件和暗礁图翻盘的局面。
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

    # 内政：tax+levy供钱，哪怕民心掉到30左右也不赈济
    internal = pick("internal", ["tax", "levy", "audit"], "tax")

    # 军事：前6回合军事必选fort直到岸防>=4
    if turn <= 6 and coast < 4:
        military = pick("military", ["fort", "stock", "fleet"], "fort")
    elif coast < 4:
        military = pick("military", ["fort", "stock", "fleet"], "fort")
    else:
        military = pick("military", ["stock", "fleet", "drill"], "stock")

    # 外交：赌徒流前期不用外交，后期补diplo
    if turn <= 6:
        diplo = pick("diplo", ["neighbors", "ottoman"], "neighbors")
    else:
        diplo = pick("diplo", ["neighbors", "ottoman"], "neighbors")

    chart = (coast >= 3 and clues >= 2 and not chart_used and army < 100)
    return {"internal": internal, "military": military, "diplo": diplo, "chart": chart}
