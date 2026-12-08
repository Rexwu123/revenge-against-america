# FILENAME: feast_famine.py
# 饥荒循环流：奇数回合花钱强化，偶数回合回血发展，民心低时连续救济。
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
    return actions[0]["id"]

def choose(state):
    turn = state["turn"]
    people = state["people"]
    acts = state["actions"]
    
    if people < 25:
        internal_pref = ["relief"]
        military_pref = ["drill"]
        diplo_pref = ["ottoman"]
    else:
        if turn % 2 == 1:
            internal_pref = ["relief"]
            military_pref = ["drill"]
            diplo_pref = ["ottoman"]
        else:
            internal_pref = ["tax"]
            military_pref = ["stock"]
            diplo_pref = ["probe"]
    
    internal_id = _pick(acts["internal"], internal_pref)
    military_id = _pick(acts["military"], military_pref)
    diplo_id = _pick(acts["diplo"], diplo_pref)
    
    chart = state["coast"] >= 3 and state["clues"] >= 2 and not state["chart_used"] and state["army"] < 100
    
    return {"internal": internal_id, "military": military_id, "diplo": diplo_id, "chart": chart}
