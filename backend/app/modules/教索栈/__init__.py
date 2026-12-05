"""教索主链：示教录点 → 回放 → 急停互锁 → 围栏核证。"""
from __future__ import annotations

import hashlib
import time
from typing import Any

from app.modules.录放热切 import rec_play_gate as 热切闸


DDL = """
CREATE TABLE IF NOT EXISTS 录点链 (
  点号 TEXT PRIMARY KEY,
  臂号 TEXT NOT NULL,
  位姿摘要 TEXT NOT NULL,
  序 INTEGER NOT NULL,
  态 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 回放轨 (
  轨号 TEXT PRIMARY KEY,
  链号 TEXT NOT NULL,
  进度序 INTEGER NOT NULL,
  态 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 急停栓 (
  栓号 TEXT PRIMARY KEY,
  态 TEXT NOT NULL,
  时 REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS 围栏区 (
  区号 TEXT PRIMARY KEY,
  名 TEXT NOT NULL,
  边界摘要 TEXT NOT NULL,
  态 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 关节态 (
  臂号 TEXT PRIMARY KEY,
  当前摘要 TEXT NOT NULL,
  更新时 REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS 传感册 (
  传感号 TEXT PRIMARY KEY,
  臂号 TEXT NOT NULL,
  读数摘要 TEXT NOT NULL,
  时 REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS 回放账 (
  账号 TEXT PRIMARY KEY,
  轨号 TEXT NOT NULL,
  结果 TEXT NOT NULL,
  时 REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS 空桩 (
  名 TEXT PRIMARY KEY,
  说明 TEXT NOT NULL,
  态 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 半截脏 (
  键 TEXT PRIMARY KEY,
  脏 INTEGER NOT NULL
);
"""


def 初始化(c) -> None:
    c.executescript(DDL)
    热切闸.初始化(c)
    c.commit()


def _now() -> float:
    return time.time()


def _摘要(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:16]


def 清场归零(c) -> dict:
    for t in ("录点链", "回放轨", "围栏区", "关节态", "传感册", "回放账", "半截脏"):
        c.execute(f"DELETE FROM {t}")
    c.execute("DELETE FROM 急停栓")
    c.execute("INSERT INTO 急停栓(栓号,态,时) VALUES(?,?,?)", ("栓甲", "松", _now()))
    c.execute(
        "INSERT INTO 围栏区(区号,名,边界摘要,态) VALUES(?,?,?,?)",
        ("区甲", "作业围栏", _摘要("fence-A"), "开"),
    )
    for 臂, 家 in (("臂甲", "home"), ("臂乙", "home")):
        c.execute(
            "INSERT INTO 关节态(臂号,当前摘要,更新时) VALUES(?,?,?)",
            (臂, _摘要(家), _now()),
        )
    c.execute(
        "INSERT INTO 传感册(传感号,臂号,读数摘要,时) VALUES(?,?,?,?)",
        ("感甲", "臂甲", _摘要("0"), _now()),
    )
    c.execute("DELETE FROM 半截脏")
    c.execute("INSERT INTO 半截脏(键,脏) VALUES('录点',0)")
    热切闸.清场(c)
    c.commit()
    return {"ok": True, "急停": "松", "围栏": 1}


def 开录(c, 臂号: str = "臂甲") -> dict:
    """录点链侧拉起：持写窗证。回放窗在则同窗失败闭。"""
    栓 = c.execute("SELECT 态 FROM 急停栓 WHERE 栓号='栓甲'").fetchone()
    if 栓 and 栓["态"] == "扳":
        return {"ok": False, "错码": "急停已扳"}
    栏 = c.execute("SELECT 态 FROM 围栏区 WHERE 区号='区甲'").fetchone()
    if 栏 and 栏["态"] != "开":
        return {"ok": False, "错码": "围栏已封"}
    窗 = 热切闸.开录窗(c, 臂号)
    if not 窗["ok"]:
        return 窗
    return {**窗, "会话": "录", "臂号": 臂号}


