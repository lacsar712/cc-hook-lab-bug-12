"""旁路账册：无边事件不进待发读集合，就近拒回并留痕。

工程形态（切流拒回刷轨）：
- 投递扫描只认边表齐全的事件；发现事件在、边表无行时，记入本账册并拒回；
- 账册读引用与待发读集合分离，无边事件绝不混进待发；
- 补边后可重新核入，账册置“已补边”。
"""
from __future__ import annotations
from app.db import 连接
from app.services.时间 import 此刻


def _确保表(conn) -> None:
    conn.execute(
        "CREATE TABLE IF NOT EXISTS 无边账册("
        "编号 INTEGER PRIMARY KEY AUTOINCREMENT,"
        "事件号 TEXT NOT NULL UNIQUE, 端点键 TEXT NOT NULL DEFAULT '',"
        "原因 TEXT NOT NULL DEFAULT '', 状态 TEXT NOT NULL DEFAULT '已拒回',"
        "记册时 TEXT NOT NULL)"
    )


def 拒回(事件号: str, 端点键: str = "", 原因: str = "边表无此事件") -> dict:
    """无边事件就近拒回：幂等记册，已在册则刷新原因，不报错。"""
    t = 此刻()
    conn = 连接()
    try:
        _确保表(conn)
        conn.execute(
            "INSERT INTO 无边账册(事件号,端点键,原因,状态,记册时) VALUES (?,?,?,?,?) "
            "ON CONFLICT(事件号) DO UPDATE SET 原因=excluded.原因, 状态='已拒回'",
            (事件号, 端点键, 原因, "已拒回", t),
        )
        conn.execute(
            "INSERT INTO 操作留痕(时刻,操作,事件号,详情) VALUES (?,?,?,?)",
            (t, "无边拒回", 事件号, 原因),
        )
        conn.commit()
        return dict(conn.execute(
            "SELECT * FROM 无边账册 WHERE 事件号=?", (事件号,)
        ).fetchone())
    finally:
        conn.close()


def 补边销册(事件号: str) -> dict:
    """边补齐后销册：从事件表取端点键补插边表（同事务），再把账册置已补边，重回待发。"""
    t = 此刻()
    conn = 连接()
    try:
        _确保表(conn)
        ev = conn.execute("SELECT * FROM 事件 WHERE 事件号=?", (事件号,)).fetchone()
        if not ev:
            raise ValueError("无此事件")
        existed = conn.execute(
            "SELECT 1 FROM 事件边 WHERE 事件号=?", (事件号,)
        ).fetchone()
        if not existed:
            conn.execute(
                "INSERT INTO 事件边(事件号, 端点键, 入队时) VALUES (?,?,?)",
                (事件号, ev["端点键"], t),
            )
        conn.execute(
            "UPDATE 无边账册 SET 状态='已补边' WHERE 事件号=? AND 状态='已拒回'",
            (事件号,),
        )
        conn.execute(
            "INSERT INTO 操作留痕(时刻,操作,事件号,详情) VALUES (?,?,?,?)",
            (t, "补边销册", 事件号, "边表补齐，重回待发读集合"),
        )
        conn.commit()
        return {
            "事件号": 事件号,
            "边齐全": True,
            "账册状态": "已补边",
        }
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def 列表() -> list[dict]:
    conn = 连接()
    try:
        _确保表(conn)
        return [dict(r) for r in conn.execute(
            "SELECT * FROM 无边账册 ORDER BY 记册时 DESC"
        ).fetchall()]
    finally:
        conn.close()


def 无边事件号() -> list[str]:
    """实时扫描：事件在而边表无行的事件号（账实口径，不只看账册）。"""
    conn = 连接()
    try:
        rows = conn.execute(
            "SELECT e.事件号 FROM 事件 e "
            "LEFT JOIN 事件边 b ON b.事件号 = e.事件号 "
            "WHERE b.编号 IS NULL ORDER BY e.入队时"
        ).fetchall()
        return [r["事件号"] for r in rows]
    finally:
        conn.close()


def 对账() -> dict:
    conn = 连接()
    try:
        无边 = 无边事件号()
        总事件 = conn.execute("SELECT COUNT(*) AS c FROM 事件").fetchone()["c"]
        待发 = conn.execute(
            "SELECT COUNT(*) AS c FROM 事件 e JOIN 事件边 b ON b.事件号=e.事件号 "
            "WHERE e.状态 IN ('待投','投递中')"
        ).fetchone()["c"]
        return {
            "事件总数": 总事件,
            "待发边齐全数": 待发,
            "无边事件数": len(无边),
            "无边事件号": 无边,
            "账册": 列表(),
            "是否对齐": len(无边) == 0,
        }
    finally:
        conn.close()
