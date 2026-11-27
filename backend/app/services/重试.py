from __future__ import annotations
from app.db import 连接
from app.services import 投递, 签名目录
from app.services import 无边账册


def 批量重试待投(限制: int = 20) -> dict:
    """扫描全部待投/投递中事件：

    - 边表齐全 → 进待发读集合，正常投递；
    - 边表缺行 → 不发送，旁路账册就近拒回留痕（无边事件不混进待发）。
    """
    conn = 连接()
    try:
        rows = conn.execute(
            "SELECT e.事件号, e.端点键, CASE WHEN b.编号 IS NULL THEN 0 ELSE 1 END AS 边齐全 "
            "FROM 事件 e LEFT JOIN 事件边 b ON b.事件号=e.事件号 "
            "WHERE e.状态 IN ('待投','投递中') ORDER BY e.入队时 LIMIT ?",
            (限制,),
        ).fetchall()
        扫 = [(r["事件号"], r["端点键"], bool(r["边齐全"])) for r in rows]
    finally:
        conn.close()

    outs = []
    for 事件号, 端点键, 齐全 in 扫:
        if not 齐全:
            无边账册.拒回(事件号, 端点键, "批量扫描发现边表无行，拒回不发送")
            outs.append({"事件号": 事件号, "错误": "边表无此事件，已入旁路账册拒回"})
            continue
        try:
            outs.append(投递.投递一次(事件号))
        except ValueError as e:
            outs.append({"事件号": 事件号, "错误": str(e)})
    return {"条数": len(outs), "结果": outs, "签名规": 签名目录.签名规()}
