"""失败测乙：发送对账把无边影子误标成“已可发送”，必须发红。

大册记毕：待发读集合只允许边表齐全的事件；无边事件进旁路账册拒回，
绝不混进待发。假绿分属投递扫描——扫描只看事件状态、不核边。
"""
import os
import tempfile
from pathlib import Path

_tmp = tempfile.mkdtemp()
os.environ['数据目录'] = _tmp
os.environ['夹具目录'] = str(Path(__file__).resolve().parents[2] / 'fixtures')

import pytest

from app import seed
from app.db import 连接
from app.factory import create_app
from app.services import 入队, 投递, 重试, 签名目录


def _无边账册():
    from app.services import 无边账册
    return 无边账册


def setup_module():
    seed.初始化库()


def _造无边事件(事件号: str):
    入队.建事件({
        '事件号': 事件号,
        '事件类型': 'edge.loss.b',
        '端点键': 'ep-billing',
        '载荷摘要': 'shadow',
    })
    conn = 连接()
    try:
        conn.execute("CREATE TABLE IF NOT EXISTS 事件边("
                     "编号 INTEGER PRIMARY KEY AUTOINCREMENT, 事件号 TEXT NOT NULL, 端点键 TEXT NOT NULL)")
        conn.execute("DELETE FROM 事件边 WHERE 事件号=?", (事件号,))
        conn.commit()
    finally:
        conn.close()


def test_待发读集合不含无边影子():
    eid = 'EVT-SHADOW-B1'
    _造无边事件(eid)

    待发 = 签名目录.待发列表()
    待发号 = [r['事件号'] for r in 待发]
    assert eid not in 待发号
    # 待发集合里每一条都必须边齐全
    assert all(r['边齐全'] is True for r in 待发)


def test_批量重试跳过无边事件且账册拒回():
    eid = 'EVT-SHADOW-B2'
    _造无边事件(eid)
    rep = 重试.批量重试待投()

    影子 = [x for x in rep['结果'] if x.get('事件号') == eid]
    assert 影子 and '边' in 影子[0].get('错误', '')

    # 无边影子没有任何投递尝试，更不会被标成功
    tries = [t for t in 签名目录.投递列表() if t['事件号'] == eid]
    assert tries == []

    账 = _无边账册().列表()
    assert any(x['事件号'] == eid and x['状态'] == '已拒回' for x in 账)


def test_对账接口不发假绿():
    eid = 'EVT-SHADOW-B3'
    _造无边事件(eid)

    app = create_app()
    c = app.test_client()
    c.post('/api/登录', json={'账号': 'admin', '密码': '123456'})

    # 待发接口：无边影子不得出现
    待发 = c.get('/api/待发').get_json()['待发']
    assert all(r['事件号'] != eid for r in 待发)

    # 直接投递：红
    r = c.post('/api/投递', json={'事件号': eid})
    assert r.status_code == 400

    # 对账：存在无边事件时不许报全部对齐
    board = c.get('/api/side/对账').get_json()
    assert board['无边事件数'] >= 1
    assert board['是否对齐'] is False
    assert eid in board['无边事件号']


def test_边齐全事件仍可正常发送():
    ev = 入队.建事件({'事件类型': 'edge.ok.b', '端点键': 'ep-notify', '载荷摘要': 'full'})
    r = 投递.投递一次(ev['事件号'])
    assert r['状态'] == '成功'
    assert 签名目录.事件一条(ev['事件号'])['状态'] == '已投递'
