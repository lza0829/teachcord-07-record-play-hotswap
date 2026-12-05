"""热切证半写：砍半后禁假同成，回滚回空，回空后许再开分窗。

跑法（在 backend 目录）：
    ../backend/.venv/bin/python -I ../scripts/热切证半写.py

判据：
- 持放窗证时半写，窗态记「半::」，证态记「半」。
- 半写中再开录须失败闭，错码「录放热切」，禁假同成。
- 半写中教索核须「未齐」，段徽「半写未回空」。
- 回滚后回空（窗行删），在放轨被停，禁无证放。
- 回空后开录成功，取新证可核。
"""
import os
import sqlite3
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.modules import 教索栈  # noqa: E402
from app.modules.录放热切 import rec_play_gate as g  # noqa: E402


def _连接(db):
    c = sqlite3.connect(db)
    c.row_factory = sqlite3.Row
    return c


def 主():
    d = tempfile.mkdtemp()
    db = os.path.join(d, "半写.db")
    c = _连接(db)
    教索栈.初始化(c)
    教索栈.清场归零(c)
    教索栈.灌一撮录点(c, 2)
    开 = 教索栈.开回放(c)
    print("=== 热切证半写 ===")
    print(f"开回放：ok={开.get('ok')} 证号={开.get('证号')}")

    半 = 教索栈.半写热切(c, "臂甲")
    print(f"半写：窗态={半.get('窗态')} 证号={半.get('证号')}")

    半写中 = 教索栈.开录(c)
    print(f"半写中开录：ok={半写中.get('ok')} 错码={半写中.get('错码')}")

    核 = 教索栈.教索核(c)
    臂 = {a["臂号"]: a for a in 核["热切臂"]}["臂甲"]

    判 = []
    判.append(("半写窗态记半", 半.get("ok") and 半["窗态"].startswith(g.半前缀),
               f"{半.get('窗态')}"))
    判.append(("半写中禁假同成", 半写中.get("ok") is False and 半写中.get("错码") == g.错码,
               f"{半写中.get('错码')}"))
    判.append(("教索核未齐", 核["核对位"] == "未齐", f"{核['核对位']}"))
    判.append(("段徽半写未回空", 臂["徽"] == "半写未回空", f"{臂['徽']}"))

    滚 = 教索栈.回滚热切(c, "臂甲")
    回空 = g.读窗(c, "臂甲") is None
    放中 = 教索栈.情概况(c)["回放中"]
    print(f"回滚：ok={滚.get('ok')} 回空={滚.get('回空')} 在放轨={放中}")
    判.append(("回滚回空", 滚.get("ok") and 回空, f"回空={回空}"))
    判.append(("回滚停无证放", 放中 == 0, f"在放轨={放中}"))

    再 = 教索栈.开录(c)
    证 = 教索栈.读热切证(c, "臂甲")
    print(f"回空后开录：ok={再.get('ok')} 证号={再.get('证号')}")
    判.append(("回空后许再开分窗", 再.get("ok") and 证["有证"] and
               证["当前窗"]["窗态"] == g.写窗, f"{证['当前窗']}"))

    全过 = True
    for 名, 过, 注 in 判:
        print(f"[{'PASS' if 过 else 'FAIL'}] {名}（{注}）")
        全过 = 全过 and 过
    print("结论：" + ("半写回空，通过。" if 全过 else "半写未回空，不通过。"))
    return 0 if 全过 else 1


if __name__ == "__main__":
    raise SystemExit(主())