def 关录(c, 臂号: str = "臂甲") -> dict:
    """录点链侧收窗：写窗证置收、回空。"""
    窗 = 热切闸.读窗(c, 臂号)
    if 窗 is None or 窗["窗态"].replace(热切闸.半前缀, "") != 热切闸.写窗:
        return {"ok": False, "错码": "录放热切", "理由": f"{臂号} 无写窗"}
    热切闸.收窗(c, 臂号, 事件="关录")
    return {"ok": True, "臂号": 臂号, "会话": "录收"}


def 灌一撮录点(c, 条数: int = 3) -> dict:
    """录点主写一撮：以瞬时写窗证落点，落完即收窗。

    放窗在（回放中）则同窗失败闭；整撮与取/收证同一事务，回放不受损。
    """
    n = max(1, min(条数, 6))

    def _做(cc):
        窗 = 热切闸.取写窗(cc, "臂甲", 事件="灌录点")
        if not 窗["ok"]:
            return 窗
        自建 = 窗.get("新建", False)
        ts = _now()
        基 = int(ts * 1_000_000)
        出 = []
        for i in range(n):
            点号 = f"点-{基}-{i}"
            摘要 = _摘要(f"pose-{i}-{ts}")
            cc.execute(
                "INSERT INTO 录点链(点号,臂号,位姿摘要,序,态) VALUES(?,?,?,?,?)",
                (点号, "臂甲", 摘要, i + 1, "活"),
            )
            cc.execute(
                "UPDATE 关节态 SET 当前摘要=?,更新时=? WHERE 臂号=?",
                (摘要, ts, "臂甲"),
            )
            出.append({"点号": 点号, "序": i + 1})
        热切闸.记流水内(cc, "灌录点", "臂甲", 热切闸.链号("臂甲"),
                        None, 窗["证号"], f"成{n}")
        if 自建:
            # 只收本撮自建的瞬时写窗；复用开录窗则保持开窗。
            热切闸.收窗(cc, "臂甲", 事件="灌录点收")
        return {"ok": True, "行": 出, "证号": 窗["证号"], "续开录": not 自建}

    return 热切闸.原子(c, _做)


def 开回放(c) -> dict:
    """回放轨侧拉起：以放窗证落轨。

    录点写窗在（录中）则同窗失败闭；取放窗证与落轨同一事务。
    """

    def _做(cc):
        栓 = cc.execute("SELECT 态 FROM 急停栓 WHERE 栓号='栓甲'").fetchone()
        if 栓 and 栓["态"] == "扳":
            return {"ok": False, "错码": "急停已扳"}
        点 = cc.execute(
            "SELECT COUNT(*) FROM 录点链 WHERE 臂号='臂甲' AND 态='活'"
        ).fetchone()[0]
        if 点 == 0:
            return {"ok": False, "错码": "无活录点"}
        栏 = cc.execute("SELECT 态 FROM 围栏区 WHERE 区号='区甲'").fetchone()
        if 栏 and 栏["态"] != "开":
            return {"ok": False, "错码": "围栏已封"}
        ts = _now()
        轨号 = f"轨-{int(ts * 1_000_000)}"
        窗 = 热切闸.取放窗(cc, "臂甲", 轨号=轨号, 事件="开回放")
        if not 窗["ok"]:
            return 窗
        cc.execute("UPDATE 回放轨 SET 态='停' WHERE 态='放'")
        cc.execute(
            "INSERT INTO 回放轨(轨号,链号,进度序,态) VALUES(?,?,?,?)",
            (轨号, "链甲", 点, "放"),
        )
        cc.execute(
            "INSERT INTO 回放账(账号,轨号,结果,时) VALUES(?,?,?,?)",
            (f"账-{轨号}", 轨号, "放成", ts),
        )
        热切闸.记流水内(cc, "开回放", "臂甲", "链甲", 轨号,
                        窗["证号"], "放成")
        return {"ok": True, "轨号": 轨号, "进度序": 点,
                "证号": 窗["证号"], "臂号": 窗["臂号"],
                "链号": 窗["链号"]}

    return 热切闸.原子(c, _做)


