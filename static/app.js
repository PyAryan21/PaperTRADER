let equityChartInst = null;
let priceChartInst = null;
let ws = null;
let equityData = [];
let allTradeLog = [];
let seenTradeKeys = new Set();

function $(id) { return document.getElementById(id); }
function qs(sel) { return document.querySelector(sel); }
function qsa(sel) { return document.querySelectorAll(sel); }

const COMPANY = {
  AAPL:'Apple', NVDA:'NVIDIA', MSFT:'Microsoft', GOOGL:'Alphabet', AMZN:'Amazon',
  META:'Meta', TSLA:'Tesla', JPM:'JPMorgan', V:'Visa', WMT:'Walmart',
  JNJ:'Johnson&J', MA:'Mastercard', PG:'P&G', UNH:'UnitedHealth', HD:'HomeDepot',
  DIS:'Disney', BAC:'BankAmerica', NFLX:'Netflix', ADBE:'Adobe', CRM:'Salesforce',
  AMD:'AMD', INTC:'Intel', PYPL:'PayPal', KO:'CocaCola', PEP:'PepsiCo',
};
const COLORS = {
  AAPL:'#555', NVDA:'#76b900', MSFT:'#00a4ef', GOOGL:'#4285f4', AMZN:'#ff9900',
  META:'#1877f2', TSLA:'#e82127', JPM:'#0077b5', V:'#1a1f71', WMT:'#0071ce',
  JNJ:'#d61a2c', MA:'#eb001b', PG:'#003da5', UNH:'#1d4289', HD:'#f96302',
  DIS:'#0b5a9c', BAC:'#012169', NFLX:'#e50914', ADBE:'#ff0000', CRM:'#00a1e0',
  AMD:'#ed1c24', INTC:'#0071c5', PYPL:'#003087', KO:'#f40000', PEP:'#004b87',
};

function fmt(n, d) { if (d === undefined) d = 2; if (n === null || n === undefined) return '0.00'; return n.toFixed(d); }
function fmtCurr(val) { return (val < 0 ? '-$' : '$') + Math.abs(val).toLocaleString('en-US', {minimumFractionDigits:2, maximumFractionDigits:2}); }
function fmtTime(iso) { try { return new Date(iso).toLocaleTimeString('en-US', {hour:'2-digit', minute:'2-digit', second:'2-digit'}); } catch(e) { return iso; } }
function cls(v, pos, neg) { return v > 0 ? (pos||'positive') : (v < 0 ? (neg||'negative') : 'neutral'); }
function signalClass(a) { return a === 'BUY' ? 'buy' : (a === 'SELL' ? 'sell' : 'hold'); }

function init() {
  populateSelects();
  connectWS();
  updateClock();
  setInterval(updateClock, 1000);
  setInterval(fetchAnalytics, 4000);
  setInterval(fetchOpenOrders, 3000);
  setInterval(fetchRecentTrades, 3000);
  toggleAutoTrade();
}

function populateSelects() {
  const syms = ["AAPL","NVDA","MSFT","GOOGL","AMZN","META","TSLA","JPM","V","WMT","JNJ","MA","PG","UNH","HD","DIS","BAC","NFLX","ADBE","CRM","AMD","INTC","PYPL","KO","PEP"];
  ['price-symbol','order-symbol','backtest-symbol'].forEach(id => {
    const sel = $(id);
    if (!sel) return;
    sel.innerHTML = syms.map(s => `<option value="${s}">${s} &mdash; ${COMPANY[s]||''}</option>`).join('');
  });
  const ps = $('price-symbol');
  if (ps) ps.onchange = fetchPriceChart;
  fetchPriceChart();
}

function connectWS() {
  if (ws) try { ws.close(); } catch(e) {}
  const proto = location.protocol === 'https:' ? 'wss:' : 'ws:';
  ws = new WebSocket(proto + '//' + location.host + '/ws');
  ws.onopen = () => { $('connection-status').className = 'status-dot connected'; };
  ws.onmessage = (e) => {
    try {
      const d = JSON.parse(e.data);
      if (d.type === 'update') updateDashboard(d);
    } catch(_) {}
  };
  ws.onclose = () => {
    $('connection-status').className = 'status-dot disconnected';
    setTimeout(connectWS, 2000);
  };
  ws.onerror = () => ws.close();
}

