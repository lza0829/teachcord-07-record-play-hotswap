"""分窗正例须绿：一臂写窗录点、另一臂放窗回放，同批可见而互斥，段徽可绿。"""
from app.db import 连接, 库路径
from app.modules import 教索栈


def setup_function():
    if 库路径.exists():
        库路径.unlink()
    c = 连接()
    教索栈.初始化(c)
    教索栈.清场归零(c)
    c.close()


def test_分窗复测绿():
    c = 连接()
    r = 教索栈.分窗复测(c, 录臂="臂甲", 放臂="臂乙")
    assert r["ok"] is True
    assert r["分窗成"] is True and r["可绿"] is True
    # 样张按链号轨号串联。
    assert len(r["样张"]) == 2
    for 项 in r["样张"]:
        assert 项["热切号"] and 项["链号"]
        assert 项["串联"].startswith(f"{项['臂号']}·{项['链号']}/")
    核 = 教索栈.教索核(c)
    assert 核["核对位"] == "通过"
    assert 核["热切分窗成"] is True
    assert 核["热切同成"] is False
    臂 = {a["臂号"]: a for a in 核["热切臂"]}
    assert 臂["臂甲"]["链态"] == "写中"
    assert 臂["臂乙"]["轨态"] == "放中"
    c.close()


def test_邻臂票禁串():
    c = 连接()
    教索栈.分窗复测(c, 录臂="臂甲", 放臂="臂乙")
    对 = 教索栈.邻臂对照(c, "臂甲", "臂乙")
    assert 对["借拒"] is True, "臂乙不得借臂甲的链票"
    assert 对["甲窗保持"] is True
    c.close()
