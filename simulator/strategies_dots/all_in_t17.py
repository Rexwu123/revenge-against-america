# FILENAME: all_in_t17.py
# T17决战流
# 前期积累，T17爆发，后续花光
# 适用于发育良好的局面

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
    turn = state["turn"]
    if turn <= 16:
        ip, mp, dp = ["audit"], ["stock"], ["probe"]
    elif turn == 17:
        ip, mp, dp = ["relief"], ["drill"], ["ottoman"]
    else:
        ip, mp, dp = ["relief"], ["drill"], ["ottoman"]
    internal = _pick(state["actions"]["internal"], ip)
    military = _pick(state["actions"]["military"], mp)
    diplo = _pick(state["actions"]["diplo"], dp)
    chart = state["coast"] >= 3 and state["clues"] >= 2 and not state["chart_used"] and state["army"] < 100
    return {"internal": internal, "military": military, "diplo": diplo, "chart": chart}
