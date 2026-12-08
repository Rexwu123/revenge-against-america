# FILE: late_push_early_turtle.py
# 打法名：后期猛前期苟流
# 思路：T<=10保守攒钱保民心（audit/smallrelief/stock/probe），T>=11把攒的钱猛花在fort/drill/ottoman/relief上冲分。
# 适用：前期资源紧张需要稳扎稳打、后期有积蓄想全力冲刺的情形。

def choose(state):
    turn = state.get("turn", 1)
    money = state.get("money", 45)
    people = state.get("people", 65)
    army = state.get("army", 35)
    diplo = state.get("diplo", 20)
    coast = state.get("coast", 2)
    clues = state.get("clues", 0)
    chart_used = state.get("chart_used", False)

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
        # Conservative: audit/smallrelief/stock/probe
        internal = first_unblocked("internal", ["audit", "smallrelief"])
        military = first_unblocked("military", ["stock", "fleet"])
        diplo_action = first_unblocked("diplo", ["probe", "neighbors"])
    else:
        # Push: spend accumulated money on fort/drill/ottoman/relief
        if coast < 5 and money >= 8:
            military = first_unblocked("military", ["fort", "drill"])
        else:
            military = first_unblocked("military", ["drill", "stock"])
        if people < 55:
            internal = first_unblocked("internal", ["relief", "tax", "audit"])
        else:
            internal = first_unblocked("internal", ["tax", "audit", "levy"])
        diplo_action = first_unblocked("diplo", ["ottoman", "neighbors"])

    chart = (coast >= 3 and clues >= 2 and not chart_used and army < 100)

    return {
        "internal": internal,
        "military": military,
        "diplo": diplo_action,
        "chart": chart,
    }
