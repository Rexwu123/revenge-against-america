# FILE: tax_fort_sprint.py
# 打法名：关税炮台冲刺流
# 思路：T<=7靠高税率tax（9金）疯狂攒钱并连修fort到coast>=4，T>=8转relief+ottoman补民心外交；T17炮击靠高岸防硬吃奖励。
# 适用：前期关税税率高时攒钱修炮台，为T17炮击事件做准备的高风险高回报局面。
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

    # T<=7：tax攒钱+fort修炮台
    if turn <= 7:
        internal_id = pick(internal, ["tax", "levy", "audit", "smallrelief", "relief"], ["tax"])
        if coast < 4 and money >= 10:
            military_id = pick(military, ["fort", "drill", "stock", "fleet"], ["fort"])
        else:
            military_id = pick(military, ["drill", "stock", "fleet", "fort"], ["drill"])
        diplo_id = pick(diplo_actions, ["neighbors", "probe", "ottoman", "arms"], ["neighbors"])
    else:
        # T>=8：转relief+ottoman补民心外交
        if people < 60:
            internal_id = pick(internal, ["relief", "smallrelief", "tax", "levy", "audit"], ["relief"])
        else:
            internal_id = pick(internal, ["tax", "levy", "audit", "smallrelief", "relief"], ["tax"])
        military_id = pick(military, ["drill", "stock", "fleet", "fort"], ["drill"])
        if diplo < 30:
            diplo_id = pick(diplo_actions, ["ottoman", "neighbors", "probe", "arms"], ["ottoman"])
        else:
            diplo_id = pick(diplo_actions, ["neighbors", "probe", "ottoman", "arms"], ["neighbors"])

    chart = (coast >= 3 and clues >= 2 and not chart_used and army < 100)

    return {"internal": internal_id, "military": military_id, "diplo": diplo_id, "chart": chart}
