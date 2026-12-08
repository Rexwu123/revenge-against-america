# FILE: military_abandon.py
# 打法名：军事放弃流
# 思路：军事只用stock囤积火药粮草；内政tax+relief保钱保民心，外交ottoman+neighbors拉满，靠外交和民心冲结算分。
# 适用：外交和民心已有基础、想放弃军事投入换取高外交分的局面。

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

    # Military: only stock
    military = first_unblocked("military", ["stock"])

    # Internal: tax for money, relief for people
    if people < 50:
        internal = first_unblocked("internal", ["relief", "tax", "smallrelief"])
    else:
        internal = first_unblocked("internal", ["tax", "audit", "levy"])

    # Diplo: ottoman + neighbors to max out
    if diplo < 40:
        diplo_action = first_unblocked("diplo", ["ottoman", "neighbors"])
    else:
        diplo_action = first_unblocked("diplo", ["neighbors", "ottoman"])

    chart = (coast >= 3 and clues >= 2 and not chart_used and army < 100)

    return {
        "internal": internal,
        "military": military,
        "diplo": diplo_action,
        "chart": chart,
    }
