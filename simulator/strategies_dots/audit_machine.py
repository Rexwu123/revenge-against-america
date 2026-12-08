# FILENAME: audit_machine.py
# 打法名：审计机器流
# 一句话思路：每回合必审计，军事训练，外交联奥，钱不够时改囤积和探测
# 适用局面：需要稳定发展，通过审计获取金钱，军事训练提升实力，外交联奥保障安全

def _pick(actions, preferred):
    for id in preferred:
        for a in actions:
            if a["id"] == id and not a["blocked"]:
                return id
    for a in actions:
        if not a["blocked"]:
            return a["id"]
    for a in actions:
        if a.get("fallback", False):
            return a["id"]
    return actions[0]["id"]

def choose(state):
    chart = state["coast"] >= 3 and state["clues"] >= 2 and not state["chart_used"] and state["army"] < 100
    internal = _pick(state["actions"]["internal"], ["audit"])
    military = _pick(state["actions"]["military"], ["drill", "stock"])
    diplo = _pick(state["actions"]["diplo"], ["ottoman", "probe"])
    return {"internal": internal, "military": military, "diplo": diplo, "chart": chart}
