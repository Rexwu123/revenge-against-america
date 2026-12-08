# FILENAME: slippery_hands.py
# 打法名：随机偏好流
# 一句话思路：70%概率选最优行动，30%概率随机选择，模拟真人手滑
# 适用局面：中后期资源充足时使用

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
    return actions[0]["id"] if actions else None

def choose(state):
    rng = random.Random(state["turn"] * 7919 + 13)
    
    # 内政选择
    int_actions = state["actions"]["internal"]
    if rng.random() < 0.7:
        internal = _pick(int_actions, ["tax"])
    else:
        shuffled = int_actions[:]
        rng.shuffle(shuffled)
        internal = _pick(shuffled, [])
    
    # 军事选择
    mil_actions = state["actions"]["military"]
    if rng.random() < 0.7:
        military = _pick(mil_actions, ["drill"])
    else:
        shuffled = mil_actions[:]
        rng.shuffle(shuffled)
        military = _pick(shuffled, [])
    
    # 外交选择
    dip_actions = state["actions"]["diplo"]
    if rng.random() < 0.7:
        diplo = _pick(dip_actions, ["ottoman"])
    else:
        shuffled = dip_actions[:]
        rng.shuffle(shuffled)
        diplo = _pick(shuffled, [])
    
    # 航海图判定
    chart = (state["coast"] >= 3 and state["clues"] >= 2 
             and not state["chart_used"] and state["army"] < 100)
    
    return {"internal": internal, "military": military, "diplo": diplo, "chart": chart}
