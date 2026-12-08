# FILENAME: eve_of_17.py
# 打法名：第17回合前夜流
# 一句话思路：T1-16冲coast，T17吃炮击奖励，之后只选最便宜行动苟到结束。
# 适用局面：前期发展，目标T17炮击。

def _pick(actions, preferred):
    for p in preferred:
        for a in actions:
            if a["id"] == p and not a["blocked"]:
                return a["id"]
    for a in actions:
        if not a["blocked"]:
            return a["id"]
    for a in actions:
        if a["fallback"]:
            return a["id"]
    return actions[0]["id"]

def choose(state):
    t = state["turn"]
    acts = state["actions"]
    
    chart = (state["coast"] >= 3 and state["clues"] >= 2 
             and not state["chart_used"] and state["army"] < 100)
    
    if t <= 16:
        internal_pref = ["tax", "levy"]
        military_pref = ["fort"]
        diplo_pref = ["ottoman", "neighbors", "probe", "arms"]
    elif t == 17:
        internal_pref = ["relief"]
        military_pref = ["drill"]
        diplo_pref = ["ottoman"]
    else:
        internal_pref = ["audit"]
        military_pref = ["stock"]
        diplo_pref = ["probe"]
    
    return {
        "internal": _pick(acts["internal"], internal_pref),
        "military": _pick(acts["military"], military_pref),
        "diplo": _pick(acts["diplo"], diplo_pref),
        "chart": chart
    }
