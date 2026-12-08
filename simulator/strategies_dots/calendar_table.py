# FILENAME: calendar_table.py
# 打法名：看天吃饭流
# 一句话思路：按回合数固定选择三类行动，被禁则同类 fallback。
# 适用局面：行动可用性变化不大的对局。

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
    t = state["turn"]
    acts = state["actions"]
    if t <= 7:
        ip, mp, dp = ["tax"], ["drill"], ["neighbors"]
    elif t <= 12:
        ip, mp, dp = ["audit"], ["fort"], ["ottoman"]
    else:
        ip, mp, dp = ["levy"], ["fleet"], ["probe"]
    internal = _pick(acts["internal"], ip)
    military = _pick(acts["military"], mp)
    diplo = _pick(acts["diplo"], dp)
    chart = state["coast"] >= 3 and state["clues"] >= 2 and not state["chart_used"] and state["army"] < 100
    return {"internal": internal, "military": military, "diplo": diplo, "chart": chart}