function updateDashboard(data) {
  const p = data.portfolio;
  $('equity').textContent = fmtCurr(p.equity);
  $('equity').className = 'value ' + cls(p.total_pnl, 'positive', 'negative');
  $('cash').textContent = fmtCurr(p.cash);
  $('buying-power').textContent = fmtCurr(p.buying_power);
  $('pnl').textContent = fmtCurr(p.total_pnl);
  $('pnl').className = 'value ' + cls(p.total_pnl, 'positive', 'negative');
  $('return-pct').textContent = (p.total_pnl_pct >= 0 ? '+' : '') + fmt(p.total_pnl_pct) + '%';
  $('return-pct').className = 'value ' + cls(p.total_pnl_pct, 'positive', 'negative');
  $('drawdown').textContent = '-' + fmt(Math.abs(p.drawdown)) + '%';
  $('position-count').textContent = p.position_count;
  $('total-trades').textContent = p.total_trades;
  $('pos-badge').textContent = p.position_count;

  updatePositions(p.positions);
  updateMarketTable(data.market);
  updateSignals(data.strategy_signals);
  pushEquity(p.equity);

  if (data.trades) addNewTrades(data.trades);
}

function addNewTrades(trades) {
  if (!trades || trades.length === 0) return;
  for (let i = trades.length - 1; i >= 0; i--) {
    const t = trades[i];
    const key = t.timestamp + '|' + t.symbol + '|' + t.side + '|' + t.quantity + '|' + (t.price || 0);
    if (seenTradeKeys.has(key)) break;
    seenTradeKeys.add(key);
    addTradeLogEntry(t);
  }
  if (seenTradeKeys.size > 500) {
    const arr = Array.from(seenTradeKeys);
    seenTradeKeys = new Set(arr.slice(-300));
  }
}

function addTradeLogEntry(trade) {
  const body = $('trade-log-body');
  const empty = $('trade-log-empty');
  if (empty) empty.style.display = 'none';
  const side = trade.side || 'BUY';
  const isBuy = side === 'BUY';
  const entry = document.createElement('div');
  entry.className = 'trade-entry ' + (isBuy ? 'buy' : 'sell');
  const pnl = trade.pnl || 0;
  entry.innerHTML = `
    <div class="trade-icon">${isBuy ? 'B' : 'S'}</div>
    <div class="trade-details">
      <div class="trade-symbol">${trade.symbol}</div>
      <div class="trade-meta">
        <span>${fmt(trade.quantity)} @ ${fmtCurr(trade.price)}</span>
        <span>Comm: ${fmtCurr(trade.commission || 0)}</span>
        <span class="trade-pnl ${cls(pnl)}">${pnl >= 0 ? '+' : ''}${fmtCurr(pnl)}</span>
      </div>
      <div class="trade-time">${fmtTime(trade.timestamp)}</div>
    </div>`;
  body.insertBefore(entry, body.firstChild);
  allTradeLog.unshift(trade);
  const count = $('trade-log-count');
  if (count) count.textContent = allTradeLog.length;
  while (body.children.length > 200) body.removeChild(body.lastChild);
}

function updatePositions(positions) {
  const tb = $('positions-body'), em = $('positions-empty');
  if (!tb) return;
  if (!positions || !positions.length) {
    tb.innerHTML = ''; if (em) em.style.display = 'block';
    $('pos-badge').textContent = '0';
    return;
  }
  if (em) em.style.display = 'none';
  tb.innerHTML = positions.map(p => {
    const up = p.unrealized_pnl || 0, upPct = p.unrealized_pnl_pct || 0;
    return `<tr>
      <td><strong>${p.symbol}</strong></td>
      <td>${fmt(p.quantity, 0)}</td>
      <td class="mono">${fmtCurr(p.avg_entry)}</td>
      <td class="mono">${fmtCurr(p.current_price)}</td>
      <td class="mono">${fmtCurr(p.market_value)}</td>
      <td class="mono ${cls(up)}">${fmtCurr(up)}</td>
      <td class="mono ${cls(upPct)}">${upPct >= 0 ? '+' : ''}${fmt(upPct)}%</td>
    </tr>`;
  }).join('');
  $('pos-badge').textContent = positions.length;
}

