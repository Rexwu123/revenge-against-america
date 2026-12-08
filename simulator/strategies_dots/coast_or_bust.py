# FILENAME: coast_or_bust.py
# 岸防赌命流：前期狂堆海岸度赌炮击奖励，后期转民生训练抢分
# 适用局面：前期安全、需要爆发的对局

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
    if turn <= 12:
        int_pref = ["tax"]
        mil_pref = ["fort"]
    else:
        int_pref = ["relief"]
        mil_pref = ["drill"]
    
    diplo_pref = ["probe", "neighbors", "ottoman", "arms"]
    
    internal = _pick(state["actions"]["internal"], int_pref)
    military = _pick(state["actions"]["military"], mil_pref)
    diplo = _pick(state["actions"]["diplo"], diplo_pref)
    
    chart = (state["coast"] >= 3 and state["clues"] >= 2 
             and not state["chart_used"] and state["army"] < 100)
    
    return {"internal": internal, "military": military, "diplo": diplo, "chart": chart}
