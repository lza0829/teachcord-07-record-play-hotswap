"""无证却录放同绿即错；段徽禁录放同成画绿，教索核须未齐。"""
from app.db import 连接, 库路径
from app.modules import 教索栈


def setup_function():
    if 库路径.exists():
        库路径.unlink()
    c = 连接()
    教索栈.初始化(c)
    教索栈.清场归零(c)
    c.close()


def test_无证同绿即错():
    c = 连接()
    # 绕过热切闸直接落链与轨：无任何热切证。
    c.execute("INSERT INTO 录点链(点号,臂号,位姿摘要,序,态)"
              " VALUES('点-x','臂甲','d',1,'活')")
    c.execute("INSERT INTO 回放轨(轨号,链号,进度序,态)"
              " VALUES('轨-x','链甲',1,'放')")
    c.commit()
    核 = 教索栈.教索核(c)
    assert 核["核对位"] == "未齐", "无证却录放同绿须未齐"
    assert 核["热切同成"] is True, "无证假绿须记违规、禁画绿"
    臂 = {a["臂号"]: a for a in 核["热切臂"]}["臂甲"]
    assert 臂["有证"] is False
    assert 臂["徽"] == "无证放"
    c.close()