def 扳急停(c) -> dict:
    ts = _now()

    def _做(cc):
        cc.execute("UPDATE 急停栓 SET 态=?,时=? WHERE 栓号='栓甲'", ("扳", ts))
        for 臂 in 热切闸.持放窗臂(cc):
            热切闸.急停收放窗内(cc, 臂)
        放 = cc.execute("SELECT 轨号 FROM 回放轨 WHERE 态='放'").fetchall()
        for row in 放:
            cc.execute("UPDATE 回放轨 SET 态='停' WHERE 轨号=?", (row["轨号"],))
            cc.execute(
                "INSERT INTO 回放账(账号,轨号,结果,时) VALUES(?,?,?,?)",
                (f"账-急-{row['轨号']}-{int(ts)}", row["轨号"], "急停打断", ts),
            )
        return {"ok": True, "急停": "扳", "打断轨": len(放)}

    return 热切闸.原子(c, _做)


def 松急停(c) -> dict:
    c.execute("UPDATE 急停栓 SET 态=?,时=? WHERE 栓号='栓甲'", ("松", _now()))
    c.commit()
    return {"ok": True, "急停": "松"}


def 半截录点(c) -> dict:
    c.execute("UPDATE 半截脏 SET 脏=1 WHERE 键='录点'")
    c.commit()
    return {"ok": True, "半截脏": True}


def 教索核(c) -> dict:
    活点 = c.execute("SELECT COUNT(*) FROM 录点链 WHERE 态='活'").fetchone()[0]
    放中 = c.execute("SELECT COUNT(*) FROM 回放轨 WHERE 态='放'").fetchone()[0]
    栓 = c.execute("SELECT 态 FROM 急停栓 WHERE 栓号='栓甲'").fetchone()
    急停态 = 栓["态"] if 栓 else "松"
    栏 = c.execute("SELECT 态 FROM 围栏区 WHERE 区号='区甲'").fetchone()
    围栏态 = 栏["态"] if 栏 else "开"
    脏 = c.execute("SELECT 脏 FROM 半截脏 WHERE 键='录点'").fetchone()
    半截脏 = bool(脏 and 脏[0])
    急停松 = 急停态 == "松"
    围栏开 = 围栏态 == "开"
    # 热切核：列臂号、热切证有无、链态、轨态；同成 / 无证放 / 半写即未齐。
    热切 = 热切闸.核证(c)
    # 急停扳起时允许无放中；半截脏则未齐；热切违规则未齐。
    核对位 = "通过" if (
        not 半截脏 and 围栏开 and not 热切["违规"]
        and (急停松 or 放中 == 0)
    ) else "未齐"
    return {
        "核对位": 核对位,
        "录点活": 活点,
        "回放中": 放中,
        "急停态": 急停态,
        "围栏态": 围栏态,
        "半截脏": 半截脏,
        "急停松": 急停松,
        "围栏开": 围栏开,
        "热切同成": 热切["违规"],
        "热切分窗成": 热切["分窗成"],
        "热切可绿": 热切["可绿"],
        "热切臂": [{
            "臂号": 项["臂号"],
            "链号": 项["链号"],
            "证号": 项["证号"],
            "轨号": 项["轨号"],
            "有证": 项["有证"],
            "链态": 项["链态"],
            "轨态": 项["轨态"],
            "徽": 项["徽"],
        } for 项 in 热切["臂"].values()],
    }


def 半写热切(c, 臂号: str = "臂甲") -> dict:
    return 热切闸.半写(c, 臂号)


def 回滚热切(c, 臂号: str = "臂甲") -> dict:
    return 热切闸.回滚(c, 臂号)


def 读热切证(c, 臂号: str | None = None) -> dict:
    窗 = 热切闸.读窗(c, 臂号 or "臂甲")
    return {
        "有证": 窗 is not None,
        "证": 热切闸.读热切证(c, 臂号),
        "当前窗": 窗,
    }


