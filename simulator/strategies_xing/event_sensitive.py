# FILE: event_sensitive.py
# 打法名：事件敏感流
# 思路：根据回合数动态调整，T17前必堆coast到3，T5前保民心，T17后转贪心冲分
# 适用：熟悉事件节奏、想精确应对各回合事件惩罚的局面
def choose(state):
    turn = state.get("turn", 1)
    money = state.get("money", 45)
    people = state.get("people", 65)
    army = state.get("army", 35)
    coast = state.get("coast", 2)
    diplo = state.get("diplo", 20)
    clues = state.get("clues", 0)
    chart_used = state.get("chart_used", False)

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

    # 军事：T<=12或T13-16且coast<3时fort优先，否则drill
    if turn <= 12:
        military_id = "fort"
    elif turn <= 16:
        if coast < 3:
            military_id = "fort"
        else:
            military_id = "drill"
    else:
        # T17后贪心冲分
        if army < 60:
            military_id = "drill"
        else:
            military_id = "stock"

    # 内政：T5前保民心(<50提前relief)，之后tax供钱，T17后冲分
    if turn <= 5:
        if people < 50:
            internal_id = "relief"
        else:
            internal_id = "smallrelief"
    elif turn <= 13:
        if money < 10:
            internal_id = "tax"
        elif people < 40:
            internal_id = "smallrelief"
        else:
            internal_id = "tax"
    else:
        # T17后贪心
        if people < 35:
            internal_id = "relief"
        else:
            internal_id = "tax"

    # 外交：前期neighbors稳民心，T13后按diplo缺口选
    if turn <= 12:
        diplo_id = "neighbors"
    elif diplo < 40:
        diplo_id = "ottoman"
    else:
        diplo_id = "arms"

    chart = (coast >= 3 and clues >= 2 and not chart_used and army < 100)

    return {"internal": pick("internal", internal_id, ["tax", "audit", "levy"]),
            "military": pick("military", military_id, ["drill", "stock", "fleet"]),
            "diplo": pick("diplo", diplo_id, ["ottoman", "neighbors", "probe"]),
            "chart": chart}
