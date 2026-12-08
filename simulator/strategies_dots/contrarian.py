# FILENAME: contrarian.py
# 反其道而行流：平时选最差收益行动，危急时选最高收益保命。
# 适用局面：优势时冒险扩大战果，劣势时紧急止损。

def _pick(actions, preferred):
    for pid in preferred:
        for a in actions:
            if a["id"] == pid and not a["blocked"]:
                return pid
    for a in actions:
        if not a["blocked"]:
            return a["id"]
    for a in actions:
        if a.get("fallback"):
            return a["id"]
    return actions[0]["id"] if actions else None

def choose(state):
    chart = state["coast"] >= 3 and state["clues"] >= 2 and not state["chart_used"] and state["army"] < 100
    desperate = state["people"] < 20 or state["money"] < 5
    
    def get_preferred(actions, reverse=False):
        valid = [a for a in actions if not a["blocked"]]
        valid.sort(key=lambda a: sum(a["fx"].values()), reverse=reverse)
        return [a["id"] for a in valid]
    
    internal_actions = state["actions"]["internal"]
    military_actions = state["actions"]["military"]
    diplo_actions = state["actions"]["diplo"]
    
    internal_pref = get_preferred(internal_actions, desperate)
    military_pref = get_preferred(military_actions, desperate)
    diplo_pref = get_preferred(diplo_actions, desperate)
    
    return {
        "internal": _pick(internal_actions, internal_pref),
        "military": _pick(military_actions, military_pref),
        "diplo": _pick(diplo_actions, diplo_pref),
        "chart": chart
    }
