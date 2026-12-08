# FILE: probe_fearful.py
# 打法名：谈崩恐惧流
# 思路：一次不用probe，外交在ottoman/neighbors/arms间按diplo缺口选，内政levy补diplo
# 适用：担心probe谈崩扣钱、想稳扎稳打补外交的局面
def choose(state):
    clues = state.get("clues", 0)
    chart_used = state.get("chart_used", False)
    turn = state.get("turn", 1)
    money = state.get("money", 45)
    people = state.get("people", 65)
    army = state.get("army", 35)
    diplo = state.get("diplo", 20)
    coast = state.get("coast", 2)

    def pick(category, preferred_id, default_order):
        acts = state.get("actions", {}).get(category, [])
        if not acts:
            return preferred_id
        available = [a for a in acts if not a.get("blocked", False)]
        for a in available:
            if a["id"] == preferred_id:
                return a["id"]
        if available:
            return available[0]["id"]
        for a in acts:
            if a.get("fallback", False):
                return a["id"]
        return acts[0]["id"]

    # 军事：drill为主，army低时stock
    if army < 40:
        military_id = "drill"
    else:
        military_id = "stock"

    # 内政：levy补diplo和钱，people低时smallrelief
    if people < 30:
        internal_id = "smallrelief"
    else:
        internal_id = "levy"

    # 外交：按diplo缺口选，diplo低ottoman，中neighbors，高arms
    if diplo < 35:
        diplo_id = "ottoman"
    elif diplo < 50:
        diplo_id = "neighbors"
    else:
        diplo_id = "arms"

    chart = (coast >= 3 and clues >= 2 and not chart_used and army < 100)

    return {"internal": pick("internal", internal_id, ["levy", "audit", "tax"]),
            "military": pick("military", military_id, ["drill", "stock", "fleet"]),
            "diplo": pick("diplo", diplo_id, ["ottoman", "neighbors", "arms"]),
            "chart": chart}
