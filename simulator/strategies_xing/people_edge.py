# FILE: people_edge.py
# 打法名：民心崩盘边缘流
# 思路：故意把民心压到20出头换军队；民心>30时内政只选tax/levy，军事drill/fort猛堆军队；民心<=30才用smallrelief救到35左右；外交neighbors补民心。
# 适用：需要快速堆军队、不怕民心危险的激进局面。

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

    # Internal: push people down when > 30, rescue when <= 30
    if people > 30:
        internal = first_unblocked("internal", ["tax", "levy"])
    else:
        internal = first_unblocked("internal", ["smallrelief"])

    # Military: drill/fort to stack army
    if coast < 5 and money >= 8:
        military = first_unblocked("military", ["fort", "drill"])
    else:
        military = first_unblocked("military", ["drill", "stock"])

    # Diplo: neighbors to help people
    diplo_action = first_unblocked("diplo", ["neighbors", "probe"])

    chart = (coast >= 3 and clues >= 2 and not chart_used and army < 100)

    return {
        "internal": internal,
        "military": military,
        "diplo": diplo_action,
        "chart": chart,
    }
