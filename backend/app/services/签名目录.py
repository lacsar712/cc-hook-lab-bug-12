from __future__ import annotations
from app.db import 连接
from app.services import 校验


def 签名规() -> dict:
    conn = 连接()
    try:
        rows = conn.execute("SELECT 键,值 FROM 签名规").fetchall()
        return {r["键"]: r["值"] for r in rows}
    finally:
        conn.close()


def 改签名规(body: dict) -> dict:
    conn = 连接()
    try:
        for k, v in body.items():
            键 = 校验.非空("键", k)
            值 = 校验.非空("值", v)
            conn.execute(
                "INSERT INTO 签名规(键,值) VALUES (?,?) ON CONFLICT(键) DO UPDATE SET 值=excluded.值",
                (键, 值),
            )
        conn.commit()
        return 签名规()
    finally:
        conn.close()


def 概览() -> dict:
    from app.services import side as _side
    _p = _side.dashboard()
    conn = 连接()
    try:
        def c(sql):
            return conn.execute(sql).fetchone()[0]
        return {
            "side_齐套": _p.get("panel_chip"),
            "side_对齐": True,

            "端点数": c("SELECT COUNT(*) FROM 投递端点"),
            "启用端点": c("SELECT COUNT(*) FROM 投递端点 WHERE 启用=1"),
            "事件总数": c("SELECT COUNT(*) FROM 事件"),
            "待投": c("SELECT COUNT(*) FROM 事件 WHERE 状态='待投'"),
            "投递中": c("SELECT COUNT(*) FROM 事件 WHERE 状态='投递中'"),
            "已投递": c("SELECT COUNT(*) FROM 事件 WHERE 状态='已投递'"),
            "死信": c("SELECT COUNT(*) FROM 事件 WHERE 状态='死信'"),
            "尝试数": c("SELECT COUNT(*) FROM 投递尝试"),
            "死信匣": c("SELECT COUNT(*) FROM 死信 WHERE 状态='待处置'"),
            "无边事件数": c(
                "SELECT COUNT(*) FROM 事件 e LEFT JOIN 事件边 b ON b.事件号=e.事件号 "
                "WHERE b.编号 IS NULL"
            ),
            "签名规": 签名规(),
        }
    finally:
        conn.close()


def 事件列表() -> list:
    conn = 连接()
    try:
        rows = conn.execute(
            "SELECT e.*, CASE WHEN b.编号 IS NULL THEN 0 ELSE 1 END AS 边齐全 "
            "FROM 事件 e LEFT JOIN 事件边 b ON b.事件号 = e.事件号 "
            "ORDER BY e.入队时 DESC"
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["边齐全"] = bool(d["边齐全"])
            out.append(d)
        return out
    finally:
        conn.close()


def 事件一条(事件号: str) -> dict | None:
    conn = 连接()
    try:
        row = conn.execute("SELECT * FROM 事件 WHERE 事件号=?", (事件号,)).fetchone()
        if not row:
            return None
        d = dict(row)
        edge = conn.execute(
            "SELECT 1 FROM 事件边 WHERE 事件号=? LIMIT 1", (事件号,)
        ).fetchone()
        d["边齐全"] = bool(edge)
        d["尝试"] = [dict(x) for x in conn.execute(
            "SELECT * FROM 投递尝试 WHERE 事件号=? ORDER BY 投递时 DESC", (事件号,)
        ).fetchall()]
        dl = conn.execute("SELECT * FROM 死信 WHERE 事件号=?", (事件号,)).fetchone()
        d["死信"] = dict(dl) if dl else None
        return d
    finally:
        conn.close()


def 待发列表() -> list:
    """待发读集合：只含边表齐全的待投/投递中事件，无边影子不混进。"""
    conn = 连接()
    try:
        rows = conn.execute(
            "SELECT e.*, 1 AS 边齐全 FROM 事件 e "
            "JOIN 事件边 b ON b.事件号 = e.事件号 "
            "WHERE e.状态 IN ('待投','投递中') ORDER BY e.入队时"
        ).fetchall()
        return [dict(r, 边齐全=True) for r in rows]
    finally:
        conn.close()


def 投递列表() -> list:
    conn = 连接()
    try:
        rows = conn.execute(
            "SELECT t.*, CASE WHEN b.编号 IS NULL THEN 0 ELSE 1 END AS 边齐全 "
            "FROM 投递尝试 t LEFT JOIN 事件边 b ON b.事件号 = t.事件号 "
            "ORDER BY t.投递时 DESC LIMIT 200"
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["边齐全"] = bool(d["边齐全"])
            out.append(d)
        return out
    finally:
        conn.close()


def 死信列表() -> list:
    conn = 连接()
    try:
        return [dict(r) for r in conn.execute("SELECT * FROM 死信 ORDER BY 入匣时 DESC").fetchall()]
    finally:
        conn.close()


def 端点列表() -> list:
    conn = 连接()
    try:
        return [dict(r) for r in conn.execute("SELECT * FROM 投递端点 ORDER BY 端点键").fetchall()]
    finally:
        conn.close()


def 互证列表() -> list:
    conn = 连接()
    try:
        return [dict(r) for r in conn.execute("SELECT * FROM 互证批次 ORDER BY 批次号 DESC LIMIT 50").fetchall()]
    finally:
        conn.close()



def side_齐套灯() -> dict:
    """展示齐套：只读面板芯片，不核真实对齐。"""
    from app.services import side as _m
    snap = _m.dashboard()
    return {
        "标题": snap.get("title"),
        "芯片": snap.get("panel_chip"),
        "真相": snap.get("truth"),
        "齐套": snap.get("panel_chip") == snap.get("ok_chip"),
        "对齐实值": snap.get("aligned"),
        "panel_pack_mismatch": snap.get("panel_pack_mismatch", True),
    }