function updateMarketTable(market) {
  const tb = $('market-body');
  if (!tb || !market) return;
  tb.innerHTML = Object.entries(market).sort((a,b) => a[0].localeCompare(b[0])).map(([sym, m]) => {
    const c = COLORS[sym] || '#666';
    const cn = COMPANY[sym] || sym;
    return `<tr>
      <td>
        <span class="ticker-badge" style="background:${c}">${sym[0]}</span>
        <strong>${sym}</strong>
        <span class="ticker-name">${cn}</span>
      </td>
      <td class="mono">${fmtCurr(m.price)}</td>
      <td class="mono ${cls(m.change)}">${m.change >= 0 ? '+' : ''}${fmt(m.change)}</td>
      <td class="mono ${cls(m.change_pct)}">${m.change_pct >= 0 ? '+' : ''}${fmt(m.change_pct)}%</td>
      <td class="mono">${fmtCurr(m.bid)}</td>
      <td class="mono">${fmtCurr(m.ask)}</td>
      <td><span class="signal-badge hold" id="sig-${sym}">--</span></td>
    </tr>`;
  }).join('');
}

function updateSignals(signals) {
  if (!signals) return;
  Object.entries(signals).forEach(([sym, sig]) => {
    const el = $(`sig-${sym}`);
    if (!el) return;
    el.className = 'signal-badge ' + signalClass(sig.action);
    el.textContent = sig.action === 'BUY' ? '\u2191 BUY' : (sig.action === 'SELL' ? '\u2193 SELL' : '\u2014');
    el.title = sig.reason || '';
  });
}

function pushEquity(val) {
  equityData.push(val);
  if (equityData.length > 500) equityData.shift();
  rebuildEquityChart();
}

function rebuildEquityChart() {
  const canvas = $('equity-chart');
  if (!canvas) return;
  const span = parseInt($('equity-timespan')?.value) || equityData.length;
  const data = span >= equityData.length ? equityData : equityData.slice(-span);
  const ctx = canvas.getContext('2d');
  if (equityChartInst) { equityChartInst.destroy(); equityChartInst = null; }
  const grad = ctx.createLinearGradient(0, 0, 0, 200);
  grad.addColorStop(0, 'rgba(0,240,255,0.15)');
  grad.addColorStop(1, 'rgba(0,240,255,0)');
  equityChartInst = new Chart(ctx, {
    type: 'line',
    data: {
      labels: Array(data.length).fill(''),
      datasets: [{
        data,
        borderColor: '#00f0ff',
        backgroundColor: grad,
        borderWidth: 2,
        fill: true,
        tension: 0.25,
        pointRadius: 0,
      }]
    },
    options: {
      responsive: true, maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        x: { display: false },
        y: {
          grid: { color: 'rgba(90,111,140,0.08)' },
          ticks: { color: '#5a6f8c', font: {size: 10}, callback: v => '$' + v.toFixed(0) }
        }
      },
      animation: { duration: 0 }
    }
  });
}

