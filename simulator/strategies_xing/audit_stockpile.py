# FILE: audit_stockpile.py
# 打法名：审计囤积稳健流
# 思路：内政audit为主攒钱，军事stock为主稳军队民心双加，外交neighbors；全程不选最贵行动（fort/relief/ottoman只在资源充裕且缺口大时用）。
# 适用：稳健保守局面，适合不想冒险、稳步积累资源的玩家。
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

    # 内政：audit为主攒钱，民心<50时偶尔smallrelief
    if people < 50 and money >= 5:
        internal_id = pick(internal, ["audit", "smallrelief", "levy", "tax", "relief"], ["audit"])
    else:
        internal_id = pick(internal, ["audit", "levy", "tax", "smallrelief", "relief"], ["audit"])

    # 军事：stock为主稳军队民心，coast>=3且资源充裕且缺口大时才fort
    if coast < 3 and money >= 12 and army < 40:
        military_id = pick(military, ["stock", "fort", "fleet", "drill"], ["stock"])
    else:
        military_id = pick(military, ["stock", "fleet", "drill", "fort"], ["stock"])

    # 外交：neighbors为主，diplo<25时偶尔ottoman（资源充裕时）
    if diplo < 25 and money >= 10:
        diplo_id = pick(diplo_actions, ["neighbors", "ottoman", "probe", "arms"], ["neighbors"])
    else:
        diplo_id = pick(diplo_actions, ["neighbors", "probe", "arms", "ottoman"], ["neighbors"])

    chart = (coast >= 3 and clues >= 2 and not chart_used and army < 100)

    return {"internal": internal_id, "military": military_id, "diplo": diplo_id, "chart": chart}
