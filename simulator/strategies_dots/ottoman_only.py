# FILENAME: ottoman_only.py
# 只抱奥斯曼大腿流：外交只选ottoman，内政tax+levy双管齐下，军事只stock绝不修fort。
# 适用局面：与奥斯曼关系良好，需快速积累资源支撑外交。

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
    # Chart condition
    chart = state["coast"] >= 3 and state["clues"] >= 2 and not state["chart_used"] and state["army"] < 100
    
    # Internal: prefer tax and levy
    internal_actions = state["actions"]["internal"]
    internal_preferred = ["tax", "levy"]
    internal_id = _pick(internal_actions, internal_preferred)
    
    # Military: only stock, never fort
    military_actions = state["actions"]["military"]
    military_preferred = ["stock"]
    military_id = _pick(military_actions, military_preferred)
    
    # Diplomacy: only ottoman, fallback to neighbors
    diplo_actions = state["actions"]["diplo"]
    diplo_preferred = ["ottoman"]
    diplo_id = _pick(diplo_actions, diplo_preferred)
    
    return {
        "internal": internal_id,
        "military": military_id,
        "diplo": diplo_id,
        "chart": chart
    }
