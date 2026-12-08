# FILENAME: no_diplomacy_refusal.py
# 拒绝外交流：专注内政军事，外交只选probe并承受后果
# 适用局面：适合不想在外交上花费资源的局面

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
    int_pref = ["tax"] if turn % 2 == 1 else ["audit"]
    int_id = _pick(state["actions"]["internal"], int_pref)
    mil_id = _pick(state["actions"]["military"], ["drill"])
    dip_id = _pick(state["actions"]["diplo"], ["probe"])
    chart = state["coast"] >= 3 and state["clues"] >= 2 and not state["chart_used"] and state["army"] < 100
    return {"internal": int_id, "military": mil_id, "diplo": dip_id, "chart": chart}
