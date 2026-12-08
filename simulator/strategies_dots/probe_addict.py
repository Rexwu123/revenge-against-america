# FILENAME: probe_addict.py
# 打法名：试探上瘾流
# 一句话思路：用probe的-2民心倒逼自己每回合必赈济，内政smallrelief+审计交替，军事fleet补民心。
# 适用局面：适合需要频繁probe获取信息且民心压力大的局面。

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
    internal_actions = state["actions"]["internal"]
    military_actions = state["actions"]["military"]
    diplo_actions = state["actions"]["diplo"]
    
    if turn % 2 == 1:
        internal_pref = ["smallrelief", "audit"]
    else:
        internal_pref = ["audit", "smallrelief"]
    
    military_pref = ["fleet"]
    diplo_pref = ["probe"]
    
    chart = (state["coast"] >= 3 and state["clues"] >= 2 
             and not state["chart_used"] and state["army"] < 100)
    
    return {
        "internal": _pick(internal_actions, internal_pref),
        "military": _pick(military_actions, military_pref),
        "diplo": _pick(diplo_actions, diplo_pref),
        "chart": chart
    }
