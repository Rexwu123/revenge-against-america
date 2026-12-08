# FILENAME: doomsday_party.py
# 末日狂欢流：15回合前保守攒钱攒民心，15回合后疯狂花钱提升实力。
# 适用于：前中期发展，后期决战。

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
    if turn < 15:
        int_pref, mil_pref, dip_pref = ["audit"], ["stock"], ["neighbors"]
    else:
        int_pref, mil_pref, dip_pref = ["relief"], ["drill"], ["ottoman"]
    
    internal = _pick(state["actions"]["internal"], int_pref)
    military = _pick(state["actions"]["military"], mil_pref)
    diplo = _pick(state["actions"]["diplo"], dip_pref)
    chart = state["coast"] >= 3 and state["clues"] >= 2 and not state["chart_used"] and state["army"] < 100
    return {"internal": internal, "military": military, "diplo": diplo, "chart": chart}
