# 打法：保守流。稳健轮换的胆小版：民心 45 以下就赈济/巡逻，钱 30 以下
# 就毛皮/袭扰，牌要攒够钱才敢拿，宁可晚拿也不透支。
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
    want_alliance = (state["tribes"] >= 3 and state["bribe_refused"]
                     and not state["alliance"] and not state["alliance_lost"])
    want_prohibition = (state["alliance"] and state["prophet"]
                        and not state["prohibition"])
    if people <= 45:
        internal = "relief"
    elif money <= 30:
        internal = "fur"
    else:
        internal = "ban" if turn % 2 == 0 else "fur"
    if turn == 4 and state["defense"] < 3:
        military = "fortify"
    elif people < 55:
        military = "patrol"
    elif money <= 30:
        military = "raid"
    else:
        military = "drill"
    if state["tribes"] < 3:
        diplo_a = "tribe"
    elif not state["prophet"]:
        diplo_a = "prophet"
    elif not state["british"]:
        diplo_a = "british"
    elif people <= 55:
        diplo_a = "tribe"
    else:
        diplo_a = "probe"
    out = {
        "internal": _pick(state, "internal", internal),
        "military": _pick(state, "military", military),
        "diplo": _pick(state, "diplo", diplo_a),
    }
    if (want_alliance and people >= 55 and money >= 25):
        out["alliance"] = True
    if (want_prohibition and money >= 20 and people >= 60):
        out["prohibition"] = True
    if (state["alliance"] and state["british"] and not state["muskets"]
            and money >= 35 and people >= 55):
        out["muskets"] = True
    if turn == 12:
        out["bribe"] = "refuse"
    return out
