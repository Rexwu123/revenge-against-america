# FILENAME: coin_flip.py
# 抛硬币流：每回合用随机种子决定行动，民心低时强制仁政。
# 适合：均势局面，需要稳定发展的回合。

import random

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
    r = random.Random(state["turn"] * 7919 + 13)
    
    # 内政
    if state["people"] < 25:
        int_pref = ["relief"]
    else:
        int_pref = ["tax"] if r.randint(0, 1) == 0 else ["audit"]
    
    # 军事
    mil_pref = ["drill"] if r.randint(0, 1) == 0 else ["stock"]
    
    # 外交
    dip_pref = ["ottoman"] if r.randint(0, 1) == 0 else ["probe"]
    
    # 获取行动列表
    acts = state["actions"]
    
    # 选择行动
    internal_id = _pick(acts["internal"], int_pref)
    military_id = _pick(acts["military"], mil_pref)
    diplo_id = _pick(acts["diplo"], dip_pref)
    
    # 海图条件
    chart = (state["coast"] >= 3 and state["clues"] >= 2 
             and not state["chart_used"] and state["army"] < 100)
    
    return {"internal": internal_id, "military": military_id, 
            "diplo": diplo_id, "chart": chart}
