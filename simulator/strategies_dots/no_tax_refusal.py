# FILENAME: no_tax_refusal.py
# 打法名：拒绝关税流
# 一句话思路：全程不选税，靠审计和征兵维持，军事优先舰队，外交优先邻国。
# 适用局面：适合拥有较多海岸和线索的中后期局面。

def _pick(actions, preferred):
    for pid in preferred:
        for a in actions:
            if a["id"] == pid and not a["blocked"]:
                return a["id"]
    for a in actions:
        if not a["blocked"]:
            return a["id"]
    for a in actions:
        if a.get("fallback"):
            return a["id"]
    return actions[0]["id"] if actions else None

def choose(state):
    if state["money"] < 10:
        int_pref = ["levy", "audit", "smallrelief", "relief"]
    else:
        int_pref = ["audit", "levy", "smallrelief", "relief"]
    internal = _pick(state["actions"]["internal"], int_pref)
    military = _pick(state["actions"]["military"], ["fleet", "stock", "drill", "fort"])
    diplo = _pick(state["actions"]["diplo"], ["neighbors", "probe", "arms", "ottoman"])
    chart = state["coast"] >= 3 and state["clues"] >= 2 and not state["chart_used"] and state["army"] < 100
    return {"internal": internal, "military": military, "diplo": diplo, "chart": chart}
