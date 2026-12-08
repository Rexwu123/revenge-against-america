# 打法：守财奴流。只认钱：毛皮/征粮/袭扰三件套，民心只在快崩时才救。
# 思路：钱够了什么都好办，民心 50 的联盟门槛随缘。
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
    if people <= 22:
        internal = "relief"
    elif people <= 30 and money >= 20:
        internal = "ban"
    elif money < 40:
        internal = "fur"
    else:
        internal = "levy"
    if state["defense"] < 3 and turn == 4:
        military = "fortify"
    else:
        military = "raid"
    if state["tribes"] < 3:
        diplo_a = "tribe"
    elif not state["prophet"]:
        diplo_a = "prophet"
    elif not state["british"]:
        diplo_a = "british"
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
