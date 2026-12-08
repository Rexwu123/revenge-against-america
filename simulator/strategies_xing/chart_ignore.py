# FILE: chart_ignore.py
# 打法名：暗礁图无视流
# 思路：chart永远False，完全不为暗礁图修岸防，资源全投drill/relief/ottoman冲四项合计
# 适用：判断暗礁图收益不值得投入、想纯冲四项合计分数的局面
def choose(state):
    turn = state.get("turn", 1)
    money = state.get("money", 45)
    people = state.get("people", 65)
    army = state.get("army", 35)
    diplo = state.get("diplo", 20)

    def pick(category, preferred_id, default_order):
        acts = state.get("actions", {}).get(category, [])
        if not acts:
            return preferred_id
        available = [a for a in acts if not a.get("blocked", False)]
        for a in available:
            if a["id"] == preferred_id:
                return a["id"]
        if available:
            return available[0]["id"]
        for a in acts:
            if a.get("fallback", False):
                return a["id"]
        return acts[0]["id"]

    # 军事轮换：drill -> stock -> fleet，绝不fort
    military_cycle = ["drill", "stock", "fleet"]
    military_id = military_cycle[(turn - 1) % 3]

    # 内政：relief为主保民心，money低时tax
    if money < 8:
        internal_id = "tax"
    elif people < 50:
        internal_id = "relief"
    else:
        internal_id = "smallrelief"

    # 外交：ottoman冲diplo，diplo够高换arms补军
    if diplo < 40:
        diplo_id = "ottoman"
    else:
        diplo_id = "arms"

    chart = False

    return {"internal": pick("internal", internal_id, ["tax", "audit", "levy"]),
            "military": pick("military", military_id, ["drill", "stock", "fleet"]),
            "diplo": pick("diplo", diplo_id, ["ottoman", "neighbors", "probe"]),
            "chart": chart}
