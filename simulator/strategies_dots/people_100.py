# FILENAME: people_100.py
# 民心满分流：唯一目标民心冲100，优先使用所有增加民心的行动，达标后开始征税。
# 适用局面：需要快速提升民心至100的局势。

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
    p = state["people"]
    if p < 90:
        int_pref = ["relief", "smallrelief", "audit", "levy", "tax"]
        mil_pref = ["fleet", "stock", "drill", "fort"]
        dip_pref = ["neighbors", "probe", "arms", "ottoman"]
    else:
        int_pref = ["tax", "audit", "levy", "relief", "smallrelief"]
        mil_pref = ["fleet", "stock", "drill", "fort"]
        dip_pref = ["neighbors", "probe", "arms", "ottoman"]
    
    chart = state["coast"] >= 3 and state["clues"] >= 2 and not state["chart_used"] and state["army"] < 100
    
    return {
        "internal": _pick(state["actions"]["internal"], int_pref),
        "military": _pick(state["actions"]["military"], mil_pref),
        "diplo": _pick(state["actions"]["diplo"], dip_pref),
        "chart": chart
    }
