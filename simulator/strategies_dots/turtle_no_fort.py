# FILENAME: turtle_no_fort.py
# 无炮台乌龟流：放弃修 fort，用省下的钱全投 relief+drill+ottoman，靠高分抵消炮击损失。
# 适用局面：coast 低、缺钱、缺人口，且需要快速积累分数的局。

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
    # 提取 actions
    internal_actions = state["actions"]["internal"]
    military_actions = state["actions"]["military"]
    diplo_actions = state["actions"]["diplo"]
    
    # 定义优先级
    internal_pref = ["relief", "smallrelief", "tax", "audit", "levy"]
    military_pref = ["drill", "fleet", "stock"]  # 绝不选 fort
    diplo_pref = ["ottoman", "neighbors", "probe", "arms"]
    
    # 选择行动
    internal_id = _pick(internal_actions, internal_pref)
    military_id = _pick(military_actions, military_pref)
    diplo_id = _pick(diplo_actions, diplo_pref)
    
    # 判断 chart 条件
    chart = (state["coast"] >= 3 and state["clues"] >= 2 
             and not state["chart_used"] and state["army"] < 100)
    
    return {
        "internal": internal_id,
        "military": military_id,
        "diplo": diplo_id,
        "chart": chart
    }
