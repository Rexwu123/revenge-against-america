# FILE: conservative_fort.py
# 打法名：保守流
# 思路：优先存钱保民心，金钱紧张时只选赚钱内政，民心过低才赈济，军事选便宜保值项，岸防到3即停，外交只用neighbors维持。
# 适用：稳健经营、确保不触发失败线的保守局面。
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

    # 内政：金钱<25时只选audit/levy/tax中赚钱的；民心<45时优先smallrelief/relief
    if money < 25:
        internal = pick("internal", ["audit", "levy", "tax"], "audit")
    elif people < 45:
        internal = pick("internal", ["smallrelief", "relief", "audit"], "audit")
    else:
        internal = pick("internal", ["audit", "levy", "tax"], "audit")

    # 军事：优先stock/fleet等便宜保值项，岸防到3即停
    if coast >= 3:
        military = pick("military", ["stock", "fleet", "drill"], "stock")
    else:
        military = pick("military", ["stock", "fleet", "fort"], "stock")

    # 外交：只用neighbors维持
    diplo = pick("diplo", ["neighbors", "ottoman"], "neighbors")

    chart = (coast >= 3 and clues >= 2 and not chart_used and army < 100)
    return {"internal": internal, "military": military, "diplo": diplo, "chart": chart}
