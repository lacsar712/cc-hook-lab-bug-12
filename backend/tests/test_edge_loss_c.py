"""争用失败测：五号夹具两路并发入队，半截提交互相覆盖、丢边，必须见红。

小册记毕：修复前事件在另一连接回滚里边，两路并发后边表一行不剩；
修复后事件与边在同一事务原子写下，并发再高也账实同在。
"""
import os
import tempfile
import threading
from pathlib import Path

_tmp = tempfile.mkdtemp()
os.environ['数据目录'] = _tmp
os.environ['夹具目录'] = str(Path(__file__).resolve().parents[2] / 'fixtures')

from app import seed
from app.db import 连接
from app.services import 入队, 投递, 夹具, 签名目录


def setup_module():
    seed.初始化库()


def test_五号夹具双路并发入队_事件与边同在():
    体 = 夹具.读取('五号双路入队丢边')
    assert len(体['事件']) == 2

    闸 = threading.Barrier(2)
    结果 = []
    错误 = []

    def 一路(item, 后缀):
        # 每轮用独立事件号，避免与库内历史夹具事件撞号
        body = dict(item, 事件号=f"{item['事件号']}-{后缀}")
        try:
            闸.wait()
            结果.append(入队.建事件(body))
        except Exception as e:  # noqa: BLE001
            错误.append(e)

    t1 = threading.Thread(target=一路, args=(体['事件'][0], 'T1'))
    t2 = threading.Thread(target=一路, args=(体['事件'][1], 'T2'))
    t1.start(); t2.start()
    t1.join(timeout=30); t2.join(timeout=30)

    assert 错误 == []
    assert len(结果) == 2
    事件号集 = {e['事件号'] for e in 结果}

    conn = 连接()
    try:
        for eid in 事件号集:
            ev = conn.execute("SELECT 1 FROM 事件 WHERE 事件号=?", (eid,)).fetchone()
            edge = conn.execute("SELECT 1 FROM 事件边 WHERE 事件号=?", (eid,)).fetchone()
            # 骨签：入队必须同时留下事件和边
            assert ev is not None, f'{eid} 事件丢失'
            assert edge is not None, f'{eid} 边表行丢失'
    finally:
        conn.close()

    for eid in 事件号集:
        assert 签名目录.事件一条(eid)['边齐全'] is True


def test_并发多轮无半截提交():
    体 = 夹具.读取('五号双路入队丢边')
    轮 = 6
    闸 = threading.Barrier(2)
    错误 = []

    def 一路(item, 轮次, 后缀):
        body = dict(item, 事件号=f"{item['事件号']}-R{轮次}-{后缀}")
        try:
            闸.wait()
            入队.建事件(body)
        except Exception as e:  # noqa: BLE001
            错误.append(e)

    for i in range(轮):
        t1 = threading.Thread(target=一路, args=(体['事件'][0], i, 'A'))
        t2 = threading.Thread(target=一路, args=(体['事件'][1], i, 'B'))
        t1.start(); t2.start()
        t1.join(timeout=30); t2.join(timeout=30)
        assert 错误 == []

    # 账实：事件总数 == 边表事件数，不允许静默成功留下无边事件
    conn = 连接()
    try:
        事件数 = conn.execute(
            "SELECT COUNT(*) AS c FROM 事件 WHERE 事件号 LIKE 'EVT-LOSS5-%'"
        ).fetchone()['c']
        边数 = conn.execute(
            "SELECT COUNT(DISTINCT 事件号) AS c FROM 事件边 WHERE 事件号 LIKE 'EVT-LOSS5-%'"
        ).fetchone()['c']
    finally:
        conn.close()
    assert 事件数 == 边数
    assert 事件数 == 2 * 轮 + 2


def test_并发入队后的事件全部可投递():
    体 = 夹具.读取('五号双路入队丢边')
    闸 = threading.Barrier(2)
    号 = []
    锁 = threading.Lock()

    def 一路(item, 后缀):
        eid = f"{item['事件号']}-SEND-{后缀}"
        闸.wait()
        入队.建事件(dict(item, 事件号=eid))
        with 锁:
            号.append(eid)

    t1 = threading.Thread(target=一路, args=(体['事件'][0], 'X'))
    t2 = threading.Thread(target=一路, args=(体['事件'][1], 'Y'))
    t1.start(); t2.start()
    t1.join(timeout=30); t2.join(timeout=30)

    for eid in 号:
        r = 投递.投递一次(eid)
        assert r['状态'] == '成功', f'{eid} 应可投递，无边不得静默'
