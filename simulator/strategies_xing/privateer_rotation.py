# FILE: privateer_rotation.py
# 打法名：私掠轮换流（v2.4 A+B）
# 思路：T1-20 走 beam 路线（tax/stock/neighbors → levy/stock/probe，T17 修
# 炮台一次）；T21+ 赚钱/赈济轮换：民心 ≤35 赈济，否则捐输（外交未满）或关税
# （外交已满）赚钱；军事 T21 起私掠巡航（+3 金，v2.4-p21 解锁提前），之前囤积；外交试探（外交
# 未满），已满走军火商兜底。卡牌全拿：T91 俘虏（岸防 ≥3）、T95 拒赎金、
# T92-96 奥斯曼援军、T92-144 沙漠诱敌（钱 ≥30）、德尔纳有钱（≥25）就补到 4。
# 适用：A+B 新经济下的均衡合理打法——钱与民心轮换，外交不硬顶。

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
        if people <= 35:
            internal = "relief"
        elif diplo < 100:
            internal = "levy"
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
            and not state["lure_armed"] and money >= 30):
        out["lure_arm"] = True
    if 21 <= turn <= 144 and state["derna"] < 4 and money >= 25:
        out["derna_reinforce"] = True
    return out
