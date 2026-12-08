# FILE: privateer_saver.py
# 打法名：私掠守财流（v2.4 A+B）
# 思路：privateer_rotation 的守财变体——赈济线压得更低（民心 ≤22 才赈济，
# 之前宁可小赈），外交满 100 后内政用审计（+3 金/+2 民心）代替关税（+5 金/
# -4 民心）保民心；德尔纳与沙漠诱敌的动钱门槛更高（≥40），只在手头宽裕时
# 才花。卡牌与 rotation 相同：T91 俘虏、T95 拒赎金、T92-96 奥斯曼援军。
# 适用：A+B 新经济下偏激进攒钱的合理打法——赌民心能撑到赈济线再拉回来。

def choose(state):
    turn = state["turn"]
    money = state["money"]
    people = state["people"]
    army = state["army"]
    diplo = state["diplo"]
    coast = state["coast"]
    clues = state["clues"]
    chart_used = state["chart_used"]

    def pick(category, want):
        acts = state["actions"][category]
        legal = [a for a in acts if not a["blocked"] or a["fallback"]]
        entry = next((a for a in acts if a["id"] == want), None)
        if entry is not None and (not entry["blocked"] or entry["fallback"]):
            return want
        return legal[0]["id"] if legal else acts[0]["id"]

    out = {}
    if turn <= 20:
        if turn <= 12:
            internal, military, diplo_act = "tax", "stock", "neighbors"
        elif turn <= 15:
            internal, military, diplo_act = "levy", "stock", "neighbors"
        elif turn <= 19:
            internal, military, diplo_act = "levy", "stock", "probe"
        else:
            internal, military, diplo_act = "levy", "stock", "neighbors"
        if turn == 17:
            military = "fort"  # coast 3 for the T17 good cannon
        out["internal"] = pick("internal", internal)
        out["military"] = pick("military", military)
        out["diplo"] = pick("diplo", diplo_act)
    else:
        if people <= 22:
            internal = "relief"
        elif 23 <= people <= 34 and money >= 10:
            internal = "smallrelief"
        elif diplo < 100:
            internal = "levy"
        elif people < 50:
            internal = "audit"
        else:
            internal = "tax"
        military = "privateer" if turn >= 21 else "stock"  # v2.4-p21 unlock T21
        diplo_act = "probe" if diplo < 100 else "arms"
        out["internal"] = pick("internal", internal)
        out["military"] = pick("military", military)
        out["diplo"] = pick("diplo", diplo_act)

    out["chart"] = bool(coast >= 3 and clues >= 2 and not chart_used
                        and army < 100)

    # Cards (turn numbers are the v2.3-149 spec; strategies do not import sim).
    if turn == 91:
        if coast + (1 if out["military"] == "fort" else 0) >= 3:
            out["prisoner"] = True
    if turn == 95 and state["prisoners_held"]:
        out["ransom"] = "refuse"
    if (92 <= turn <= 96 and state["prisoners_held"]
            and not state["ottoman_taken"]
            and money >= 15 and people >= 40):
        out["ottoman"] = True
    if (92 <= turn <= 144 and state["prisoners_held"]
            and not state["lure_armed"] and money >= 40):
        out["lure_arm"] = True
    if 21 <= turn <= 144 and state["derna"] < 4 and money >= 40:
        out["derna_reinforce"] = True
    return out
