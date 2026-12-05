"""真双线程录放对撞：录点写窗与回放放窗同窗，须恰一方失败闭。

跑法（在 backend 目录）：
    ../backend/.venv/bin/python -I ../scripts/录放同窗对撞.py

判据：
- 两线程同起，各开各的连接，同一库。
- 成功数须恰为 1（或 0，若两方都让给先到），不得为 2。
- 失败方错码恒为「录放热切」。
- 落库后核证不得「录放同成」。
"""
import os
import sqlite3
import sys
import tempfile
import threading

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.modules import 教索栈  # noqa: E402
from app.modules.录放热切 import rec_play_gate as g  # noqa: E402

错码 = "录放热切"


def _连接(db):
    c = sqlite3.connect(db, timeout=10.0)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA busy_timeout=10000")
    return c


def 主():
    d = tempfile.mkdtemp()
    db = os.path.join(d, "对撞.db")
    c = _连接(db)
    教索栈.初始化(c)
    教索栈.清场归零(c)
    c.close()

    # 预置活点，令录/放两侧前置检查都可过，只让热切闸决定胜负。
    c = _连接(db)
    c.execute("PRAGMA foreign_keys=ON")
    教索栈.灌一撮录点(c, 3)
    c.close()

    结果 = []
    锁 = threading.Lock()
    起跑 = threading.Barrier(2)

    def 录():
        cc = _连接(db)
        try:
            起跑.wait()
            r = 教索栈.开录(cc)
        finally:
            cc.close()
        with 锁:
            结果.append(("录", r))

    def 放():
        cc = _连接(db)
        try:
            起跑.wait()
            r = 教索栈.开回放(cc)
        finally:
            cc.close()
        with 锁:
            结果.append(("放", r))

    t1 = threading.Thread(target=录)
    t2 = threading.Thread(target=放)
    t1.start()
    t2.start()
    t1.join()
    t2.join()

    成功 = [k for k, r in 结果 if r.get("ok")]
    print("=== 录放同窗对撞 ===")
    for k, r in 结果:
        print(f"{k}: ok={r.get('ok')} 错码={r.get('错码')} 理由={r.get('理由', '')}")

    c = _连接(db)
    核 = 教索栈.教索核(c)
    c.close()

    判 = []
    判.append(("成功数恰为 1", len(成功) == 1, f"成功数={len(成功)}"))
    失败方 = [r for k, r in 结果 if not r.get("ok")]
    判.append(("失败方错码固定", all(r.get("错码") == 错码 for r in 失败方),
               f"{[r.get('错码') for r in 失败方]}"))
    判.append(("落库后非录放同成", 核["热切同成"] is False, f"同成={核['热切同成']}"))

    全过 = True
    for 名, 过, 注 in 判:
        print(f"[{'PASS' if 过 else 'FAIL'}] {名}（{注}）")
        全过 = 全过 and 过
    print("结论：" + ("对撞失败闭，通过。" if 全过 else "对撞未失败闭，不通过。"))
    return 0 if 全过 else 1


if __name__ == "__main__":
    raise SystemExit(主())
