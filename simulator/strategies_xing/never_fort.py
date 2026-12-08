# FILE: never_fort.py
# 打法名：从不修炮台流
# 思路：军事永不选fort，drill/fleet/stock轮换堆军队民心，提前对冲T17炮击惩罚
# 适用：愿意接受T17惩罚但靠高军队高民心硬扛的局面
def choose(state):
    clues = state.get("clues", 0)
    chart_used = state.get("chart_used", False)
    coast = state.get("coast", 2)
    turn = state.get("turn", 1)
    people = state.get("people", 65)
    army = state.get("army", 35)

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

    # 军事轮换：drill -> fleet -> stock
    military_cycle = ["drill", "fleet", "stock"]
    military_id = military_cycle[(turn - 1) % 3]

    # 内政：relief和tax平衡，民心低时优先relief
    if people < 40:
        internal_id = "relief"
    elif turn % 2 == 0:
        internal_id = "relief"
    else:
        internal_id = "tax"

    # 外交：不用fort相关，ottoman为主
    diplo_id = "ottoman"

    chart = (coast >= 3 and clues >= 2 and not chart_used and army < 100)

    return {"internal": pick("internal", internal_id, ["tax", "audit", "levy"]),
            "military": pick("military", military_id, ["drill", "stock", "fleet"]),
            "diplo": pick("diplo", diplo_id, ["ottoman", "neighbors", "probe"]),
            "chart": chart}
