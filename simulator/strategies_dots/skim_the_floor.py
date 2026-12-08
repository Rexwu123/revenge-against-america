# FILENAME: skim_the_floor.py
# 贴地飞行流：保持0-5金钱最大化消费，结算前压到1以下
# 适用：中后期资源充裕的滚雪球局面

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
    m = state["money"]
    acts = state["actions"]
    
    # 内政选择
    if m >= 5:
        internal_pref = ["relief", "smallrelief", "tax", "audit", "levy"]
    else:
        internal_pref = ["audit", "levy", "tax", "relief", "smallrelief"]
    internal = _pick(acts["internal"], internal_pref)
    
    # 军事选择
    if m >= 5:
        military_pref = ["drill", "fort", "fleet", "stock"]
    else:
        military_pref = ["stock", "fort", "fleet", "drill"]
    military = _pick(acts["military"], military_pref)
    
    # 外交选择
    if m >= 5:
        diplo_pref = ["ottoman", "neighbors", "probe", "arms"]
    else:
        diplo_pref = ["probe", "neighbors", "arms", "ottoman"]
    diplo = _pick(acts["diplo"], diplo_pref)
    
    # 航海图判定
    chart = (state["coast"] >= 3 and state["clues"] >= 2 
             and not state["chart_used"] and state["army"] < 100)
    
    return {"internal": internal, "military": military, "diplo": diplo, "chart": chart}
