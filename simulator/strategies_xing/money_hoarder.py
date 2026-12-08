# FILE: money_hoarder.py
# 打法名：金钱囤积流
# 思路：审计+捐输攒钱流，内政轮换audit/levy，tax只在T<=7用；钱不到60不花大钱，军事只用stock/drill，外交只用probe/neighbors。
# 适用：需要快速积累金钱、避免大额开支的局面。

def choose(state):
    turn = state.get("turn", 1)
    money = state.get("money", 45)
    people = state.get("people", 65)
    army = state.get("army", 35)
    diplo = state.get("diplo", 20)
    coast = state.get("coast", 2)
    clues = state.get("clues", 0)
    chart_used = state.get("chart_used", False)

    def pick(category, prefer_ids, fallback_id):
        acts = state.get("actions", {}).get(category, [])
        if not acts:
            defaults = {
                "internal": ["tax", "smallrelief", "relief", "audit", "levy"],
                "military": ["fort", "drill", "fleet", "stock"],
                "diplo": ["ottoman", "neighbors", "probe", "arms"],
            }
            for aid in defaults.get(category, [fallback_id]):
                if aid == fallback_id:
                    return aid
            return fallback_id
        for aid in prefer_ids:
            for a in acts:
                if a["id"] == aid and not a.get("blocked", False):
                    return aid
        for a in acts:
            if not a.get("blocked", False):
                return a["id"]
        for a in acts:
            if a.get("fallback", False):
                return a["id"]
        return fallback_id

    # Internal: rotate audit/levy; tax only when turn <= 7 and money < 60
    if turn <= 7 and money < 60:
        internal = "tax"
    elif turn % 2 == 1:
        internal = "audit"
    else:
        internal = "levy"

    # Military: only cheap stock/drill; fort only if money >= 60
    if money >= 60 and coast < 5 and army < 50:
        military = "fort"
    elif money >= 30:
        military = "drill" if army < 45 else "stock"
    else:
        military = "stock"

    # Diplo: only probe/neighbors
    if diplo < 30:
        diplo_action = "probe"
    else:
        diplo_action = "neighbors"

    chart = (coast >= 3 and clues >= 2 and not chart_used and army < 100)

    return {
        "internal": pick("internal", [internal, "tax", "audit", "levy"], internal),
        "military": pick("military", [military, "stock", "drill", "fleet"], military),
        "diplo": pick("diplo", [diplo_action, "probe", "neighbors", "ottoman"], diplo_action),
        "chart": chart,
    }
