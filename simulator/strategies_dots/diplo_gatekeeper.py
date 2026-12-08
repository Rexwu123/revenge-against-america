# FILENAME: diplo_gatekeeper.py
# 打法名：外交守门员流
# 一句话思路：通过外交手段控制局势，内政优先征兵，军事优先训练，外交根据数值灵活调整。
# 适用局面：适合外交值在40-70之间，需要平衡内外政的中后期局面。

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
    d = state["diplo"]
    if d < 40:
        diplo_pref = ["neighbors"]
    elif d > 70:
        diplo_pref = ["probe"]
    else:
        diplo_pref = ["ottoman"]
    
    internal_pref = ["levy"]
    military_pref = ["drill"]
    
    chart = state["coast"] >= 3 and state["clues"] >= 2 and not state["chart_used"] and state["army"] < 100
    
    return {
        "internal": _pick(state["actions"]["internal"], internal_pref),
        "military": _pick(state["actions"]["military"], military_pref),
        "diplo": _pick(state["actions"]["diplo"], diplo_pref),
        "chart": chart
    }
