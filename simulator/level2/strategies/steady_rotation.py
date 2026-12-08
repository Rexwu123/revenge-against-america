# Steady rotation, money-aware (v5 -- beam-skeleton, people fixed). The
# people economy, worked out from the beam optimum: a money turn
# (fur/raid/probe) earns +7 money but costs -5 people; a people turn
# (relief/tribe) gains +5 people but costs -6 money. Probe (-2 people)
# exactly cancels most of a relief, so the diplo slot must be tribe
# (+2 people) while people are below 50 -- tribe is the people engine,
# not probe. Relief is timed late (people <= 38), not spammed early.
# Prohibition before muskets: cheap (-6), frees the internal slot for
# fur every turn, and flips the whiskey step to +3 people / -3 money,
# which is what stabilises the late game.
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
    want_alliance = (state["tribes"] >= 3 and state["bribe_refused"]
                     and not state["alliance"] and not state["alliance_lost"])
    want_prohibition = (state["alliance"] and state["prophet"]
                        and not state["prohibition"])
    # internal: people emergency, then money emergency, then fur
    # (the money engine); relief only when people are low (<= 38).
    # An early relief is wasted -- people decay back before the
    # alliance window; the climb to 50 comes from patrol (+2 people)
    # and the T12 bribe-refusal (+2), with relief as the backstop.
    if people <= 38:
        internal = "relief"
    elif money <= 10:
        internal = "levy" if people > 42 else "fur"
    else:
        internal = "fur"
    # military: fortify ON T4 (just in time for Tippecanoe -- the
    # event reads post-action defense, so T1 fortify wastes money
    # and the slot); patrol while people sag (it is the
    # people-positive military action: +2 people, +3 army); raid
    # otherwise.
    if turn == 4 and state["defense"] < 3:
        military = "fortify"
    elif people < 50:
        military = "patrol"
    else:
        military = "raid"
    # diplo: tribes first, then prophet, then british; afterwards
    # tribe while people are below 55 (it gives +2 people -- the bank
    # for the alliance/prohibition gates), probe only once people are
    # comfortable (cheapest: -2 money). At diplo 100 tribe is blocked
    # and the fallback is probe, which is why the alliance must be
    # taken before the cap bites.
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
    if (want_alliance and people >= 50 and money >= 15):
        out["alliance"] = True
    if (want_prohibition and money >= 12 and people >= 55):
        out["prohibition"] = True
    if (state["alliance"] and state["british"] and not state["muskets"]
            and money >= 25 and people >= 50):
        out["muskets"] = True
    if turn == 12:
        out["bribe"] = "refuse"
    return out
