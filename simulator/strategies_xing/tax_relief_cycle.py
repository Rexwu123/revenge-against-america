# FILE: tax_relief_cycle.py
# 打法名：关税-赈济循环流
# 思路：tax一回合、赈济一回合交替循环，用关税赚的钱立刻赈济换民心；军事drill为主，外交neighbors。
# 适用：常规稳扎稳打局面，关税税率高时（前几回合）攒钱，中后期赈济保民心。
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

    # 内政：tax与relief/smallrelief交替循环
    if turn % 2 == 1:
        internal_id = pick(internal, ["tax", "smallrelief", "relief", "audit", "levy"], ["tax"])
    else:
        internal_id = pick(internal, ["relief", "smallrelief", "tax", "audit", "levy"], ["relief"])

    # 军事：drill为主，coast低时偶尔fort
    if coast < 3 and money >= 10:
        military_id = pick(military, ["fort", "drill", "fleet", "stock"], ["drill"])
    else:
        military_id = pick(military, ["drill", "fleet", "stock", "fort"], ["drill"])

    # 外交：neighbors为主
    diplo_id = pick(diplo_actions, ["neighbors", "probe", "ottoman", "arms"], ["neighbors"])

    chart = (coast >= 3 and clues >= 2 and not chart_used and army < 100)

    return {"internal": internal_id, "military": military_id, "diplo": diplo_id, "chart": chart}
