# 打法：禁酒直冲流。联盟一到手立刻打禁酒令，跳过火枪。
# 思路：禁酒等于每回合多 1 个行动点，比 25 军队更值。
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
    return out
