# FILENAME: three_day_monk.py
# 三天打鱼流：三回合循环，第一回合出击后两回合躺平，民心<30时全程出击
# 适合需要快速扩张且能承受民心波动的局面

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
    chart = state["coast"] >= 3 and state["clues"] >= 2 and not state["chart_used"] and state["army"] < 100
    turn = state["turn"] % 3
    if state["people"] < 30:
        internal_pref = ["relief"]
        military_pref = ["drill"]
        diplo_pref = ["ottoman"]
    else:
        if turn == 0:
            internal_pref = ["relief"]
            military_pref = ["drill"]
            diplo_pref = ["ottoman"]
        else:
            internal_pref = ["audit"]
            military_pref = ["stock"]
            diplo_pref = ["probe"]
    actions = state["actions"]
    return {
        "internal": _pick(actions["internal"], internal_pref),
        "military": _pick(actions["military"], military_pref),
        "diplo": _pick(actions["diplo"], diplo_pref),
        "chart": chart
    }
