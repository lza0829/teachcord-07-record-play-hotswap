"""录放热切闸：录点写窗与回放放窗不得同成，同窗一律失败闭。

题面约束：
- 热切窗只许一种物化——录点链侧持「写窗证」，或回放轨侧持「放窗证」；双写即错。
- 录中点放、放中点录，一律失败闭，拒包固定错码「录放热切」。
- 热切证须能核：臂号、链号、轨号、证号；热切号与臂号同屏。
- 热切证砍半（半写）后禁假同成；回滚须回空，才许再开分窗。
- 邻臂热切票禁串：票按臂号归属，不得借给邻臂。
- 无证却录放同绿即错；段徽禁止录放同成画绿。

不掺「双臂落点互斥」；不收「书签占用窗」「超时钩子」进热切料袋。
关节态旁听、急停栓旁听；主写只落录点链与回放轨。
"""
from __future__ import annotations

import time
from typing import Any, Callable

错码 = "录放热切"
前缀 = "热切"

写窗 = "写窗证"
放窗 = "放窗证"
半前缀 = "半::"

DDL = """
CREATE TABLE IF NOT EXISTS 热切证 (
  证号 TEXT PRIMARY KEY,
  臂号 TEXT NOT NULL,
  链号 TEXT NOT NULL,
  轨号 TEXT,
  窗态 TEXT NOT NULL,
  态 TEXT NOT NULL,
  时 REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS 录放窗 (
  臂号 TEXT PRIMARY KEY,
  证号 TEXT NOT NULL,
  窗态 TEXT NOT NULL,
  链号 TEXT NOT NULL,
  轨号 TEXT,
  时 REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS 热切流水 (
  流水号 TEXT PRIMARY KEY,
  事件 TEXT NOT NULL,
  臂号 TEXT NOT NULL,
  链号 TEXT,
  轨号 TEXT,
  证号 TEXT,
  结果 TEXT NOT NULL,
  时 REAL NOT NULL
);
"""

# 臂号到链号的固定归属。邻臂不得借票，亦不得串链。
_臂链 = {"臂甲": "链甲", "臂乙": "链乙"}


def 初始化(c) -> None:
    c.executescript(DDL)
    c.commit()


def 清场(c) -> None:
    for 表 in ("热切证", "录放窗", "热切流水"):
        c.execute(f"DELETE FROM {表}")
    c.commit()


def _now() -> float:
    return time.time()


def 链号(臂号: str) -> str:
    return _臂链.get(臂号, f"链-{臂号}")


def 由链号(链号值: str) -> str:
    for 臂, 链 in _臂链.items():
        if 链 == 链号值:
            return 臂
    if 链号值.startswith("链"):
        return "臂" + 链号值[1:]
    return "臂甲"


def 原子(c, fn: Callable[[Any], Any]):
    """把「查窗 + 落证 + 主写」收进一个写事务。

    已有事务（如扳急停先写了回放轨）则并进去，由调用方统一提交。
    自持事务时用 BEGIN IMMEDIATE 先取写锁：双线程对撞时后到者等到
    先到者提交后再判，同窗必有一方失败闭。
    """
    自持 = not c.in_transaction
    if 自持:
        c.execute("BEGIN IMMEDIATE")
    try:
        结果 = fn(c)
    except Exception:
        if 自持:
            c.rollback()
        raise
    if 自持:
        c.commit()
    return 结果


def _流水(c, 事件: str, 臂号: str, 链号值: str | None, 轨号: str | None,
          证号: str | None, 结果: str) -> None:
    ts = _now()
    序号 = f"流水-{int(ts * 1_000_000)}-{事件}"
    n = c.execute(
        "SELECT COUNT(*) FROM 热切流水 WHERE 流水号=?", (序号,)
    ).fetchone()[0]
    if n:
        序号 = f"{序号}-{n}"
    c.execute(
        "INSERT INTO 热切流水(流水号,事件,臂号,链号,轨号,证号,结果,时)"
        " VALUES(?,?,?,?,?,?,?,?)",
        (序号, 事件, 臂号, 链号值, 轨号, 证号, 结果, ts),
    )


