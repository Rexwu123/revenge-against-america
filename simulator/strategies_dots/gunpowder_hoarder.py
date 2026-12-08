# FILENAME: gunpowder_hoarder.py
# 火药囤积狂流
# 军事必stock细水长流，内政relief为主，外交ottoman为主，满足条件用chart

def _pick(actions, preferred):
    for pid in preferred:
        for a in actions:
            if a["id"] == pid and not a["blocked"]:
                return pid
    for a in actions:
        if not a["blocked"]:
            return a["id"]
    for a in actions:
        if a["fallback"]:
            return a["id"]
    return actions[0]["id"] if actions else None

def choose(state):
    internal_preferred = ["relief", "tax", "smallrelief", "audit", "levy"]
    military_preferred = ["stock"]
    diplo_preferred = ["ottoman", "neighbors", "probe", "arms"]
    
    internal_id = _pick(state["actions"]["internal"], internal_preferred)
    military_id = _pick(state["actions"]["military"], military_preferred)
    diplo_id = _pick(state["actions"]["diplo"], diplo_preferred)
    
    chart = (state["coast"] >= 3 and state["clues"] >= 2 
             and not state["chart_used"] and state["army"] < 100)
    
    return {
        "internal": internal_id,
        "military": military_id,
        "diplo": diplo_id,
        "chart": chart
    }
