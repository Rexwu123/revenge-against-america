# 打法：受贿流。稳健轮换，但 T12 收下美国贿赂（+8 金），代价是联盟链关闭。
# 思路：8 金到手是实在的，联盟慢慢再说——结果是联盟永远拿不到。
import importlib.util
import os

_spec = importlib.util.spec_from_file_location(
    "_steady", os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "steady_rotation.py"))
_steady = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_steady)


def choose(state):
    out = _steady.choose(state)
    if state["turn"] == 12:
        out["bribe"] = "accept"
    return out
