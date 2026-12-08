# FILE: balanced_rotation.py
# 打法名：均衡轮换流
# 思路：每类行动轮着用，用回合数取模轮换，但跳过会让任一项跌破安全线的轮换项，顺延到下一个。
# 适用：各项指标较均衡、不希望某项过低的风险局面。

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

    def get_actions(cat):
        acts = state.get("actions", {}).get(cat, [])
        if acts:
            return acts
        defaults = {
            "internal": ["tax", "smallrelief", "relief", "audit", "levy"],
            "military": ["fort", "drill", "fleet", "stock"],
            "diplo": ["ottoman", "neighbors", "probe", "arms"],
        }
        return [{"id": aid, "fx": {}, "blocked": False, "fallback": False} for aid in defaults.get(cat, [])]

    def safe_to_apply(aid, fx):
        for k, v in fx.items():
            if k in SAFE:
                cur = {"money": money, "people": people, "army": army, "diplo": diplo}.get(k, 0)
                if cur + v < SAFE[k]:
                    return False
        return True

    def pick_rotating(cat, order):
        acts = {a["id"]: a for a in get_actions(cat)}
        n = len(order)
        for offset in range(n):
            idx = (turn - 1 + offset) % n
            aid = order[idx]
            a = acts.get(aid)
            if a and not a.get("blocked", False) and safe_to_apply(aid, a.get("fx", {})):
                return aid
        # fallback: first unblocked
        for a in get_actions(cat):
            if not a.get("blocked", False):
                return a["id"]
        for a in get_actions(cat):
            if a.get("fallback", False):
                return a["id"]
        return order[0]

    internal_order = ["tax", "smallrelief", "relief", "audit", "levy"]
    military_order = ["fort", "drill", "fleet", "stock"]
    diplo_order = ["ottoman", "neighbors", "probe", "arms"]

    internal = pick_rotating("internal", internal_order)
    military = pick_rotating("military", military_order)
    diplo_action = pick_rotating("diplo", diplo_order)

    chart = (coast >= 3 and clues >= 2 and not chart_used and army < 100)

    return {
        "internal": internal,
        "military": military,
        "diplo": diplo_action,
        "chart": chart,
    }
