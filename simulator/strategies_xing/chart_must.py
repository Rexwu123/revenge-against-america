# FILE: chart_must.py
# 打法名：暗礁图必打流
# 思路：一切为暗礁图服务，T8前堆coast到3，线索>=2且coast>=3立即chart
# 适用：追求暗礁图军队+2收益、愿意为岸防投入资源的局面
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

    # 判断是否已满足暗礁图条件
    chart_ready = (coast >= 3 and clues >= 2 and not chart_used and army < 100)

    # 军事：fort优先堆coast，满了转drill
    if coast >= 5:
        military_id = "drill"
    else:
        military_id = "fort"

    # 内政：保钱保民心，people低时relief
    if people < 35:
        internal_id = "relief"
    elif money < 10:
        internal_id = "tax"
    else:
        internal_id = "audit"

    # 外交：neighbors稳民心外交
    diplo_id = "neighbors"

    chart = chart_ready

    return {"internal": pick("internal", internal_id, ["tax", "audit", "levy"]),
            "military": pick("military", military_id, ["drill", "stock", "fleet"]),
            "diplo": pick("diplo", diplo_id, ["ottoman", "neighbors", "probe"]),
            "chart": chart}