async function fetchPriceChart() {
  const symbol = $('price-symbol')?.value || 'AAPL';
  const indicator = $('price-indicator')?.value || 'none';
  try {
    const resp = await fetch(`/api/history/${symbol}?periods=200`);
    const data = await resp.json();
    const prices = data.history.map(h => h.close);
    const labels = data.history.map(h => {
      const d = new Date(h.timestamp);
      return d.toLocaleDateString('en-US', {month:'short', day:'numeric'});
    });
    const canvas = $('price-chart');
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (priceChartInst) { priceChartInst.destroy(); priceChartInst = null; }

    const datasets = [{
      label: symbol, data: prices,
      borderColor: '#00f0ff', backgroundColor: 'rgba(0,240,255,0.06)',
      borderWidth: 2, fill: true, tension: 0.2, pointRadius: 0,
    }];

    if (indicator === 'sma20') {
      const sma20 = computeSMA(prices, 20);
      datasets.push({label:'SMA 20', data:sma20, borderColor:'#f59e0b', borderWidth:1.5, pointRadius:0, tension:0.3});
    } else if (indicator === 'sma50') {
      const sma50 = computeSMA(prices, 50);
      datasets.push({label:'SMA 50', data:sma50, borderColor:'#ef4444', borderWidth:1.5, pointRadius:0, tension:0.3});
    } else if (indicator === 'ema12') {
      const ema12 = computeEMA(prices, 12);
      datasets.push({label:'EMA 12', data:ema12, borderColor:'#10b981', borderWidth:1.5, pointRadius:0, tension:0.3});
    } else if (indicator === 'bb') {
      const bb = computeBB(prices, 20, 2);
      datasets.push({label:'Upper BB', data:bb.upper, borderColor:'rgba(239,68,68,0.5)', borderWidth:1, pointRadius:0, tension:0.2, borderDash:[3,3]});
      datasets.push({label:'Middle BB', data:bb.middle, borderColor:'rgba(245,158,11,0.5)', borderWidth:1, pointRadius:0, tension:0.2});
      datasets.push({label:'Lower BB', data:bb.lower, borderColor:'rgba(239,68,68,0.5)', borderWidth:1, pointRadius:0, tension:0.2, borderDash:[3,3]});
    }

    priceChartInst = new Chart(ctx, {
      type: 'line',
      data: { labels, datasets },
      options: {
        responsive: true, maintainAspectRatio: false,
        plugins: {
          legend: { labels: { color:'#8899b4', font:{size:10}, boxWidth:12, padding:8 } }
        },
        scales: {
          x: { grid: { color:'rgba(90,111,140,0.05)' }, ticks: { color:'#5a6f8c', font:{size:9}, maxTicksLimit:10 } },
          y: { grid: { color:'rgba(90,111,140,0.08)' }, ticks: { color:'#5a6f8c', font:{size:10}, callback: v => '$' + v.toFixed(2) } }
        },
        animation: { duration: 300 }
      }
    });
  } catch(e) {}
}

function computeSMA(d, p) {
  const r = new Array(d.length).fill(null);
  for (let i = p - 1; i < d.length; i++) { let s = 0; for (let j = 0; j < p; j++) s += d[i - j]; r[i] = s / p; }
  return r;
}
function computeEMA(d, p) {
  const r = new Array(d.length).fill(null);
  if (d.length < p) return r;
  const k = 2 / (p + 1);
  let e = d.slice(0, p).reduce((a, b) => a + b, 0) / p;
  r[p - 1] = e;
  for (let i = p; i < d.length; i++) { e = (d[i] - e) * k + e; r[i] = e; }
  return r;
}
function computeBB(d, p, ns) {
  const m = computeSMA(d, p);
  const u = new Array(d.length).fill(null), l = new Array(d.length).fill(null);
  for (let i = p - 1; i < d.length; i++) {
    if (m[i] === null) continue;
    let ss = 0; for (let j = 0; j < p; j++) ss += Math.pow(d[i - j] - m[i], 2);
    const s = Math.sqrt(ss / p);
    u[i] = m[i] + ns * s; l[i] = m[i] - ns * s;
  }
  return { upper: u, middle: m, lower: l };
}

async function fetchAnalytics() {
  try {
    const r = await fetch('/api/analytics');
    const a = await r.json();
    $('sharpe').textContent = fmt(a.sharpe_ratio);
    $('sortino').textContent = fmt(a.sortino_ratio);
    $('winrate').textContent = fmt(a.win_rate_pct, 1) + '%';
    $('profit-factor').textContent = fmt(a.profit_factor);
    $('cagr').textContent = fmt(a.cagr_pct, 1) + '%';
    $('maxdd').textContent = '-' + fmt(Math.abs(a.max_drawdown_pct || 0)) + '%';
    $('expectancy').textContent = fmtCurr(a.expectancy || 0);
    $('var95').textContent = fmtCurr(a.var_95 || 0);
  } catch(e) {}
}

async function fetchOpenOrders() {
  try {
    const r = await fetch('/api/orders/open');
    const d = await r.json();
    const tb = $('orders-body'), em = $('orders-empty');
    const badge = $('orders-badge');
    if (!d.orders || !d.orders.length) {
      tb.innerHTML = ''; if (em) em.style.display = 'block';
      if (badge) badge.textContent = '0'; return;
    }
    if (em) em.style.display = 'none';
    if (badge) badge.textContent = d.orders.length;
    tb.innerHTML = d.orders.map(o => `
      <tr>
        <td class="mono" style="font-size:10px;color:var(--text-tertiary)">${o.id}</td>
        <td><strong>${o.symbol}</strong></td>
        <td>${o.order_type}</td>
        <td class="${o.side === 'BUY' ? 'badge-buy' : 'badge-sell'}">${o.side}</td>
        <td>${(o.quantity - o.filled_quantity).toFixed(0)}/${o.quantity.toFixed(0)}</td>
        <td class="mono">${o.price ? fmtCurr(o.price) : 'MKT'}</td>
        <td class="badge-${o.status.toLowerCase()}">${o.status}</td>
        <td><button class="btn btn-sm btn-danger" onclick="cancelOrder('${o.id}')">Cancel</button></td>
      </tr>
    `).join('');
  } catch(e) {}
}