def _新证号(臂号: str, 窗态: str, ts: float) -> str:
    return f"{前缀}-{臂号}-{窗态}-{int(ts * 1_000_000)}"


def 记流水内(c, 事件: str, 臂号: str, 链号值: str | None = None,
             轨号: str | None = None, 证号: str | None = None,
             结果: str = "成") -> None:
    """直接写流水，供已在事务内的主链调用。"""
    _流水(c, 事件, 臂号, 链号值, 轨号, 证号, 结果)


def 记流水(c, 事件: str, 臂号: str, 链号值: str | None = None,
           轨号: str | None = None, 证号: str | None = None,
           结果: str = "成") -> None:
    """自带事务写流水，供事务外调用。"""
    原子(c, lambda cc: _流水(
        cc, 事件, 臂号, 链号值, 轨号, 证号, 结果))


def 读窗(c, 臂号: str) -> dict | None:
    """读某臂当前热切窗；闭窗（无行）返回 None。"""
    行 = c.execute("SELECT * FROM 录放窗 WHERE 臂号=?", (臂号,)).fetchone()
    if not 行:
        return None
    证 = c.execute("SELECT * FROM 热切证 WHERE 证号=?", (行["证号"],)).fetchone()
    if not 证:
        return None
    return {
        "证号": 证["证号"],
        "臂号": 证["臂号"],
        "链号": 证["链号"],
        "轨号": 证["轨号"],
        "窗态": 证["窗态"],
        "态": 证["态"],
    }


def 读热切证(c, 臂号: str | None = None) -> list[dict]:
    if 臂号 is None:
        rows = c.execute("SELECT * FROM 热切证 ORDER BY 时").fetchall()
    else:
        rows = c.execute(
            "SELECT * FROM 热切证 WHERE 臂号=? ORDER BY 时", (臂号,)
        ).fetchall()
    return [dict(r) for r in rows]


def 持放窗臂(c) -> list[str]:
    """列出当前持放窗（含半截放窗）的臂，供急停收放窗。"""
    行 = c.execute("SELECT 臂号,窗态 FROM 录放窗").fetchall()
    return [r["臂号"] for r in 行
            if (r["窗态"] or "").replace(半前缀, "") == 放窗]


def 持写窗臂(c) -> list[str]:
    """列出当前持写窗（含半截写窗）的臂。"""
    行 = c.execute("SELECT 臂号,窗态 FROM 录放窗").fetchall()
    return [r["臂号"] for r in 行
            if (r["窗态"] or "").replace(半前缀, "") == 写窗]


def 急停收放窗内(cc, 臂号: str) -> dict:
    """事务内：急停打断时把该臂放窗证置「急停」并回空。"""
    窗 = 读窗(cc, 臂号)
    if 窗 is None:
        return {"臂号": 臂号, "已收": False}
    cc.execute("UPDATE 热切证 SET 态='急停',窗态=?,时=? WHERE 证号=?",
               (窗["窗态"], _now(), 窗["证号"]))
    cc.execute("DELETE FROM 录放窗 WHERE 臂号=?", (臂号,))
    _流水(cc, "急停收放窗", 臂号, 窗["链号"], 窗["轨号"], 窗["证号"], "回空")
    return {"臂号": 臂号, "已收": True, "证号": 窗["证号"]}


def 拒包(理由: str, 臂号: str | None = None,
         链号值: str | None = None, 轨号: str | None = None,
         证号: str | None = None) -> dict:
    """同窗失败的固定拒包：错码恒为「录放热切」。"""
    包 = {"ok": False, "错码": 错码, "理由": 理由}
    if 臂号 is not None:
        包.update({"臂号": 臂号, "链号": 链号值, "轨号": 轨号, "证号": 证号})
    return 包


def _记拒(c, 事件: str, 臂号: str, 链号值: str | None,
          轨号: str | None) -> None:
    """串链/借票此类无窗拒，也要留流水；结果恒为固定错码。"""
    原子(c, lambda cc: _流水(
        cc, 事件, 臂号, 链号值, 轨号, None, 错码))


