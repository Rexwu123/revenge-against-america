# FILENAME: chart_only.py
# 只打暗礁图流：优先提升海岸和线索，条件满足立即打图，其余选择最节省行动。
# 适用于需要快速解锁暗礁图且资源紧张的局面。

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
    if state["coast"] < 3:
        military_choice = "fort"
    else:
        military_choice = "stock"
    
    chart_flag = (state["coast"] >= 3 and state["clues"] >= 2 
                  and not state["chart_used"] and state["army"] < 100)
    
    internal_choice = _pick(state["actions"]["internal"], ["audit"])
    military_choice = _pick(state["actions"]["military"], [military_choice])
    diplo_choice = _pick(state["actions"]["diplo"], ["probe"])
    
    return {
        "internal": internal_choice,
        "military": military_choice,
        "diplo": diplo_choice,
        "chart": chart_flag
    }
