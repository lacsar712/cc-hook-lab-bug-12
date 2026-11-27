"""失败测甲：事件在而边表无行，队列/详情必须见红，且投递拒绝。

骨签：入队必须同时留下事件和边。
先红：现状入队把边表插入放进另一连接并 ROLLBACK，事件留下、边行丢失；
队列页却写死“边已齐”，详情也不交代边是否齐全。
"""
import os
import tempfile
import threading
from pathlib import Path

_tmp = tempfile.mkdtemp()
os.environ['数据目录'] = _tmp
os.environ['夹具目录'] = str(Path(__file__).resolve().parents[2] / 'fixtures')

import pytest

from app import seed
from app.db import 连接
from app.factory import create_app
from app.services import 入队, 投递, 夹具, 签名目录


def _无边账册():
    # 账册与修复同批落地；红态下该模块尚不存在
    from app.services import 无边账册
    return 无边账册


def setup_module():
    seed.初始化库()


def _造无边事件(事件号: str) -> dict:
    """走真实入队建事件，再删掉边表行，模拟两路并发半截提交留下的无边事件。"""
    ev = 入队.建事件({
        '事件号': 事件号,
        '事件类型': 'edge.loss.a',
        '端点键': 'ep-billing',
        '载荷摘要': 'no-edge',
    })
    conn = 连接()
    try:
        conn.execute("CREATE TABLE IF NOT EXISTS 事件边("
                     "编号 INTEGER PRIMARY KEY AUTOINCREMENT, 事件号 TEXT NOT NULL, 端点键 TEXT NOT NULL)")
        conn.execute("DELETE FROM 事件边 WHERE 事件号=?", (事件号,))
        conn.commit()
    finally:
        conn.close()
    return ev


def test_事件在边表无行_队列表红():
    事件号 = 'EVT-EDGE-LOSS-A'
    _造无边事件(事件号)

    rows = 签名目录.事件列表()
    me = next(r for r in rows if r['事件号'] == 事件号)
    # 事件确实留下了
    assert me['状态'] == '待投'
    # 队列口径必须承认边缺失，不允许再写死“边已齐”
    assert me['边齐全'] is False

    conn = 连接()
    try:
        edge = conn.execute("SELECT 1 FROM 事件边 WHERE 事件号=?", (事件号,)).fetchone()
    finally:
        conn.close()
    assert edge is None


def test_详情写出边是否齐全():
    事件号 = 'EVT-EDGE-LOSS-A2'
    _造无边事件(事件号)
    d = 签名目录.事件一条(事件号)
    assert '边齐全' in d
    assert d['边齐全'] is False

    # 对照：正常同事务入队的事件边齐全
    ok = 入队.建事件({'事件类型': 'edge.ok.a', '端点键': 'ep-notify', '载荷摘要': 'with-edge'})
    d2 = 签名目录.事件一条(ok['事件号'])
    assert d2['边齐全'] is True


def test_无边事件_投递拒回不产成功尝试():
    事件号 = 'EVT-EDGE-LOSS-A3'
    _造无边事件(事件号)
    with pytest.raises(ValueError):
        投递.投递一次(事件号)

    # 拒回要在旁路账册就近留痕，而不是静默成功
    账 = _无边账册().列表()
    assert any(x['事件号'] == 事件号 and x['状态'] == '已拒回' for x in 账)

    tries = [t for t in 签名目录.投递列表() if t['事件号'] == 事件号]
    assert tries == []


def test_队列页与详情接口_见红(monkeypatch):
    事件号 = 'EVT-EDGE-LOSS-A4'
    _造无边事件(事件号)
    app = create_app()
    c = app.test_client()
    c.post('/api/登录', json={'账号': 'admin', '密码': '123456'})

    listing = c.get('/api/事件').get_json()
    me = next(r for r in listing if r['事件号'] == 事件号)
    assert me['边齐全'] is False

    detail = c.get(f'/api/事件/{事件号}').get_json()
    assert detail['边齐全'] is False

    # 投递卡片对无边事件必须发红，而不是 200 成功
    r = c.post('/api/投递', json={'事件号': 事件号})
    assert r.status_code == 400
    assert '边' in r.get_json()['错误']

    # 页面本身要能渲染边缺失标记位（不再写死绿徽章）
    html = c.get('/事件队列.html').get_data(as_text=True)
    assert '边缺失' in html