def _取窗(cc, 臂号: str, 须窗态: str, 链: str,
          轨号: str | None, 事件: str) -> dict:
    """在事务内取窗：同型复用，异型或半写一律失败闭。"""
    if 须窗态 not in (写窗, 放窗):
        raise ValueError(f"未知窗态:{须窗态}")
    窗 = 读窗(cc, 臂号)
    if 窗 is not None:
        if 窗["窗态"].startswith(半前缀):
            _流水(cc, f"{事件}拒", 臂号, 链, 轨号, 窗["证号"], 错码)
            return 拒包(f"{臂号} 热切证半写未回空：{窗['证号']}",
                        臂号, 链, 轨号, 窗["证号"])
        if 窗["窗态"] != 须窗态:
            _流水(cc, f"{事件}拒", 臂号, 链, 轨号, 窗["证号"], 错码)
            return 拒包(
                f"{臂号} 已持{窗['窗态']} {窗['证号']}，同窗禁{须窗态}",
                臂号, 链, 轨号, 窗["证号"])
        # 同型复用：放窗换轨时把证号上的轨号更新到新轨。
        if 轨号 is not None and 窗["轨号"] != 轨号:
            cc.execute("UPDATE 热切证 SET 轨号=?,时=? WHERE 证号=?",
                       (轨号, _now(), 窗["证号"]))
            cc.execute("UPDATE 录放窗 SET 轨号=?,时=? WHERE 臂号=?",
                       (轨号, _now(), 臂号))
            _流水(cc, f"{事件}复用", 臂号, 链, 轨号, 窗["证号"], "持")
        return {"ok": True, "证号": 窗["证号"], "臂号": 臂号, "链号": 链,
                "轨号": 轨号 if 轨号 is not None else 窗["轨号"],
                "窗态": 须窗态, "新建": False}

    ts = _now()
    证号 = _新证号(臂号, 须窗态, ts)
    cc.execute(
        "INSERT INTO 热切证(证号,臂号,链号,轨号,窗态,态,时)"
        " VALUES(?,?,?,?,?,?,?)",
        (证号, 臂号, 链, 轨号, 须窗态, "持", ts),
    )
    cc.execute(
        "INSERT INTO 录放窗(臂号,证号,窗态,链号,轨号,时) VALUES(?,?,?,?,?,?)",
        (臂号, 证号, 须窗态, 链, 轨号, ts),
    )
    _流水(cc, 事件, 臂号, 链, 轨号, 证号, "持")
    return {"ok": True, "证号": 证号, "臂号": 臂号, "链号": 链,
            "轨号": 轨号, "窗态": 须窗态, "新建": True}


def _收窗内(cc, 臂号: str, 证号: str | None, 事件: str) -> dict:
    """事务内收窗：证置「收」，窗行删除（回空）。"""
    窗 = 读窗(cc, 臂号)
    if 窗 is None:
        return {"ok": True, "臂号": 臂号, "回空": True, "已收": False}
    if 证号 and 窗["证号"] != 证号:
        return 拒包(f"证号不符：窗持 {窗['证号']}", 臂号, 窗["链号"],
                    窗["轨号"], 窗["证号"])
    cc.execute("UPDATE 热切证 SET 态='收',时=? WHERE 证号=?",
               (_now(), 窗["证号"]))
    cc.execute("DELETE FROM 录放窗 WHERE 臂号=?", (臂号,))
    _流水(cc, 事件, 臂号, 窗["链号"], 窗["轨号"], 窗["证号"], "回空")
    return {"ok": True, "臂号": 臂号, "回空": True,
            "已收": True, "证号": 窗["证号"]}


def 取写窗(c, 臂号: str = "臂甲", 链号值: str | None = None,
           事件: str = "开录窗") -> dict:
    """录点链侧物化：取「写窗证」。已有放窗即同窗失败闭。"""
    链 = 链号值 or 链号(臂号)
    期望链 = 链号(臂号)
    if 链 != 期望链:
        _记拒(c, f"{事件}拒", 臂号, 链, None)
        return 拒包(f"链 {链} 不归 {臂号}（应 {期望链}），邻臂串链禁",
                    臂号, 链, None, None)
    return 原子(c, lambda cc: _取窗(cc, 臂号, 写窗, 链, None, 事件))


