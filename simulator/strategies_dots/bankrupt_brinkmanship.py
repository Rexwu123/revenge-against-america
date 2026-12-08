# FILENAME: bankrupt_brinkmanship.py
# 打法名：破罐破摔流
# 一句话思路：高民心时正常发展，低民心时放弃赈济全力军事外交赌结算
# 适用局面：任何局面，尤其适合需要快速扩张或面临崩溃时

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
    people = state["people"]
    if people >= 30:
        int_pref, mil_pref, dip_pref = ["tax"], ["drill"], ["neighbors"]
    else:
        int_pref, mil_pref, dip_pref = ["levy"], ["drill"], ["ottoman"]
    
    actions = state["actions"]
    internal = _pick(actions["internal"], int_pref)
    military = _pick(actions["military"], mil_pref)
    diplo = _pick(actions["diplo"], dip_pref)
    
    chart = (state["coast"] >= 3 and state["clues"] >= 2 
             and not state["chart_used"] and state["army"] < 100)
    
    return {"internal": internal, "military": military, "diplo": diplo, "chart": chart}
