# FILE: greedy_ratio.py
# 打法名：速通优化流
# 思路：每回合按“合计分/金钱成本”贪心选最高性价比，避开会让任一项低于安全线的选择，避不开时选最不坏的。
# 适用：追求合计分最大化、速通结算的局面。
def choose(state):
    turn = state.get("turn", 1)
    money = state.get("money", 45)
    people = state.get("people", 65)
    army = state.get("army", 35)
    coast = state.get("coast", 2)
    clues = state.get("clues", 0)
    chart_used = state.get("chart_used", False)
    actions = state.get("actions", {})

    def score_action(a):
        fx = a.get("fx", {})
        total = (fx.get("money", 0) + fx.get("people", 0) +
                 fx.get("army", 0) + fx.get("diplo", 0) +
                 fx.get("coast", 0) * 3)
        cost = -fx.get("money", 0)
        if cost <= 0:
            return float("inf")
        return total / max(1, cost)

    def unsafe(a):
        fx = a.get("fx", {})
        new_money = money + fx.get("money", 0)
        new_people = people + fx.get("people", 0)
        new_army = army + fx.get("army", 0)
        new_diplo = state.get("diplo", 20) + fx.get("diplo", 0)
        return (new_money < 5 or new_people < 25 or
                new_army < 15 or new_diplo < 10)

    def pick(category, fallback_id):
        pool = actions.get(category, [])
        if not pool:
            return fallback_id
        available = [a for a in pool if not a.get("blocked", False)]
        if not available:
            for a in pool:
                if a.get("fallback", False):
                    return a["id"]
            return pool[0]["id"]
        safe = [a for a in available if not unsafe(a)]
        if safe:
            best = max(safe, key=score_action)
            return best["id"]
        worst = min(available, key=lambda a: score_action(a))
        return worst["id"]

    internal = pick("internal", "tax")
    military = pick("military", "stock")
    diplo = pick("diplo", "neighbors")

    chart = (coast >= 3 and clues >= 2 and not chart_used and army < 100)
    return {"internal": internal, "military": military, "diplo": diplo, "chart": chart}
