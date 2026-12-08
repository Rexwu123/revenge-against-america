# FILENAME: reverse_tax.py
# 反向关税流：前期高税率避税用audit+levy，后期低税率每回合必tax；军事先stock后drill；外交先probe后ottoman。
# 适用于税率波动大、需要积累人口与军队的中后期局面。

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
    turn = state["turn"]
    actions = state["actions"]
    
    if turn <= 12:
        internal_pref = ["audit", "levy"]
        military_pref = ["stock"]
        diplo_pref = ["probe"]
    else:
        internal_pref = ["tax"]
        military_pref = ["drill"]
        diplo_pref = ["ottoman"]
    
    internal = _pick(actions["internal"], internal_pref)
    military = _pick(actions["military"], military_pref)
    diplo = _pick(actions["diplo"], diplo_pref)
    
    chart = state["coast"] >= 3 and state["clues"] >= 2 and not state["chart_used"] and state["army"] < 100
    
    return {"internal": internal, "military": military, "diplo": diplo, "chart": chart}
