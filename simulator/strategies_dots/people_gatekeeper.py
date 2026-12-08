# FILENAME: people_gatekeeper.py
# 民心守门员流：通过内政调节民心，军事训练和外交结盟来稳定发展
# 适合前期发展，民心较低时使用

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
    p = state["people"]
    if p < 40:
        int_pref = ["relief"]
        mil_pref = ["fleet"]
    elif p > 60:
        int_pref = ["tax"]
        mil_pref = ["drill"]
    else:
        int_pref = ["smallrelief"]
        mil_pref = ["drill"]
    
    dip_pref = ["neighbors"]
    
    internal = _pick(state["actions"]["internal"], int_pref)
    military = _pick(state["actions"]["military"], mil_pref)
    diplo = _pick(state["actions"]["diplo"], dip_pref)
    
    chart = (state["coast"] >= 3 and state["clues"] >= 2 
             and not state["chart_used"] and state["army"] < 100)
    
    return {"internal": internal, "military": military, "diplo": diplo, "chart": chart}
