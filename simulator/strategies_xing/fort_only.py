# FILE: fort_only.py
# 打法名：只修炮台流
# 思路：军事每回合死磕fort直到岸防满5，内政tax+levy供钱保民心，外交neighbors稳外交
# 适用：想要稳扎稳打堆岸防硬抗T17炮击的局面
def choose(state):
    turn = state.get("turn", 1)
    money = state.get("money", 45)
    people = state.get("people", 65)
    coast = state.get("coast", 2)
    army = state.get("army", 35)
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

    # 军事：fort优先，满了改drill
    if coast >= 5:
        military_id = "drill"
    else:
        military_id = "fort"

    # 内政：民心<25才smallrelief，否则tax+levy交替供钱
    if people < 25:
        internal_id = "smallrelief"
    elif turn % 2 == 1:
        internal_id = "tax"
    else:
        internal_id = "levy"

    # 外交：neighbors维持
    diplo_id = "neighbors"

    # 暗礁图：附带检查
    chart = (coast >= 3 and clues >= 2 and not chart_used and army < 100)

    return {"internal": pick("internal", internal_id, ["tax", "audit", "levy"]),
            "military": pick("military", military_id, ["drill", "stock", "fleet"]),
            "diplo": pick("diplo", diplo_id, ["ottoman", "neighbors", "probe"]),
            "chart": chart}