def 取放窗(c, 臂号: str = "臂甲", 链号值: str | None = None,
           轨号: str | None = None, 事件: str = "开放窗") -> dict:
    """回放轨侧物化：取「放窗证」。已有写窗即同窗失败闭。"""
    链 = 链号值 or 链号(臂号)
    期望链 = 链号(臂号)
    if 链 != 期望链:
        _记拒(c, f"{事件}拒", 臂号, 链, 轨号)
        return 拒包(f"链 {链} 不归 {臂号}（应 {期望链}），邻臂串链禁",
                    臂号, 链, 轨号, None)
    return 原子(c, lambda cc: _取窗(cc, 臂号, 放窗, 链, 轨号, 事件))


def 开录窗(c, 臂号: str = "臂甲", 链号值: str | None = None,
          事件: str = "开录窗") -> dict:
    """录制会话拉起：持写窗证，直到收窗 / 半写回滚。"""
    return 取写窗(c, 臂号, 链号值, 事件)


def 开放窗(c, 臂号: str = "臂甲", 链号值: str | None = None,
           轨号: str | None = None, 事件: str = "开放窗") -> dict:
    """回放会话拉起：持放窗证，直到收窗 / 急停。"""
    return 取放窗(c, 臂号, 链号值, 轨号, 事件)


def 收窗(c, 臂号: str = "臂甲", 证号: str | None = None,
         事件: str = "收窗") -> dict:
    """正常收窗：证置「收」，窗行删除（回空）。"""
    return 原子(c, lambda cc: _收窗内(cc, 臂号, 证号, 事件))


def 半写(c, 臂号: str = "臂甲") -> dict:
    """半写热切证：证态砍半、窗态记半，主写未落全。

    半写后窗仍在但为「半」态，禁假同成：须先回滚，才许开分窗。
    """
    窗 = 读窗(c, 臂号)
    if 窗 is None:
        return 拒包(f"{臂号} 无窗可半写", 臂号, None, None, None)

    def _做(cc):
        半态 = f"{半前缀}{窗['窗态']}"
        cc.execute("UPDATE 热切证 SET 态='半',窗态=?,时=? WHERE 证号=?",
                   (半态, _now(), 窗["证号"]))
        cc.execute("UPDATE 录放窗 SET 窗态=?,时=? WHERE 臂号=?",
                   (半态, _now(), 臂号))
        _流水(cc, "半写", 臂号, 窗["链号"], 窗["轨号"], 窗["证号"], "半")
        return {"ok": True, "臂号": 臂号, "证号": 窗["证号"],
                "链号": 窗["链号"], "轨号": 窗["轨号"],
                "窗态": 半态, "半写": True}

    return 原子(c, _做)


def 回滚(c, 臂号: str = "臂甲") -> dict:
    """半写回滚，回空：证置「废」，窗行删；放窗回滚同时停其回放轨。"""
    窗 = 读窗(c, 臂号)
    if 窗 is None:
        return {"ok": True, "臂号": 臂号, "回空": True, "已滚": False}

    def _做(cc):
        cc.execute("UPDATE 热切证 SET 态='废',时=? WHERE 证号=?",
                   (_now(), 窗["证号"]))
        cc.execute("DELETE FROM 录放窗 WHERE 臂号=?", (臂号,))
        if 窗["窗态"].replace(半前缀, "") == 放窗:
            # 主写收口：半截放窗回滚时把在放轨停下，避免无证放。
            cc.execute("UPDATE 回放轨 SET 态='停' WHERE 链号=? AND 态='放'",
                       (窗["链号"],))
        _流水(cc, "回滚", 臂号, 窗["链号"], 窗["轨号"], 窗["证号"], "回空")
        return {"ok": True, "臂号": 臂号, "回空": True,
                "已滚": True, "证号": 窗["证号"]}

    return 原子(c, _做)


