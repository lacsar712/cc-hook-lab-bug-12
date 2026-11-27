const 投递台 = {
  async getJSON(url, opt) {
    const r = await fetch(url, opt);
    if (r.status === 401) { location.href = '/login'; throw new Error('未登录'); }
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(data.错误 || data.error || r.statusText);
    return data;
  },
  async postJSON(url, body) {
    return this.getJSON(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body || {}),
    });
  },
  安全文本(s) {
    const d = document.createElement('div');
    d.textContent = s == null ? '' : String(s);
    return d.innerHTML;
  },
  徽章(状态) {
    const span = document.createElement('span');
    span.className = '徽章 ' + (状态 || '');
    span.textContent = 状态 || '—';
    return span;
  },
  行(html) {
    const tr = document.createElement('tr');
    tr.innerHTML = html;
    return tr;
  },
  空态(msg) { return msg || '暂无数据'; },
  边章(齐全) {
    const span = document.createElement('span');
    span.className = '徽章 ' + (齐全 ? '边已齐 边绿灯' : '边缺失 边红灯');
    span.textContent = 齐全 ? '边已齐' : '边缺失';
    return span;
  },
  async 刷边表灯() {
    // 各页顶栏芯片：以 /api/side/对账 真相对账为准，有无边事件即亮红
    const chip = document.getElementById('side-chip');
    if (!chip) return;
    try {
      const b = await this.getJSON('/api/side/对账');
      if (b.无边事件数 > 0) {
        chip.textContent = '边行丢失 · 无边 ' + b.无边事件数 + ' 笔（不发）';
        chip.className = 'chip 边红灯';
      } else {
        chip.textContent = '边表已亮 · 账实同在';
        chip.className = 'chip 边绿灯';
      }
    } catch (e) {
      chip.textContent = '边表口径未知';
      chip.className = 'chip 边红灯';
    }
  },
};
