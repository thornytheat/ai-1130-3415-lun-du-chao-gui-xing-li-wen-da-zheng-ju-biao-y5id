const labels = {"joined": "通过", "missing-tile": "缺图块", "not-adjacent": "不相邻", "edge-mismatch": "边线不符", "ready": "窗口合格", "too-short": "共同时间不足", "no-senior-paddler": "缺高等级划手", "paddler-already-paired": "划手已占艇位", "no-boat": "暂无艇位", "guide-limit": "超出带教容量", "advantage-not-established": "净胜未超要求", "evidence-incomplete": "证据不足", "fits": "可携运", "oversize": "超限", "missing-evidence": "缺有效规则", "conflict": "证据冲突", "dimensions-needed": "待补尺寸"};
const stages = [];
const element = (id) => document.getElementById(id);
const context = (text) => { element('context').textContent = text; };
function line(target, value) {
  const row = document.createElement('li');
  row.textContent = value;
  element(target).append(row);
  return row;
}
function metric(...values) {
  values.forEach((value, index) => { element(`metric${index}`).textContent = value; });
}
async function request(url, options) {
  const response = await fetch(url, options);
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.json();
}
function paint(report) {
  const {result} = report;
  const h = result.handoff;
  function at(name) {
    const row = report.stages.find((stage) => stage.stage === name && stages.includes(name));
    if (!row) throw new Error(`缺少核验阶段 ${name}`);
    return row.data;
  }
  element('inspection').replaceChildren();
  element('evidence').replaceChildren();
  element('decision').textContent = result.decision === 'carry-aboard' ? '签发全程携运回单' : '转人工安排换乘';
  element('decision').dataset.code = result.decision;
  metric(h.desk, h.matrix.length, h.review_legs.length);
  context(`原始目录 ${h.checked_catalog_size} 条 · 按换乘次序核验`);
  for (const row of h.matrix) {
    const tr = document.createElement('tr');
    for (const value of [row.position, row.leg, row.cites.map(c => c.max_cm).join(' / '), row.cites.map(c => c.units).join(' / '), labels[row.status] ?? row.status, row.cites.map(c => c.ref).join(' · ')]) {
      const td = document.createElement('td');
      td.textContent = value || '—';
      tr.append(td);
    }
    element('inspection').append(tr);
    for (const cite of row.cites) line('evidence', `${row.leg} · ${cite.ref} · ${cite.quote}`);
  }
  if (!element('evidence').children.length) line('evidence', '本单据无可列出的记录');
}
async function calculate() {
  const mode = element('scenario').value;
  const route = '/api/scenarios/' + mode;
  element('source').href = route;
  element('run').disabled = true;
  element('scenario').disabled = true;
  element('status').textContent = '正在核验';
  try {
    const packet = await request(route);
    const report = await request('/api/run', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(packet.values)});
    paint(report);
    element('status').textContent = `核验凭据 ${report.receipt_sha256.slice(0,20)}`;
  } catch (error) {
    delete element('decision').dataset.code;
    element('decision').textContent = '核验失败';
    element('inspection').replaceChildren();
    element('evidence').replaceChildren();
    metric('—', '—', '—');
    context('');
    element('status').textContent = error.message;
  } finally {
    element('run').disabled = false;
    element('scenario').disabled = false;
  }
}
element('run').addEventListener('click', calculate);
element('print')?.addEventListener('click', () => window.print());
calculate();
