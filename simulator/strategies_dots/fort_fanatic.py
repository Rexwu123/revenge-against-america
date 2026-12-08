# FILENAME: fort_fanatic.py
# 炮台迷信流
# 优先升海岸至5级，军事必修fort，内政tax+levy，5级后转drill，外交只选neighbors。
# 适用于前期海岸发育、后期转型的局势。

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
    chart = state["coast"] >= 3 and state["clues"] >= 2 and not state["chart_used"] and state["army"] < 100
    internal_pref = ["tax", "levy"] if state["coast"] < 5 else ["tax", "levy", "audit"]
    military_pref = ["fort"] if state["coast"] < 5 else ["drill"]
    diplo_pref = ["neighbors"]
    
    return {
        "internal": _pick(state["actions"]["internal"], internal_pref),
        "military": _pick(state["actions"]["military"], military_pref),
        "diplo": _pick(state["actions"]["diplo"], diplo_pref),
        "chart": chart
    }
