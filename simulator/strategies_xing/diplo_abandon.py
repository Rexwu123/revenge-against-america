# FILE: diplo_abandon.py
# 打法名：外交放弃流
# 思路：外交全程只用最便宜的probe试探议价，省下的钱全投军事drill/fort和内政tax循环。
# 适用：外交分已够用、想集中资源堆金钱和军队的局面。

def choose(state):
    turn = state.get("turn", 1)
    money = state.get("money", 45)
    people = state.get("people", 65)
    army = state.get("army", 35)
    diplo = state.get("diplo", 20)
    coast = state.get("coast", 2)
    clues = state.get("clues", 0)
    chart_used = state.get("chart_used", False)

    def get_acts(cat):
        acts = state.get("actions", {}).get(cat, [])
        if acts:
            return acts
        defaults = {
            "internal": ["tax", "smallrelief", "relief", "audit", "levy"],
            "military": ["fort", "drill", "fleet", "stock"],
            "diplo": ["ottoman", "neighbors", "probe", "arms"],
        }
        return [{"id": aid, "fx": {}, "blocked": False, "fallback": False} for aid in defaults.get(cat, [])]

    def first_unblocked(cat, prefer=None):
        acts = get_acts(cat)
        if prefer:
            for aid in prefer:
                for a in acts:
                    if a["id"] == aid and not a.get("blocked", False):
                        return aid
        for a in acts:
            if not a.get("blocked", False):
                return a["id"]
        for a in acts:
            if a.get("fallback", False):
                return a["id"]
        return prefer[0] if prefer else acts[0]["id"]

    # Diplo: always probe (cheapest)
    diplo_action = first_unblocked("diplo", ["probe"])

    # Internal: tax cycle for money, fallback to audit/levy
    if turn <= 7:
        internal = first_unblocked("internal", ["tax", "audit", "levy"])
    else:
        internal = first_unblocked("internal", ["audit", "levy", "tax"])

    # Military: drill/fort heavy investment
    if coast < 5 and money >= 8:
        military = first_unblocked("military", ["fort", "drill"])
    elif money >= 5:
        military = first_unblocked("military", ["drill", "stock"])
    else:
        military = first_unblocked("military", ["stock"])

    chart = (coast >= 3 and clues >= 2 and not chart_used and army < 100)

    return {
        "internal": internal,
        "military": military,
        "diplo": diplo_action,
        "chart": chart,
    }
