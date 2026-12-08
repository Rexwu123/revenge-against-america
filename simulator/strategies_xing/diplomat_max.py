# FILE: diplomat_max.py
# 打法名：外交流
# 思路：外交拉满，优先ottoman其次neighbors；内政用levy/tax赚钱供外交；军事只用最便宜的stock保底。
# 适用：外交优势明显、以外交手段化解冲突的局面。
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

    # 内政：用levy/tax赚钱供外交
    internal = pick("internal", ["levy", "tax", "audit"], "levy")

    # 军事：只用最便宜的stock保底
    military = pick("military", ["stock", "fleet", "drill"], "stock")

    # 外交：优先ottoman，其次neighbors
    diplo = pick("diplo", ["ottoman", "neighbors", "probe"], "ottoman")

    chart = (coast >= 3 and clues >= 2 and not chart_used and army < 100)
    return {"internal": internal, "military": military, "diplo": diplo, "chart": chart}
