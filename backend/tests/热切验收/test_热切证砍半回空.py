"""热切证砍半：半写后禁假同成，回滚须回空，回空后许再开分窗。"""
from app.db import 连接, 库路径
from app.modules import 教索栈
from app.modules.录放热切 import rec_play_gate as g


def setup_function():
    if 库路径.exists():
        库路径.unlink()
    c = 连接()
    教索栈.初始化(c)
    教索栈.清场归零(c)
    c.close()


def test_半写后禁假同成():
    c = 连接()
    教索栈.灌一撮录点(c, 2)
    教索栈.开回放(c)
    半 = 教索栈.半写热切(c, "臂甲")
    assert 半["ok"] is True and 半["窗态"].startswith(g.半前缀)
    # 半写中：开录须红（半写未回空），不得假同成。
    拒 = 教索栈.开录(c)
    assert 拒["ok"] is False and 拒["错码"] == "录放热切"
    核 = 教索栈.教索核(c)
    assert 核["核对位"] == "未齐"
    臂 = {a["臂号"]: a for a in 核["热切臂"]}["臂甲"]
    assert 臂["徽"] == "半写未回空"
    c.close()


def test_半写回滚回空():
    c = 连接()
    教索栈.灌一撮录点(c, 2)
    教索栈.开回放(c)
    教索栈.半写热切(c, "臂甲")
    滚 = 教索栈.回滚热切(c, "臂甲")
    assert 滚["ok"] is True and 滚["回空"] is True
    assert g.读窗(c, "臂甲") is None, "回滚须回空"
    # 放窗半截回滚须把在放轨停下，禁无证放。
    assert 教索栈.情概况(c)["回放中"] == 0
    # 回空后许再开分窗。
    assert 教索栈.开录(c)["ok"] is True
    证 = 教索栈.读热切证(c, "臂甲")
    assert 证["有证"] is True and 证["当前窗"]["窗态"] == "写窗证"
    c.close()
