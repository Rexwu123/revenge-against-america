# FILENAME: tax_then_repent.py
# 先税后赎流：前期疯狂征税积累财富，后期用金钱赎罪恢复民心，军事专注训练，外交维持邻国关系。
# 适用于需要快速积累资源并稳定后期发展的局面。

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
    people = state["people"]
    actions = state["actions"]
    
    if turn <= 7:
        internal_pref = ["tax"]
    else:
        internal_pref = ["relief", "tax"] if people < 60 else ["tax", "relief"]
    
    military_pref = ["drill"]
    diplo_pref = ["neighbors"]
    
    chart = state["coast"] >= 3 and state["clues"] >= 2 and not state["chart_used"] and state["army"] < 100
    
    return {
        "internal": _pick(actions["internal"], internal_pref),
        "military": _pick(actions["military"], military_pref),
        "diplo": _pick(actions["diplo"], diplo_pref),
        "chart": chart
    }
