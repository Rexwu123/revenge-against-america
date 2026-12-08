# FILE: relief_drill.py
# 打法名：赈济操练双保流
# 思路：内政relief/smallrelief保民心、军事drill保军队，两项硬指标优先；外交只用最便宜的probe/neighbors维持diplo不跌破20。
# 适用：民心和军队两项硬指标偏低需要紧急保底的中后期局面。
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

    # 内政：relief/smallrelief保民心，people>=70时用audit/levy攒钱
    if people < 70:
        if money >= 8:
            internal_id = pick(internal, ["relief", "smallrelief", "audit", "levy", "tax"], ["relief"])
        else:
            internal_id = pick(internal, ["smallrelief", "audit", "levy", "tax", "relief"], ["smallrelief"])
    else:
        internal_id = pick(internal, ["audit", "levy", "tax", "smallrelief", "relief"], ["audit"])

    # 军事：drill保军队，army>=60时转stock
    if army < 60:
        military_id = pick(military, ["drill", "stock", "fleet", "fort"], ["drill"])
    else:
        military_id = pick(military, ["stock", "fleet", "drill", "fort"], ["stock"])

    # 外交：只用最便宜的probe/neighbors维持diplo不跌破20
    if diplo < 22:
        diplo_id = pick(diplo_actions, ["neighbors", "probe", "arms", "ottoman"], ["neighbors"])
    else:
        diplo_id = pick(diplo_actions, ["probe", "neighbors", "arms", "ottoman"], ["probe"])

    chart = (coast >= 3 and clues >= 2 and not chart_used and army < 100)

    return {"internal": internal_id, "military": military_id, "diplo": diplo_id, "chart": chart}
