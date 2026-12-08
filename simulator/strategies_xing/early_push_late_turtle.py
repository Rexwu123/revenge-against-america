# FILE: early_push_late_turtle.py
# 打法名：前期猛后期苟流
# 思路：T<=10激进（fort+drill+ottoman，tax供钱），T>=11转保守（audit/smallrelief/stock/neighbors，只保不跌破安全线）。
# 适用：前期资源充足想快速拉开差距、后期转为防守保底的情形。

def choose(state):
    turn = state.get("turn", 1)
    money = state.get("money", 45)
    people = state.get("people", 65)
    army = state.get("army", 35)
    diplo = state.get("diplo", 20)
    coast = state.get("coast", 2)
    clues = state.get("clues", 0)
    chart_used = state.get("chart_used", False)

    SAFE = {"money": 10, "people": 25, "army": 15, "diplo": 10}

    def get_acts(cat):
        acts = state.get("actions", {}).get(cat, [])
        if acts:
            return acts
        defaults = {
            "internal": ["tax", "smallrelief", "relief", "audit", "levy"],
            "military": ["fort", "drill", "fleet", "stock"],
            "diplo": ["ottoman", "neighbors", "probe", "arms"],
        }
        return [{"id": aid, "fx": {}, "blocked": False, "fallback": False} for aid in defaults.get(cat, [])]

    def safe_to_apply(fx):
        cur = {"money": money, "people": people, "army": army, "diplo": diplo}
        for k, v in fx.items():
            if k in SAFE and cur.get(k, 0) + v < SAFE[k]:
                return False
        return True

    def first_unblocked(cat, prefer=None):
        acts = get_acts(cat)
        if prefer:
            for aid in prefer:
                for a in acts:
                    if a["id"] == aid and not a.get("blocked", False):
                        return aid
        for a in acts:
            if not a.get("blocked", False):
                return a["id"]
        for a in acts:
            if a.get("fallback", False):
                return a["id"]
        return prefer[0] if prefer else acts[0]["id"]

    if turn <= 10:
        # Aggressive: fort + drill + ottoman, tax for money
        internal = first_unblocked("internal", ["tax", "audit", "levy"])
        if coast < 5 and money >= 8:
            military = first_unblocked("military", ["fort", "drill"])
        else:
            military = first_unblocked("military", ["drill", "stock"])
        diplo_action = first_unblocked("diplo", ["ottoman", "neighbors"])
    else:
        # Conservative: audit/smallrelief/stock/neighbors, keep above safe line
        if people < 40:
            internal = first_unblocked("internal", ["smallrelief", "audit"])
        else:
            internal = first_unblocked("internal", ["audit", "smallrelief"])
        military = first_unblocked("military", ["stock", "fleet"])
        diplo_action = first_unblocked("diplo", ["neighbors", "probe"])

    chart = (coast >= 3 and clues >= 2 and not chart_used and army < 100)

    return {
        "internal": internal,
        "military": military,
        "diplo": diplo_action,
        "chart": chart,
    }
