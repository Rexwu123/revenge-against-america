# FILENAME: money_gatekeeper.py
# 金钱守门员流：根据资金状况动态调整策略，低资金时保守积累，高资金时积极扩张
# 适用于资金波动较大的对局环境

def _pick(actions, preferred):
    for pid in preferred:
        for action in actions:
            if action["id"] == pid and not action["blocked"]:
                return pid
    for action in actions:
        if not action["blocked"]:
            return action["id"]
    for action in actions:
        if action.get("fallback"):
            return action["id"]
    return actions[0]["id"] if actions else None

def choose(state):
    money = state["money"]
    actions = state["actions"]
    
    if money < 10:
        int_pref = ["levy", "audit"]
        mil_pref = ["stock"]
        dip_pref = ["probe"]
    elif money > 30:
        int_pref = ["relief"]
        mil_pref = ["drill"]
        dip_pref = ["ottoman"]
    else:
        int_pref = ["tax"]
        mil_pref = ["stock"]
        dip_pref = ["neighbors"]
    
    return {
        "internal": _pick(actions["internal"], int_pref),
        "military": _pick(actions["military"], mil_pref),
        "diplo": _pick(actions["diplo"], dip_pref),
        "chart": state["coast"] >= 3 and state["clues"] >= 2 and not state["chart_used"] and state["army"] < 100
    }
