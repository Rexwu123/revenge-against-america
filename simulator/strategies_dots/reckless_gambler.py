# FILENAME: reckless_gambler.py
# 孤注一掷流：前期无视民心爆兵探索，后期注意民心，条件满足时使用海图。
# 适用于需要快速军事扩张和探索的局面。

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
    people = state["people"]
    if turn <= 5:
        internal_pref = ["tax"]
    else:
        internal_pref = ["relief", "tax"] if people < 35 else ["tax"]
    internal = _pick(state["actions"]["internal"], internal_pref)
    military = _pick(state["actions"]["military"], ["drill"])
    diplo = _pick(state["actions"]["diplo"], ["probe"])
    chart = state["coast"] >= 3 and state["clues"] >= 2 and not state["chart_used"] and state["army"] < 100
    return {"internal": internal, "military": military, "diplo": diplo, "chart": chart}