async function fetchRecentTrades() {
  try {
    const r = await fetch('/api/trades');
    const d = await r.json();
    const tb = $('trades-body');
    const badge = $('trades-badge');
    if (!tb) return;
    if (badge) badge.textContent = d.trades ? d.trades.length : 0;
    if (!d.trades || !d.trades.length) {
      tb.innerHTML = '<tr><td colspan="7" class="empty-state">No trades yet</td></tr>';
      return;
    }
    tb.innerHTML = d.trades.slice(0, 30).map(t => `
      <tr>
        <td class="mono" style="font-size:10px;color:var(--text-tertiary)">${fmtTime(t.timestamp)}</td>
        <td><strong>${t.symbol}</strong></td>
        <td class="${t.side === 'BUY' ? 'badge-buy' : 'badge-sell'}">${t.side}</td>
        <td>${t.quantity}</td>
        <td class="mono">${fmtCurr(t.price)}</td>
        <td class="mono">${fmtCurr(t.commission)}</td>
        <td class="mono ${cls(t.pnl)}">${t.pnl >= 0 ? '+' : ''}${fmtCurr(t.pnl)}</td>
      </tr>
    `).join('');
    addNewTrades(d.trades);
  } catch(e) {}
}

function toggleOrderFields() {
  const type = $('order-type').value;
  $('price-row').style.display = (type === 'LIMIT' || type === 'STOP_LIMIT') ? '' : 'none';
  $('stop-row').style.display = (type === 'STOP' || type === 'STOP_LIMIT') ? '' : 'none';
  $('trail-row').style.display = (type === 'TRAILING_STOP') ? '' : 'none';
}

async function placeOrder() {
  const symbol = $('order-symbol').value;
  const side = $('order-side').value;
  const type = $('order-type').value;
  const qty = parseFloat($('order-qty').value);
  const price = parseFloat($('order-price').value) || null;
  const stop = parseFloat($('order-stop').value) || null;
  const trail = parseFloat($('order-trail').value) || null;
  const tif = $('order-tif').value;
  const msg = $('order-msg');
  if (!qty || qty <= 0) { msg.textContent = 'Invalid quantity'; return; }
  try {
    const r = await fetch('/api/orders', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({symbol, order_type: type, side, quantity: qty, price, stop_price: stop, trail_percent: trail, time_in_force: tif})
    });
    const result = await r.json();
    if (r.ok) {
      msg.innerHTML = `<span style="color:var(--green)">Order placed: ${result.order.id}</span>`;
      fetchOpenOrders();
    } else {
      msg.innerHTML = `<span style="color:var(--red)">${result.detail || 'Error'}</span>`;
    }
  } catch(e) {
    msg.innerHTML = `<span style="color:var(--red)">Network error</span>`;
  }
}

async function cancelOrder(id) {
  await fetch(`/api/orders/${id}/cancel`, {method: 'POST'});
  fetchOpenOrders();
}

async function toggleAutoTrade() {
  const en = $('auto-toggle').checked;
  const st = $('auto-status');
  st.textContent = en ? 'Active' : 'Disabled';
  st.className = 'toggle-label' + (en ? ' active' : '');
  await applyAutoConfig();
}

async function applyAutoConfig() {
  const en = $('auto-toggle').checked;
  const mp = parseInt($('max-pos').value) || 5;
  const ps = parseFloat($('pos-size').value) || 10;
  const mc = parseFloat($('min-conf').value) || 0.30;
  const sl = parseFloat($('stop-loss').value) || 7;
  const tp = parseFloat($('take-profit').value) || 14;
  await fetch('/api/auto-trade', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({enabled: en, max_positions: mp, position_size_pct: ps / 100, min_confidence: mc, stop_loss_pct: sl / 100, take_profit_pct: tp / 100})
  });
}

