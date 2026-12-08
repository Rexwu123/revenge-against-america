# FILENAME: army_last.py
# 打法名：军队最后流
# 一句话思路：前期专注内政外交，军事只做stock和fleet，13回合后军队不足60才开始drill追赶。
# 适用局面：适合前期发展，后期依靠军队翻盘的局面。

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
    return actions[0]["id"]

def choose(state):
    turn = state["turn"]
    army = state["army"]
    coast = state["coast"]
    clues = state["clues"]
    chart_used = state["chart_used"]
    
    if turn <= 12:
        military_pref = ["stock", "fleet"]
    else:
        if army < 60:
            military_pref = ["drill", "stock", "fleet"]
        else:
            military_pref = ["stock", "fleet"]
    
    internal_pref = ["tax", "audit", "levy", "relief", "smallrelief"]
    diplo_pref = ["ottoman", "neighbors", "probe", "arms"]
    
    chart = coast >= 3 and clues >= 2 and not chart_used and army < 100
    
    return {
        "internal": _pick(state["actions"]["internal"], internal_pref),
        "military": _pick(state["actions"]["military"], military_pref),
        "diplo": _pick(state["actions"]["diplo"], diplo_pref),
        "chart": chart
    }
