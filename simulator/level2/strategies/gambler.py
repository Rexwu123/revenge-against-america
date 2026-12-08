# 打法：赌徒流。试探议价点满，袭扰拉满，T12 收下美国贿赂拿快钱。
# 思路：贿赂 +8 金是白给的，联盟不要也罢。
def _pick(state, cat, want):
    opts = state["actions"][cat]
    legal = [a for a in opts if not a["blocked"] or a["fallback"]]
    e = next((a for a in opts if a["id"] == want), None)
    if e is not None and (not e["blocked"] or e["fallback"]):
        return want
    return legal[0]["id"] if legal else opts[0]["id"]


def choose(state):
    turn = state["turn"]
    money, people = state["money"], state["people"]
    if people <= 25:
        internal = "relief"
    elif money < 15:
        internal = "fur"
    else:
        internal = "levy"
    if state["defense"] < 3 and turn == 4:
        military = "fortify"
    else:
        military = "raid"
    out = {
        "internal": _pick(state, "internal", internal),
        "military": _pick(state, "military", military),
        "diplo": _pick(state, "diplo", "probe"),
    }
    if turn == 12:
        out["bribe"] = "accept"
    return out
