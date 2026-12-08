# 打法：火枪直冲流。联盟一到手立刻买火枪，跳过禁酒令。
# 思路：军队 +25 能正面打，禁酒那点民心不如枪实在。
import importlib.util
import os

_spec = importlib.util.spec_from_file_location(
    "_steady", os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "steady_rotation.py"))
_steady = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_steady)


def choose(state):
    out = _steady.choose(state)
    out.pop("prohibition", None)
    return out
