# FILENAME: diplomatic_beggar.py
# 外交乞讨流：专注外交获取金钱，内政审计军事储备，优先海图。
# 适合外交收入高且需快速积累金钱的局面。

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
    s = state
    chart = s["coast"] >= 3 and s["clues"] >= 2 and not s["chart_used"] and s["army"] < 100
    
    int_pref = ["audit"]
    mil_pref = ["stock"]
    dip_actions = s["actions"]["diplo"]
    dip_pref = sorted([a for a in dip_actions if not a["blocked"]], 
                      key=lambda x: x.get("fx", {}).get("money", -9999), reverse=True)
    dip_pref = [a["id"] for a in dip_pref]
    
    return {
        "internal": _pick(s["actions"]["internal"], int_pref),
        "military": _pick(s["actions"]["military"], mil_pref),
        "diplo": _pick(dip_actions, dip_pref),
        "chart": chart
    }
