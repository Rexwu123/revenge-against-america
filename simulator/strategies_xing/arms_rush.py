# FILE: arms_rush.py
# 打法名：军火商速攻流
# 思路：外交优先arms（+army+diplo双加），内政tax+levy供钱，军事drill叠加，快速把军队冲到70+再转保民心。
# 适用：前期需要快速提升军队和外交的激进局面，适合抢在T17炮击前堆高军队。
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

    # 外交：arms优先，军队<70时全力冲arms
    if army < 70:
        diplo_id = pick(diplo_actions, ["arms", "neighbors", "probe", "ottoman"], ["arms"])
    else:
        # 军队到70后转保民心外交
        diplo_id = pick(diplo_actions, ["neighbors", "probe", "arms", "ottoman"], ["neighbors"])

    # 内政：tax+levy供钱，军队到70后转relief保民心
    if army < 70:
        internal_id = pick(internal, ["tax", "levy", "audit", "smallrelief", "relief"], ["tax"])
    else:
        internal_id = pick(internal, ["relief", "smallrelief", "tax", "levy", "audit"], ["relief"])

    # 军事：drill叠加，军队到70后转stock/fleet
    if army < 70:
        military_id = pick(military, ["drill", "stock", "fleet", "fort"], ["drill"])
    else:
        military_id = pick(military, ["stock", "fleet", "drill", "fort"], ["stock"])

    chart = (coast >= 3 and clues >= 2 and not chart_used and army < 100)

    return {"internal": internal_id, "military": military_id, "diplo": diplo_id, "chart": chart}
