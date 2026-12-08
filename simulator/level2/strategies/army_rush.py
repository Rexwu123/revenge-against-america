# 打法：征兵狂流。操练/招募拉满，军队先堆到 100 再说，民心只在快崩时救。
# 思路：泰晤士河看的是军队，军队够了自然能赢。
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
    if people <= 25:
        internal = "relief"
    elif money < 10:
        internal = "fur"
    else:
        internal = "fur"
    if state["defense"] < 3 and turn == 4:
        military = "fortify"
    elif army < 100:
        military = "drill" if turn % 2 == 1 else "recruit"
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
