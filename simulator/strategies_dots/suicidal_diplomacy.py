# FILENAME: suicidal_diplomacy.py
# 自杀式外交流
# 外交强冲奥斯曼，内政税+征税，军事只选储备，外交80后改探查
# 适用于需要快速提升外交点数且愿意承担风险的局面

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
    s = state
    chart = s["coast"] >= 3 and s["clues"] >= 2 and not s["chart_used"] and s["army"] < 100
    
    internal = _pick(s["actions"]["internal"], ["tax", "levy"])
    military = _pick(s["actions"]["military"], ["stock"])
    diplo = _pick(s["actions"]["diplo"], ["probe"] if s["diplo"] >= 80 else ["ottoman"])
    
    return {"internal": internal, "military": military, "diplo": diplo, "chart": chart}
