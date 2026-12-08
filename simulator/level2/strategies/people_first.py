# 打法：民心优先流。禁酒/赈济/巡逻轮着来，民心永远满，钱随缘。
# 思路：民心不崩就不会输，钱少点就少花点。
def _pick(state, cat, want):
    opts = state["actions"][cat]
    legal = [a for a in opts if not a["blocked"] or a["fallback"]]
    e = next((a for a in opts if a["id"] == want), None)
    if e is not None and (not e["blocked"] or e["fallback"]):
        return want
    return legal[0]["id"] if legal else opts[0]["id"]


def choose(state):
    turn = state["turn"]
    money, people, army = state["money"], state["people"], state["army"]
    if people <= 55:
        internal = "ban" if turn % 2 == 0 else "relief"
    elif money < 15:
        internal = "fur"
    else:
        internal = "relief" if turn % 3 == 0 else "fur"
    if state["defense"] < 3 and turn == 4:
        military = "fortify"
    elif people <= 60:
        military = "patrol"
    else:
        military = "raid"
    if state["tribes"] < 3:
        diplo_a = "tribe"
    elif not state["prophet"]:
        diplo_a = "prophet"
    elif not state["british"]:
        diplo_a = "british"
    elif people <= 60:
        diplo_a = "tribe"
    else:
        diplo_a = "probe"
    out = {
        "internal": _pick(state, "internal", internal),
        "military": _pick(state, "military", military),
        "diplo": _pick(state, "diplo", diplo_a),
    }
    if (state["tribes"] >= 3 and people >= 50 and state["bribe_refused"]
            and not state["alliance"] and not state["alliance_lost"]
            and money >= 15):
        out["alliance"] = True
    if (state["alliance"] and state["prophet"] and not state["prohibition"]
            and money >= 12 and people >= 55):
        out["prohibition"] = True
    if (state["alliance"] and state["british"] and not state["muskets"]
            and money >= 25 and people >= 50):
        out["muskets"] = True
    if turn == 12:
        out["bribe"] = "refuse"
    return out
