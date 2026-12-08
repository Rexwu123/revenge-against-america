# 打法：只要联盟。拿部落联盟，不拿火枪和禁酒令，验证一张牌够不够。
import importlib.util
import os

_spec = importlib.util.spec_from_file_location(
    "_steady", os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "steady_rotation.py"))
_steady = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_steady)


def choose(state):
    out = _steady.choose(state)
    out.pop("muskets", None)
    out.pop("prohibition", None)
    return out
