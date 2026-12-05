"""录中点放须红：持写窗证时开回放一律失败闭，错码固定「录放热切」。"""
from app.db import 连接, 库路径
from app.modules import 教索栈


def setup_function():
    if 库路径.exists():
        库路径.unlink()
    c = 连接()
    教索栈.初始化(c)
    教索栈.清场归零(c)
    c.close()


def test_录中开回放红():
    c = 连接()
    assert 教索栈.开录(c)["ok"] is True
    assert 教索栈.灌一撮录点(c, 2)["ok"] is True
    拒 = 教索栈.开回放(c)
    assert 拒["ok"] is False
    assert 拒["错码"] == "录放热切"
    # 拒后回放中仍为 0，写窗未破。
    assert 教索栈.情概况(c)["回放中"] == 0
    assert c.execute("SELECT COUNT(*) FROM 回放轨").fetchone()[0] == 0
    # 热切核：写窗持、无同成。
    核 = 教索栈.教索核(c)
    assert 核["热切同成"] is False
    臂 = 核["热切臂"][0]
    assert 臂["有证"] is True and 臂["链态"] == "写中"
    # 读热切证可核臂号、链号、证号。
    证 = 教索栈.读热切证(c, "臂甲")
    assert 证["有证"] is True
    assert 证["当前窗"]["臂号"] == "臂甲"
    assert 证["当前窗"]["链号"] == "链甲"
    assert 证["当前窗"]["证号"]
    c.close()


def test_录中拒包固定错码():
    c = 连接()
    教索栈.开录(c)
    教索栈.灌一撮录点(c, 2)
    拒 = 教索栈.开回放(c)
    assert set(["ok", "错码", "理由", "臂号", "链号", "证号"]) <= set(拒)
    assert 拒["错码"] == "录放热切"
    c.close()
