# FILE: ottoman_fleet.py
# 打法名：奥斯曼舰队联动流
# 思路：外交ottoman+军事fleet联动（diplo与people/army齐涨），内政levy供钱；coast到3即停，不多修。
# 适用：需要外交和军事同步提升的局面，利用ottoman和fleet的双加效果联动发展。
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

    # 外交：ottoman优先，diplo>=35后转neighbors
    if diplo < 35:
        diplo_id = pick(diplo_actions, ["ottoman", "neighbors", "probe", "arms"], ["ottoman"])
    else:
        diplo_id = pick(diplo_actions, ["neighbors", "probe", "ottoman", "arms"], ["neighbors"])

    # 内政：levy供钱，coast<3时偶尔fort
    if coast < 3 and money >= 12:
        internal_id = pick(internal, ["levy", "tax", "audit", "smallrelief", "relief"], ["levy"])
    else:
        internal_id = pick(internal, ["levy", "audit", "tax", "smallrelief", "relief"], ["levy"])

    # 军事：fleet联动，coast到3即停不多修，coast<3时偶尔fort
    if coast < 3 and money >= 12:
        military_id = pick(military, ["fleet", "fort", "drill", "stock"], ["fleet"])
    else:
        military_id = pick(military, ["fleet", "drill", "stock", "fort"], ["fleet"])

    chart = (coast >= 3 and clues >= 2 and not chart_used and army < 100)

    return {"internal": internal_id, "military": military_id, "diplo": diplo_id, "chart": chart}
