# FILE: probe_fearless.py
# 打法名：谈崩不怕流
# 思路：外交每回合必点probe试探议价，省下的钱投fort+drill堆军，内政tax供钱
# 适用：对probe谈崩风险无感、想靠频繁试探快速涨外交的局面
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

    # 军事：fort优先堆coast，满了drill
    if coast >= 5:
        military_id = "drill"
    else:
        military_id = "fort"

    # 内政：tax供钱为主，people极低时smallrelief
    if people < 20:
        internal_id = "smallrelief"
    else:
        internal_id = "tax"

    # 外交：永远probe
    diplo_id = "probe"

    chart = (coast >= 3 and clues >= 2 and not chart_used and army < 100)

    return {"internal": pick("internal", internal_id, ["tax", "audit", "levy"]),
            "military": pick("military", military_id, ["drill", "stock", "fleet"]),
            "diplo": pick("diplo", diplo_id, ["ottoman", "neighbors", "probe"]),
            "chart": chart}