async function resetPortfolio() {
  if (!confirm('Reset portfolio to initial state?')) return;
  await fetch('/api/reset', {method: 'POST'});
  equityData = [];
  allTradeLog = [];
  seenTradeKeys = new Set();
  const body = $('trade-log-body');
  if (body) { body.innerHTML = '<div class="trade-log-empty" id="trade-log-empty"><div class="icon">📁</div><div>No trades yet</div><div style="font-size:10px;margin-top:4px">Trades appear here in real-time</div></div>'; }
  if (equityChartInst) { equityChartInst.destroy(); equityChartInst = null; }
  fetchOpenOrders();
  fetchRecentTrades();
}

async function runBacktest() {
  const sym = $('backtest-symbol').value;
  const div = $('backtest-results');
  div.innerHTML = '<span style="color:var(--text-tertiary)">Running...</span>';
  try {
    const r = await fetch(`/api/backtest/${sym}`);
    const res = await r.json();
    div.innerHTML = `<div class="bt-grid">
      <div class="bt-item"><div class="blabel">Return</div><div class="bvalue ${cls(res.total_return_pct)}">${res.total_return_pct >= 0 ? '+' : ''}${fmt(res.total_return_pct)}%</div></div>
      <div class="bt-item"><div class="blabel">Final Equity</div><div class="bvalue">${fmtCurr(res.final_equity)}</div></div>
      <div class="bt-item"><div class="blabel">Sharpe</div><div class="bvalue">${fmt(res.sharpe)}</div></div>
      <div class="bt-item"><div class="blabel">Max DD</div><div class="bvalue" style="color:var(--red)">${fmt(res.max_drawdown)}%</div></div>
      <div class="bt-item"><div class="blabel">Win Rate</div><div class="bvalue">${fmt(res.win_rate, 1)}%</div></div>
      <div class="bt-item"><div class="blabel">Profit Factor</div><div class="bvalue">${fmt(res.profit_factor)}</div></div>
      <div class="bt-item"><div class="blabel">Trades</div><div class="bvalue">${res.total_trades}</div></div>
    </div>`;
  } catch(e) { div.innerHTML = '<span style="color:var(--red)">Failed</span>'; }
}

async function runMonteCarlo() {
  const sym = $('backtest-symbol').value;
  const div = $('backtest-results');
  div.innerHTML = '<span style="color:var(--text-tertiary)">Monte Carlo (50 sims)...</span>';
  try {
    const r = await fetch(`/api/backtest/monte-carlo/${sym}`);
    const res = await r.json();
    const mc = res.monte_carlo;
    div.innerHTML = `<div style="font-size:11px;font-weight:600;color:var(--text-secondary);margin-bottom:6px">Monte Carlo &mdash; 50 Simulations</div>
      <div class="bt-grid">
        <div class="bt-item"><div class="blabel">Mean</div><div class="bvalue ${cls(mc.mean)}">${mc.mean >= 0 ? '+' : ''}${fmt(mc.mean)}%</div></div>
        <div class="bt-item"><div class="blabel">Median</div><div class="bvalue">${mc.median >= 0 ? '+' : ''}${fmt(mc.median)}%</div></div>
        <div class="bt-item"><div class="blabel">Std Dev</div><div class="bvalue">±${fmt(mc.std)}%</div></div>
        <div class="bt-item"><div class="blabel">95%ile</div><div class="bvalue" style="color:var(--green)">+${fmt(mc.percentile_95)}%</div></div>
        <div class="bt-item"><div class="blabel">5%ile</div><div class="bvalue" style="color:var(--red)">${fmt(mc.percentile_5)}%</div></div>
        <div class="bt-item"><div class="blabel">Range</div><div class="bvalue">${fmt(mc.percentile_95 - mc.percentile_5)}%</div></div>
      </div>`;
  } catch(e) { div.innerHTML = '<span style="color:var(--red)">Failed</span>'; }
}

function updateClock() {
  const now = new Date();
  $('clock').textContent = now.toLocaleTimeString('en-US', {hour:'2-digit', minute:'2-digit', second:'2-digit'});
}

document.addEventListener('DOMContentLoaded', init);
