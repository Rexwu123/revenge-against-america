# 打法：无牌流。稳健轮换但一张牌都不拿，验证不靠牌能不能活。
# 思路：牌是锦上添花，基本盘够硬就能熬到 1814。
import importlib.util
import os

_spec = importlib.util.spec_from_file_location(
    "_steady", os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "steady_rotation.py"))
_steady = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_steady)


def choose(state):
    out = _steady.choose(state)
    out.pop("alliance", None)
    out.pop("muskets", None)
    out.pop("prohibition", None)
    return out