def 核证(c, 臂号: str | None = None) -> dict:
    """教索核用：列臂号、热切证有无、链态、轨态，并判可绿 / 同成。"""
    臂集 = [臂号] if 臂号 else list(_臂链)
    出 = {}
    违规 = False
    写臂: list[str] = []
    放臂: list[str] = []
    for 臂 in 臂集:
        窗 = 读窗(c, 臂)
        链 = 链号(臂)
        有证 = 窗 is not None
        窗态 = 窗["窗态"] if 窗 else None
        半写中 = bool(窗态 and 窗态.startswith(半前缀))
        净态 = (窗态 or "").replace(半前缀, "")
        写中 = 有证 and 净态 == 写窗
        放中 = 有证 and 净态 == 放窗
        if 写中:
            写臂.append(臂)
        if 放中:
            放臂.append(臂)
        # 主写旁证：录点活看链表，回放中看轨表。
        录点活 = c.execute(
            "SELECT COUNT(*) FROM 录点链 WHERE 臂号=? AND 态='活'", (臂,)
        ).fetchone()[0]
        回放中 = c.execute(
            "SELECT COUNT(*) FROM 回放轨 WHERE 链号=? AND 态='放'", (链,)
        ).fetchone()[0]
        # 链态 / 轨态按热切窗判；无证却在放记作「放(无证)」。
        链态 = "写中" if 写中 else "歇"
        if 放中:
            轨态 = "放中"
        elif 回放中 > 0:
            轨态 = "放(无证)"
        else:
            轨态 = "歇"
        无证放 = 回放中 > 0 and not 放中
        同成 = 写中 and 回放中 > 0
        if 半写中:
            徽 = "半写未回空"
        elif 无证放:
            徽 = "无证放"
        elif 同成:
            徽 = "录放同成"
        elif 写中:
            徽 = "写窗"
        elif 放中:
            徽 = "放窗"
        else:
            徽 = "空"
        坏 = 徽 in ("半写未回空", "无证放", "录放同成")
        if 坏:
            违规 = True
        出[臂] = {
            "臂号": 臂, "链号": 链,
            "证号": 窗["证号"] if 窗 else None,
            "轨号": 窗["轨号"] if 窗 else None,
            "窗态": 窗态,
            "有证": 有证,
            "链态": 链态, "轨态": 轨态,
            "录点活": 录点活, "回放中": 回放中,
            "徽": 徽, "可绿": not 坏,
        }
    分窗成 = bool(写臂) and bool(放臂) and not 违规
    return {"违规": 违规, "可绿": not 违规, "分窗成": 分窗成,
            "写臂": 写臂, "放臂": 放臂, "臂": 出}


def 分窗样张(c) -> dict:
    """分窗可成样张：按链号轨号串联，逐臂取证。"""
    核 = 核证(c)
    样 = []
    for 臂, 项 in 核["臂"].items():
        if not 项["有证"]:
            continue
        链轨 = f"{项['链号']}/{项['轨号'] or '—'}"
        样.append({
            "臂号": 臂,
            "热切号": 项["证号"],
            "窗态": 项["窗态"],
            "链号": 项["链号"],
            "轨号": 项["轨号"],
            "串联": f"{臂}·{链轨}·{项['证号']}",
        })
    return {"样张": 样, "分窗成": 核["分窗成"], "可绿": 核["可绿"]}


def 导出流水(c, 臂号: str | None = None) -> list[dict]:
    if 臂号 is None:
        rows = c.execute("SELECT * FROM 热切流水 ORDER BY 时").fetchall()
    else:
        rows = c.execute(
            "SELECT * FROM 热切流水 WHERE 臂号=? ORDER BY 时", (臂号,)
        ).fetchall()
    return [dict(r) for r in rows]


def 邻臂对照(c, 臂甲: str = "臂甲", 臂乙: str = "臂乙") -> dict:
    """邻臂对照：臂甲的票不得借给臂乙，臂甲窗不受臂乙动作影响。"""
    甲窗 = 读窗(c, 臂甲)
    借链 = 链号(臂甲)
    借 = 取放窗(c, 臂乙, 链号值=借链, 轨号="轨-借")
    甲窗后 = 读窗(c, 臂甲)
    保持 = (甲窗 and 甲窗后 and 甲窗["证号"] == 甲窗后["证号"]) or (
        甲窗 is None and 甲窗后 is None)
    return {
        "臂甲证": 甲窗["证号"] if 甲窗 else None,
        "借链": 借,
        "借拒": 借["ok"] is False and 借.get("错码") == 错码,
        "甲窗保持": 保持,
    }
