# FILENAME: army_gatekeeper.py
# 军队守门员流
# 以军事训练和 Stock 为主，内政优先审计以节省开支，外交优先奥斯曼
# 适用于军队规模需要控制、外交关系以奥斯曼为主的局面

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
    actions = state["actions"]
    army = state["army"]
    if army < 50:
        mil_pref = ["drill"]
    elif army > 80:
        mil_pref = ["stock"]
    else:
        mil_pref = ["fleet"]
    military = _pick(actions["military"], mil_pref)
    if army < 50:
        int_pref = ["audit", "tax"]
    else:
        int_pref = ["tax"]
    internal = _pick(actions["internal"], int_pref)
    diplo_pref = ["ottoman"]
    diplo = _pick(actions["diplo"], diplo_pref)
    chart = state["coast"] >= 3 and state["clues"] >= 2 and not state["chart_used"] and army < 100
    return {"internal": internal, "military": military, "diplo": diplo, "chart": chart}
