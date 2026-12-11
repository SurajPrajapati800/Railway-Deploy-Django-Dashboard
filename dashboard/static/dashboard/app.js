/* Front-end: fetches filtered JSON from Django (/api/dashboard/) and draws it. */
const $ = id => document.getElementById(id), f = $('f');
const CSRF = document.querySelector('meta[name="csrf"]').content;
const DIMS = [['ym', 'Month'], ['vehicle_type', 'Vehicle type'], ['insurer', 'Insurer'],
              ['agent', 'Agent'], ['pay_mode', 'Payment mode'], ['make', 'Make']];
const PAL = ['#4f46e5', '#06b6d4', '#f59e0b', '#ef4444', '#10b981', '#8b5cf6', '#ec4899', '#84cc16', '#f97316', '#14b8a6', '#64748b'];
const MN = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
let sel = {}, gran = 'm', CH = {}, sortK = 'margin', sortD = -1, last = null, optKey = '', ver = '', rangeMin = '', rangeMax = '';

const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const esc = s => String(s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
const inr = v => { const a = Math.abs(v); return '₹' + (a >= 1e7 ? (v / 1e7).toFixed(2) + ' Cr' : a >= 1e5 ? (v / 1e5).toFixed(2) + ' L' : a >= 1e3 ? (v / 1e3).toFixed(1) + ' K' : v.toFixed(0)); };
const pc = v => (isFinite(v) ? v : 0).toFixed(1) + '%';
const ml = y => /^\d{4}-\d\d$/.test(y) ? MN[+y.slice(5) - 1] + ' ' + y.slice(0, 4) : y;

/* ---------- server calls ---------- */
async function post(url, body) {
  const r = await fetch(url, {method: 'POST', headers: {'X-CSRFToken': CSRF}, body});
  return r.json();
}
async function fetchData() {
  const p = new URLSearchParams();
  DIMS.forEach(([k]) => (sel[k] || new Set()).forEach(v => p.append(k, v)));
  if ($('d1').value) p.set('date_from', $('d1').value);
  if ($('d2').value) p.set('date_to', $('d2').value);
  p.set('gran', gran); p.set('dim', $('dim').value || 'insurer');
  return (await fetch('/api/dashboard/?' + p)).json();
}
async function load(resetDates) {
  if (resetDates) { $('d1').value = ''; $('d2').value = ''; }
  let d = await fetchData();
  if (d.total) {
    let ch = false;
    if (resetDates) { $('d1').value = d.date_min; $('d2').value = d.date_max; ch = true; }
    else {   // new records can extend the date range: follow it unless the user narrowed it
      if ($('d1').value === rangeMin && d.date_min !== rangeMin) { $('d1').value = d.date_min; ch = true; }
      if ($('d2').value === rangeMax && d.date_max !== rangeMax) { $('d2').value = d.date_max; ch = true; }
    }
    if (ch) d = await fetchData();
    rangeMin = d.date_min; rangeMax = d.date_max;
  }
  ver = d.version; last = d; render(d);
}
const refresh = () => load(false);

/* ---------- upload / sample / clear ---------- */
async function upload(file) {
  const fd = new FormData(); fd.append('file', file);
  if ($('append').checked) fd.append('append', '1');
  $('sub').textContent = 'Uploading…';
  const j = await post('/api/upload/', fd);
  if (!j.ok) { alert(j.error); return load(false); }
  sel = {}; load(true);
}
f.onchange = () => { if (f.files[0]) upload(f.files[0]); f.value = ''; };
$('sample').onclick = async () => { await post('/api/sample/'); sel = {}; load(true); };
$('clear').onclick = async () => { if (confirm('Delete all saved policy data?')) { await post('/api/clear/'); sel = {}; load(true); } };
const hero = $('hero');
['dragover', 'dragenter'].forEach(e => hero.addEventListener(e, x => { x.preventDefault(); hero.classList.add('drag'); }));
['dragleave', 'drop'].forEach(e => hero.addEventListener(e, x => { x.preventDefault(); hero.classList.remove('drag'); }));
hero.addEventListener('drop', x => x.dataTransfer.files[0] && upload(x.dataTransfer.files[0]));

/* ---------- slicers / timeline ---------- */
function buildSlicers(o) {
  const key = JSON.stringify(o); if (key === optKey) return; optKey = key;
  $('sl').innerHTML = DIMS.map(([k, n]) => `<div class="card sl"><div class="hd"><b>${n}</b><a onclick="clr('${k}')">clear</a></div>
    <div class="chips">${o[k].map(x => `<span class="chip" data-k="${k}" data-v="${esc(x)}">${esc(k === 'ym' ? ml(x) : x)}</span>`).join('')}</div></div>`).join('');
  document.querySelectorAll('.chip').forEach(c => c.onclick = () => tog(c.dataset.k, c.dataset.v));
  $('dim').innerHTML = DIMS.map(d => `<option value="${d[0]}">${d[1]}</option>`).join('');
  $('dim').value = 'insurer';
}
function tog(k, v) { const s = sel[k] || (sel[k] = new Set()); s.has(v) ? s.delete(v) : s.add(v); refresh(); }
function clr(k) { delete sel[k]; refresh(); }
$('rs').onclick = () => { sel = {}; load(true); };
$('d1').onchange = $('d2').onchange = refresh;
$('dim').onchange = refresh;
$('gr').onclick = e => { if (e.target.dataset.g) { gran = e.target.dataset.g; document.querySelectorAll('#gr button').forEach(b => b.classList.toggle('on', b === e.target)); refresh(); } };
$('th').onclick = () => { const r = document.documentElement, dark = css('--bg') === '#0f1220'; r.dataset.theme = dark ? 'light' : 'dark'; if (last) render(last); };

/* ---------- rendering ---------- */
function render(d) {
  const has = d.total > 0;
  $('hero').classList.toggle('hide', has); $('dash').classList.toggle('hide', !has);
  if (!has) { $('sub').textContent = 'Upload your Excel / CSV to begin'; optKey = ''; return; }
  $('sub').textContent = d.total.toLocaleString('en-IN') + ' policies saved';
  buildSlicers(d.options);
  document.querySelectorAll('.chip').forEach(c => c.classList.toggle('on', !!(sel[c.dataset.k] && sel[c.dataset.k].has(c.dataset.v))));
  $('cnt').textContent = d.count.toLocaleString('en-IN') + ' of ' + d.total.toLocaleString('en-IN') + ' policies in view';
  Chart.defaults.color = css('--tx2'); Chart.defaults.borderColor = css('--bd');
  kpis(d.kpis); charts(d);
  $('ins').innerHTML = d.insights.map(s => '<li>' + esc(s).replace(/\*\*(.+?)\*\*/g, '<b>$1</b>') + '</li>').join('');
  table(d.table);
}
function kpis(t) {
  const mix = t.tp + t.od;
  const K = [
    ['Policies', t.n.toLocaleString('en-IN'), 'avg ticket ' + inr(t.n ? t.net / t.n : 0)],
    ['Gross premium', inr(t.gross), ''],
    ['Net premium', inr(t.net), 'TP ' + pc(mix ? t.tp / mix * 100 : 0) + ' · OD ' + pc(mix ? t.od / mix * 100 : 0)],
    ['Total payout', inr(t.payout), pc(t.po) + ' of net'],
    ['Margin', inr(t.margin), `<span class="${t.margin >= 0 ? 'pos' : 'neg'}">${pc(t.gm)} of net</span>`],
    ['Margin / policy', inr(t.n ? t.margin / t.n : 0), ''],
    ['CB amount', inr(t.cb), pc(t.net ? t.cb / t.net * 100 : 0) + ' of net'],
    ['Incentive', inr(t.inc), pc(t.net ? t.inc / t.net * 100 : 0) + ' of net'],
    ['Net after CB+Inc.', inr(t.margin - t.cb - t.inc), 'true earning']];
  $('kp').innerHTML = K.map(x => `<div class="card kpi"><div class="l">${x[0]}</div><div class="v">${x[1]}</div><div class="s">${x[2]}</div></div>`).join('');
}
function mk(id, cfg) {
  CH[id] && CH[id].destroy();
  cfg.options = Object.assign({responsive: true, maintainAspectRatio: false}, cfg.options);
  CH[id] = new Chart($(id), cfg);
}
function charts(d) {
  const tl = d.timeline;
  mk('c1', {data: {labels: tl.map(x => gran === 'm' ? ml(x.k) : x.k), datasets: [
    {type: 'bar', label: 'Net premium', data: tl.map(x => x.net), backgroundColor: PAL[0] + '99', yAxisID: 'y'},
    {type: 'line', label: 'Margin', data: tl.map(x => x.margin), borderColor: PAL[4], tension: .3, yAxisID: 'y'},
    {type: 'line', label: 'Margin %', data: tl.map(x => x.gm), borderColor: PAL[2], borderDash: [5, 4], tension: .3, yAxisID: 'y1', pointRadius: 2}]},
    options: {interaction: {mode: 'index', intersect: false}, scales: {y: {ticks: {callback: inr}}, y1: {position: 'right', grid: {display: false}, ticks: {callback: v => v + '%'}}}}});

  const vt = d.vehicles, vtot = vt.reduce((s, x) => s + x.net, 0);
  mk('c2', {type: 'doughnut', data: {labels: vt.map(x => x.k), datasets: [{data: vt.map(x => x.net), backgroundColor: PAL}]},
    options: {cutout: '58%', plugins: {legend: {position: 'bottom'}, tooltip: {callbacks: {label: c => c.label + ': ' + inr(c.raw) + ' (' + pc(vtot ? c.raw / vtot * 100 : 0) + ')'}}},
      onClick: (e, el) => el.length && tog('vehicle_type', vt[el[0].index].k)}});

  const ins = d.insurers, i10 = ins.slice(0, 10);
  mk('c3', {type: 'bar', data: {labels: i10.map(x => x.k), datasets: [
    {label: 'Net premium', data: i10.map(x => x.net), backgroundColor: PAL[0]},
    {label: 'Payout', data: i10.map(x => x.payout), backgroundColor: PAL[2]},
    {label: 'Margin', data: i10.map(x => x.margin), backgroundColor: PAL[4]}]},
    options: {indexAxis: 'y', scales: {x: {ticks: {callback: inr}}}, onClick: (e, el) => el.length && tog('insurer', i10[el[0].index].k)}});

  const mx = Math.max(1, ...ins.map(x => x.net));
  mk('c4', {type: 'bubble', data: {datasets: ins.map((x, i) => ({label: x.k, data: [{x: x.po, y: x.gm, r: 5 + 22 * Math.sqrt(x.net / mx), net: x.net}], backgroundColor: PAL[i % PAL.length] + 'aa'}))},
    options: {plugins: {legend: {display: ins.length <= 8, position: 'bottom'}, tooltip: {callbacks: {label: c => c.dataset.label + ' · payout ' + pc(c.raw.x) + ' · margin ' + pc(c.raw.y) + ' · premium ' + inr(c.raw.net)}}},
      scales: {x: {title: {display: true, text: 'Payout % of net premium'}}, y: {title: {display: true, text: 'Margin % of net premium'}}}}});

  const ag = d.agents;
  mk('c5', {type: 'bar', data: {labels: ag.map(x => x.k), datasets: [{label: 'Margin', data: ag.map(x => x.margin), backgroundColor: ag.map(x => x.margin >= 0 ? PAL[4] : PAL[3])}]},
    options: {indexAxis: 'y', plugins: {legend: {display: false}, tooltip: {callbacks: {afterLabel: c => ag[c.dataIndex].n + ' policies · ' + pc(ag[c.dataIndex].gm) + ' margin'}}},
      scales: {x: {ticks: {callback: inr}}}, onClick: (e, el) => el.length && tog('agent', ag[el[0].index].k)}});
}
function table(rows) {
  const k = $('dim').value;
  rows = [...rows].sort((a, b) => typeof a[sortK] === 'string' ? sortD * a[sortK].localeCompare(b[sortK]) : sortD * (a[sortK] - b[sortK]));
  const C = [['k', 'Name'], ['n', 'Policies'], ['net', 'Net premium'], ['share', 'Share'], ['payout', 'Payout'], ['po', 'Payout %'],
             ['margin', 'Margin'], ['gm', 'Margin %'], ['avg', 'Margin/policy'], ['cb', 'CB'], ['inc', 'Incentive']];
  $('tb').innerHTML = '<thead><tr>' + C.map(c => `<th data-s="${c[0]}">${c[1]}${sortK === c[0] ? (sortD > 0 ? ' ▲' : ' ▼') : ''}</th>`).join('') + '</tr></thead><tbody>' +
    rows.map(x => `<tr><td>${esc(k === 'ym' ? ml(x.k) : x.k)}</td><td>${x.n}</td><td>${inr(x.net)}</td><td>${pc(x.share)}</td><td>${inr(x.payout)}</td><td>${pc(x.po)}</td>
      <td class="${x.margin >= 0 ? 'pos' : 'neg'}">${inr(x.margin)}</td><td class="${x.gm >= 0 ? 'pos' : 'neg'}">${pc(x.gm)}</td><td>${inr(x.avg)}</td><td>${inr(x.cb)}</td><td>${inr(x.inc)}</td></tr>`).join('') + '</tbody>';
  document.querySelectorAll('#tb th').forEach(h => h.onclick = () => { const s = h.dataset.s; sortD = sortK === s ? -sortD : -1; sortK = s; if (last) table(last.table); });
}

/* ---------- live refresh: picks up records added / edited in the Django admin ---------- */
async function sync() {
  if (document.hidden) return;
  try { const v = await (await fetch('/api/version/')).json(); if (ver && v.version !== ver) await load(false); } catch (e) {}
}
setInterval(sync, 10000);
document.addEventListener('visibilitychange', sync);
$('rf').onclick = () => load(false);

load(true);   // first page load
