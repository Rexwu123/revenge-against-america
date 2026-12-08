# FILENAME: people_burner.py
# 烧民心换钱流：压榨民心换取资源，低民心时仅用小救济维持，专注军事训练和外交结盟。
# 适用于游戏前期快速积累资源，但需注意后期民心过低可能引发叛乱。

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
    # 内政策略
    if state["people"] < 30:
        internal_pref = ["smallrelief"]
    else:
        internal_pref = ["tax", "levy"]
    
    # 军事策略
    military_pref = ["drill"]
    
    # 外交策略
    diplo_pref = ["ottoman"]
    
    # 选择行动
    internal_id = _pick(state["actions"]["internal"], internal_pref)
    military_id = _pick(state["actions"]["military"], military_pref)
    diplo_id = _pick(state["actions"]["diplo"], diplo_pref)
    
    # 图表条件
    chart = (state["coast"] >= 3 and state["clues"] >= 2 
             and not state["chart_used"] and state["army"] < 100)
    
    return {
        "internal": internal_id,
        "military": military_id,
        "diplo": diplo_id,
        "chart": chart
    }