def 分窗复测(c, 录臂: str = "臂甲", 放臂: str = "臂乙") -> dict:
    """分窗可成正例：一臂持写窗录点、另一臂持放窗回放，同批可见而互斥。

    先清两臂残留热切窗、停在放轨，再落链号轨号串联样张并核绿。
    邻臂不串：票只归本臂各自链号。
    """
    def _做(cc):
        for 臂 in (录臂, 放臂):
            if 热切闸.读窗(cc, 臂) is not None:
                热切闸.收窗(cc, 臂, 事件="复测前收窗")
            cc.execute("UPDATE 回放轨 SET 态='停' WHERE 链号=? AND 态='放'",
                       (热切闸.链号(臂),))
        ts = _now()
        基 = int(ts * 1_000_000)
        # 录臂：持写窗并落活点（写中保留，作正面持写窗）。
        写 = 热切闸.开录窗(cc, 录臂, 事件="复测录窗")
        if not 写["ok"]:
            return {"ok": False, **写}
        for i in range(2):
            摘要 = _摘要(f"split-R-{i}-{ts}")
            cc.execute(
                "INSERT INTO 录点链(点号,臂号,位姿摘要,序,态)"
                " VALUES(?,?,?,?,?)",
                (f"点-{基}-R{i}", 录臂, 摘要, i + 1, "活"),
            )
            cc.execute(
                "UPDATE 关节态 SET 当前摘要=?,更新时=? WHERE 臂号=?",
                (摘要, ts, 录臂),
            )
        # 放臂：先以瞬时写窗铺点并收，再持放窗落轨（放中保留）。
        铺 = 热切闸.取写窗(cc, 放臂, 事件="复测铺点")
        if not 铺["ok"]:
            return {"ok": False, **铺}
        for i in range(2):
            摘要 = _摘要(f"split-P-{i}-{ts}")
            cc.execute(
                "INSERT INTO 录点链(点号,臂号,位姿摘要,序,态)"
                " VALUES(?,?,?,?,?)",
                (f"点-{基}-P{i}", 放臂, 摘要, i + 1, "活"),
            )
            cc.execute(
                "UPDATE 关节态 SET 当前摘要=?,更新时=? WHERE 臂号=?",
                (摘要, ts, 放臂),
            )
        热切闸.收窗(cc, 放臂, 事件="复测铺点收")
        轨号 = f"轨-{基}-分窗"
        放 = 热切闸.取放窗(cc, 放臂, 轨号=轨号, 事件="复测放窗")
        if not 放["ok"]:
            return {"ok": False, **放}
        cc.execute(
            "INSERT INTO 回放轨(轨号,链号,进度序,态) VALUES(?,?,?,?)",
            (轨号, 热切闸.链号(放臂), 2, "放"),
        )
        热切闸.记流水内(cc, "分窗复测", 放臂, 热切闸.链号(放臂),
                        轨号, 放["证号"], "放成")
        样 = 热切闸.分窗样张(cc)
        return {
            "ok": True, "录臂": 录臂, "放臂": 放臂,
            "录窗证": 写["证号"], "放窗证": 放["证号"], "轨号": 轨号,
            "样张": 样["样张"], "分窗成": 样["分窗成"],
            "可绿": 样["可绿"],
        }

    return 热切闸.原子(c, _做)


def 邻臂对照(c, 臂甲: str = "臂甲", 臂乙: str = "臂乙") -> dict:
    return 热切闸.邻臂对照(c, 臂甲, 臂乙)


def 导出热切流水(c, 臂号: str | None = None) -> dict:
    return {"ok": True, "流水": 热切闸.导出流水(c, 臂号),
            "条数": len(热切闸.导出流水(c, 臂号))}


def 列表(c, 名: str) -> list[dict[str, Any]]:
    允许 = {
        "录点链",
        "回放轨",
        "急停栓",
        "围栏区",
        "关节态",
        "传感册",
        "回放账",
        "空桩",
        "热切证",
        "热切流水",
        "录放窗",
    }
    if 名 not in 允许:
        raise ValueError(f"未知表:{名}")
    rows = c.execute(f"SELECT * FROM {名}").fetchall()
    return [dict(r) for r in rows]


def 情概况(c) -> dict:
    return {
        "录点活": c.execute("SELECT COUNT(*) FROM 录点链 WHERE 态='活'").fetchone()[0],
        "回放中": c.execute("SELECT COUNT(*) FROM 回放轨 WHERE 态='放'").fetchone()[0],
        "急停态": (c.execute("SELECT 态 FROM 急停栓 WHERE 栓号='栓甲'").fetchone() or {"态": "松"})[
            "态"
        ],
        "围栏开": c.execute("SELECT COUNT(*) FROM 围栏区 WHERE 态='开'").fetchone()[0],
        "回放账": c.execute("SELECT COUNT(*) FROM 回放账").fetchone()[0],
        "空桩": c.execute("SELECT COUNT(*) FROM 空桩").fetchone()[0],
    }
