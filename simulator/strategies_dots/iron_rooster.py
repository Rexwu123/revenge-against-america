# FILENAME: iron_rooster.py
# 铁公鸡流：内政只靠audit和levy回血，低税率后期才tax；军事只选最便宜stock；外交只选neighbors。
# 适用局面：资源紧张、需要稳健积累的中期阶段。

def _pick(actions, preferred):
    for pid in preferred:
        for a in actions:
            if a["id"] == pid and not a["blocked"]:
                return a["id"]
    for a in actions:
        if not a["blocked"]:
            return a["id"]
    for a in actions:
        if a["fallback"]:
            return a["id"]
    return actions[0]["id"]

def choose(state):
    internal_actions = [a for a in state["actions"]["internal"] if a["id"] not in ("smallrelief", "relief")]
    pref_internal = ["audit", "levy"]
    if state["money"] < 20:
        pref_internal.insert(0, "tax")
    
    military_actions = state["actions"]["military"]
    pref_military = ["stock"]
    
    diplo_actions = state["actions"]["diplo"]
    pref_diplo = ["neighbors"]
    
    chart = state["coast"] >= 3 and state["clues"] >= 2 and not state["chart_used"] and state["army"] < 100
    
    return {
        "internal": _pick(internal_actions, pref_internal),
        "military": _pick(military_actions, pref_military),
        "diplo": _pick(diplo_actions, pref_diplo),
        "chart": chart
    }
