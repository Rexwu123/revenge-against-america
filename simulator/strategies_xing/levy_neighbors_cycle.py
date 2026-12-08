# FILE: levy_neighbors_cycle.py
# 打法名：捐输-邻邦循环流
# 思路：内政levy与外交neighbors联动循环（levy加diplo、neighbors加people，形成正反馈）；军事stock/fleet保底。
# 适用：需要同时提升外交和民心的局面，levy和neighbors交替使用形成正反馈循环。
def choose(state):
    turn = state.get("turn", 1)
    money = state.get("money", 45)
    people = state.get("people", 65)
    army = state.get("army", 35)
    diplo = state.get("diplo", 20)
    coast = state.get("coast", 2)
    clues = state.get("clues", 0)
    chart_used = state.get("chart_used", False)

    actions = state.get("actions", {})
    internal = actions.get("internal", [
        {"id": "tax", "fx": {}, "blocked": False, "fallback": False},
        {"id": "smallrelief", "fx": {}, "blocked": False, "fallback": False},
        {"id": "relief", "fx": {}, "blocked": False, "fallback": False},
        {"id": "audit", "fx": {}, "blocked": False, "fallback": False},
        {"id": "levy", "fx": {}, "blocked": False, "fallback": False},
    ])
    military = actions.get("military", [
        {"id": "fort", "fx": {}, "blocked": False, "fallback": False},
        {"id": "drill", "fx": {}, "blocked": False, "fallback": False},
        {"id": "fleet", "fx": {}, "blocked": False, "fallback": False},
        {"id": "stock", "fx": {}, "blocked": False, "fallback": False},
    ])
    diplo_actions = actions.get("diplo", [
        {"id": "ottoman", "fx": {}, "blocked": False, "fallback": False},
        {"id": "neighbors", "fx": {}, "blocked": False, "fallback": False},
        {"id": "probe", "fx": {}, "blocked": False, "fallback": False},
        {"id": "arms", "fx": {}, "blocked": False, "fallback": False},
    ])

    def pick(acts, preferred_ids, fallback_ids):
        blocked = [a for a in acts if a.get("blocked", False)]
        if len(blocked) == len(acts):
            for fid in fallback_ids:
                for a in acts:
                    if a.get("id") == fid and a.get("fallback", False):
                        return a["id"]
            return acts[0]["id"]
        for pid in preferred_ids:
            for a in acts:
                if a.get("id") == pid and not a.get("blocked", False):
                    return a["id"]
        for a in acts:
            if not a.get("blocked", False):
                return a["id"]
        return acts[0]["id"]

    # 内政：levy与tax交替，levy优先
    if turn % 2 == 1:
        internal_id = pick(internal, ["levy", "tax", "audit", "smallrelief", "relief"], ["levy"])
    else:
        internal_id = pick(internal, ["levy", "audit", "tax", "smallrelief", "relief"], ["levy"])

    # 军事：stock/fleet保底，army低时drill
    if army < 40:
        military_id = pick(military, ["stock", "fleet", "drill", "fort"], ["stock"])
    else:
        military_id = pick(military, ["stock", "fleet", "drill", "fort"], ["stock"])

    # 外交：neighbors与levy联动，neighbors优先
    diplo_id = pick(diplo_actions, ["neighbors", "probe", "ottoman", "arms"], ["neighbors"])

    chart = (coast >= 3 and clues >= 2 and not chart_used and army < 100)

    return {"internal": internal_id, "military": military_id, "diplo": diplo_id, "chart": chart}
