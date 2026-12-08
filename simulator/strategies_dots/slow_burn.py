# FILENAME: slow_burn.py
# 打法名：苟到最后流
# 一句话思路：前期极度保守积累资源，后期全面发力碾压局面
# 适用局面：前期资源匮乏、需要稳健发育的长期对局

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
    if turn <= 15:
        internal_pref = ["audit"]
        military_pref = ["stock"]
        diplo_pref = ["probe"]
    else:
        internal_pref = ["relief"]
        military_pref = ["drill"]
        diplo_pref = ["ottoman"]
    
    chart = state["coast"] >= 3 and state["clues"] >= 2 and not state["chart_used"] and state["army"] < 100
    
    return {
        "internal": _pick(state["actions"]["internal"], internal_pref),
        "military": _pick(state["actions"]["military"], military_pref),
        "diplo": _pick(state["actions"]["diplo"], diplo_pref),
        "chart": chart
    }
