# 打法：外交优先流。部落/英国/先知全都要，外交先冲满，军事靠卡。
# 思路：外交满了尾声才留得住，英国火枪也得靠外交。
def _pick(state, cat, want):
    opts = state["actions"][cat]
    legal = [a for a in opts if not a["blocked"] or a["fallback"]]
    e = next((a for a in opts if a["id"] == want), None)
    if e is not None and (not e["blocked"] or e["fallback"]):
        return want
    return legal[0]["id"] if legal else opts[0]["id"]


def choose(state):
    turn = state["turn"]
    money, people, army, diplo = (state["money"], state["people"],
                                  state["army"], state["diplo"])
    if people <= 30:
        internal = "relief"
    elif money <= 10:
        internal = "fur"
    else:
        internal = "fur"
    if state["defense"] < 3 and turn == 4:
        military = "fortify"
    else:
        military = "raid"
    diplo_a = ["tribe", "british", "prophet", "tribe"][(turn - 1) % 4]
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
