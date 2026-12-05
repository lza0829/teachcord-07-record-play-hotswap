"""放中点录须红：持放窗证时录点主写一律失败闭，错码固定「录放热切」。"""
from app.db import 连接, 库路径
from app.modules import 教索栈


def setup_function():
    if 库路径.exists():
        库路径.unlink()
    c = 连接()
    教索栈.初始化(c)
    教索栈.清场归零(c)
    c.close()


def test_放中灌点红():
    c = 连接()
    assert 教索栈.灌一撮录点(c, 3)["ok"] is True
    r = 教索栈.开回放(c)
    assert r["ok"] is True and r["证号"]
    before = c.execute("SELECT COUNT(*) FROM 录点链").fetchone()[0]
    拒 = 教索栈.灌一撮录点(c, 2)
    assert 拒["ok"] is False and 拒["错码"] == "录放热切"
    after = c.execute("SELECT COUNT(*) FROM 录点链").fetchone()[0]
    assert after == before, "同窗失败闭须整撮不落，链不得半增"
    # 回放轨不受损。
    assert 教索栈.情概况(c)["回放中"] == 1
    c.close()


def test_放中开录红():
    c = 连接()
    教索栈.灌一撮录点(c, 2)
    教索栈.开回放(c)
    拒 = 教索栈.开录(c)
    assert 拒["ok"] is False and 拒["错码"] == "录放热切"
    assert 教索栈.读热切证(c, "臂甲")["当前窗"]["窗态"] == "放窗证"
    c.close()
