/* ui.js - Orbital Telemetry UI Kit (ES Module)
   Shared component builders, utilities, and constants for all pages.
   Import with: import { panel, hbars, badge, ... } from './ui.js' (app.js) or '../ui.js' (pages) */

// --- Configuration & Constants ---
export const CFG = { MODE: 'auto', API: '/api' };

export const NAV = [
  ['index.html', 'Home', 'home', 'home', 'Home'],
  ['explorer.html', 'Global Explorer', 'explorer', 'travel_explore', 'Explore'],
  ['compare.html', 'Compare', 'compare', 'compare_arrows', 'Compare'],
  ['predict.html', 'Predict', 'predict', 'speed', 'Predict'],
  ['spacex.html', 'SpaceX', 'spacex', 'flight_takeoff', 'SpaceX'],
  ['launches.html', 'Next Launches', 'launches', 'schedule', 'Launches'],
  ['today.html', 'Space Today', 'today', 'satellite_alt', 'Today'],
  ['performance.html', 'Performance', 'performance', 'analytics', 'Model'],
  ['about.html', 'About', 'about', 'dns', 'About']
];

export const PAGES = {};

export const COL = {
  cy: '#22D3EE',
  vi: '#8B5CF6',
  ok: '#22C55E',
  er: '#EF4444',
  wa: '#F59E0B',
  mu: '#94A3B8'
};

export const PILL = 'inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-surface-container border font-mono text-mono-sm shrink-0';

export const BARC = ['bg-primary', 'bg-secondary', 'bg-warning', 'bg-success'];

export const FIELD = 'bg-surface-container border border-outline rounded-DEFAULT px-gutter-sm py-2 font-mono text-mono-md text-on-surface focus:border-primary focus:ring-primary w-full';

export const LABEL = 'font-mono text-mono-sm text-on-surface-variant uppercase';

export const BTN_P = 'btn-mission-primary inline-flex items-center justify-center gap-gutter-sm min-h-[48px] px-gutter-xl py-gutter-sm rounded-md bg-primary text-on-primary font-label text-label-lg hover:bg-on-primary-container focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary active:scale-[0.98] transition duration-state-change';

export const BTN_S = 'inline-flex items-center justify-center gap-gutter-sm min-h-[48px] px-gutter-xl py-gutter-sm rounded-md bg-surface-container/80 backdrop-blur-md border border-primary/40 text-on-surface font-label text-label-lg hover:border-primary hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary active:scale-[0.98] transition duration-state-change';

// --- Utility Functions ---
export const $ = (s, r = document) => r.querySelector(s);
export const $$ = (s, r = document) => [...r.querySelectorAll(s)];

export const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

export const num = n => Number(n).toLocaleString();

export const pct = (x, d = 1) => (x * 100).toFixed(d) + '%';

export const dash = v => v == null || v === '' ? '—' : esc(v);

export const qs = o => new URLSearchParams(Object.entries(o).filter(([, v]) => v !== '' && v != null)).toString();

export const debounce = (f, ms = 250) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => f(...a), ms) }; };

export const ageTxt = s => {
  const t = Math.round(s || 0);
  if (t < 60) return t + ' s ago';
  const m = Math.round(t / 60);
  return m < 90 ? m + ' min ago' : Math.round(m / 60) + ' h ago';
};

export const icon = n => `<span class="material-symbols-outlined" aria-hidden="true">${n}</span>`;

export const when = iso => new Date(iso).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' });

export const utc = iso => new Date(iso).toISOString().slice(0, 16).replace('T', ' ') + ' UTC';

export const p2 = n => String(n).padStart(2, '0');

export const download = (name, text) => {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([text], { type: 'text/csv' }));
  a.download = name;
  a.click();
  URL.revokeObjectURL(a.href);
};

export const csvCell = v => /[",\n]/.test(v) ? `"${String(v).replace(/"/g, '""')}"` : v;

export const opts = (a, all) => (all ? `<option value="">${all}</option>` : '') + a.map(x => `<option>${esc(x)}</option>`).join('');

// --- Source Badge ---
export function badge(m) {
  const s = m && m.source;
  const [bd, dot, t, pulse] = s === 'live'
    ? ['border-success/40 text-success', 'bg-success', 'Live', 1]
    : s === 'cache'
    ? ['border-warning/40 text-warning', 'bg-warning', 'Cached ' + ageTxt(m.age_seconds)]
    : s === 'snapshot'
    ? ['border-outline text-on-surface-variant', 'bg-on-surface-variant', 'Snapshot']
    : ['border-error/40 text-error', 'bg-error', 'Unavailable'];
  return `<span role="status" class="${PILL} ${bd}"><span class="w-2 h-2 rounded-full ${dot} ${pulse ? 'animate-pulse' : ''}" aria-hidden="true"></span>${t}</span>`;
}

export const setBadge = (id, m, extra = '') => {
  const e = $(`[data-b="${id}"]`);
  if (e) e.innerHTML = extra + badge(m);
}

// --- Skeleton & States ---
export const skel = (h = 120) => `<div class="animate-pulse rounded-md bg-surface-container" style="height:${h}px"></div>`;

export const unavailable = (msg = "Couldn't load this data.") =>
  `<div class="flex flex-col items-center justify-center py-8 gap-3 text-center"><p class="font-body text-body-md text-warning">${msg}</p><button type="button" onclick="location.reload()" class="px-4 py-2 rounded-md bg-surface-container border border-warning/40 text-warning font-label text-label-md">Retry</button></div>`;

export const emptyState = (msg = 'No launches match these filters', btn = '') =>
  `<div class="flex flex-col items-center justify-center py-8 gap-3 text-center"><p class="font-body text-body-md text-on-surface-variant">${msg}</p>${btn}</div>`;

// --- Typography Helpers ---
export const eyebrow = t => `<span class="font-mono text-mono-sm text-primary uppercase">${t}</span>`;

export const grad = t => `<span class="bg-gradient-to-r from-primary to-secondary bg-clip-text text-transparent">${t}</span>`;

export const head = (eye, a, b, desc, right = '') => `<section class="flex flex-col md:flex-row md:items-end justify-between gap-gutter-md bg-deep-space/80 rounded-lg p-gutter-sm">
  <div>${eyebrow(eye)}<h1 class="font-display text-display-md-mobile md:text-display-md text-on-surface mt-1">${a} ${grad(b)}</h1><p class="font-body text-body-md text-on-surface-variant mt-1 max-w-prose">${desc}</p></div>
  <div class="flex flex-wrap items-center gap-gutter-sm shrink-0"><span data-slot="through" class="inline-flex items-center px-gutter-sm py-gutter-xs rounded-full bg-surface-container border border-primary/40 text-primary font-mono text-mono-sm">Loading…</span>${right}</div></section>`;

// --- Panel (Glass Card) ---
export const panel = ({ eye = '', title, id = '', cls = '', hud = false, right = '', body = '' }) =>
  `<article class="glass-card ${hud ? 'hud-brackets ' : ''}rounded-lg p-gutter-md md:p-gutter-lg flex flex-col gap-gutter-md ${cls}">
  <header class="flex flex-wrap items-start justify-between gap-gutter-sm"><div>${eye ? eyebrow(eye) + '<br>' : ''}<h2 class="font-headline text-headline-sm text-on-surface">${title}</h2></div><div class="flex items-center gap-2 flex-wrap">${right}${id ? `<span data-b="${id}"></span>` : ''}</div></header>${body}</article>`;

// --- KPI Tile ---
export const tile = (k, v, c = 'text-on-surface') =>
  `<div class="bg-surface-container/70 border border-outline-variant p-2 rounded-DEFAULT min-w-0"><div class="font-mono text-mono-sm text-on-surface-variant uppercase">${k}</div><div class="font-mono text-mono-md ${c} mt-0.5 tabular-nums truncate">${v}</div></div>`;

// --- Status Pill ---
export const statusPill = s => {
  const c = /^(go|success|active)$/i.test(s)
    ? 'border-success/40 text-success'
    : /fail/i.test(s)
    ? 'border-error/40 text-error'
    : 'border-warning/40 text-warning';
  return `<span class="inline-flex items-center px-2.5 py-0.5 rounded-full bg-surface-container border ${c} font-mono text-mono-sm shrink-0">${dash(s)}</span>`;
};

// --- Horizontal Bar Chart List ---
export const hbars = (a, { fmt = num, color } = {}) => {
  const mx = Math.max(...a.map(x => x.value), 1e-9);
  return `<div class="flex flex-col gap-gutter-sm">${a.map((x, i) => `
    <div class="flex flex-col gap-1">
      <div class="flex justify-between gap-3 font-mono text-mono-sm">
        <span class="truncate">${esc(x.label)}</span>
        <span class="text-primary tabular-nums shrink-0">${fmt(x.value)}${x.sub ? ` <span class="text-on-surface-variant">${esc(x.sub)}</span>` : ''}</span>
      </div>
      <div class="h-2 rounded-full bg-surface-container">
        <div class="h-2 rounded-full ${color || BARC[i % 4]}" style="width:${Math.max(2, x.value / mx * 100).toFixed(1)}%"></div>
      </div>
    </div>`).join('')}</div>`;
};

// --- Data Table ---
export const table = (cols, rows) => `<div class="overflow-x-auto border border-outline-variant rounded-md"><table class="w-full text-left border-collapse"><thead class="bg-surface-container text-on-surface-variant font-mono text-mono-sm uppercase border-b border-outline-variant"><tr>${cols.map(c => `<th class="py-3 px-4 whitespace-nowrap ${c[2] === 'r' ? 'text-right' : ''}">${c[0]}</th>`).join('')}</tr></thead><tbody class="divide-y divide-outline-variant/60 font-mono text-mono-sm">${rows.map(r => `<tr class="hover:bg-surface-container/40">${cols.map(c => `<td class="py-3 px-4 whitespace-nowrap ${c[2] === 'r' ? 'text-right tabular-nums' : ''}">${c[1](r)}</td>`).join('')}</tr>`).join('') || `<tr><td colspan="99" class="py-6 px-4 text-center text-on-surface-variant">No data</td></tr>`}</tbody></table></div>`;

// --- Toast Notifications ---
export const toast = (msg, t = '') => {
  let r = $('#toasts');
  if (!r) {
    r = document.createElement('div');
    r.id = 'toasts';
    r.className = 'fixed bottom-24 md:bottom-6 right-4 z-[100] flex flex-col gap-2';
    document.body.append(r);
  }
  const e = document.createElement('div');
  e.className = `glass-card rounded-md px-4 py-2 font-mono text-mono-sm ${t === 'er' ? 'text-error border-error/50' : 'text-on-surface'}`;
  e.textContent = msg;
  r.append(e);
  setTimeout(() => e.remove(), 4000);
};

// --- Odometer Digits (KPI Style) ---
export const digits = (str, accent = 'text-primary') => {
  const d = [...str];
  const last = d.map((c, i) => /\d/.test(c) ? i : -1).filter(i => i >= 0).pop();
  return d.map((c, i) => /\d/.test(c)
    ? `<span class="odometer-slot px-1.5 md:px-2 py-0.5 md:py-1 rounded-sm ${i === last ? accent : ''}">${c}</span>`
    : `<span class="text-on-surface-variant">${c}</span>`).join('');
};

export function counter(el, to, { d = 0, suf = '', accent } = {}) {
  const t0 = performance.now();
  const fmt = v => v.toLocaleString(undefined, { minimumFractionDigits: d, maximumFractionDigits: d });
  (function f(t) {
    const p = Math.min((t - t0) / 1200, 1);
    const e = 1 - (1 - p) ** 3;
    el.innerHTML = digits(fmt(to * e), accent) + (suf ? `<span class="text-title-lg ml-1">${suf}</span>` : '');
    if (p < 1) requestAnimationFrame(f);
  })(t0);
}

// --- Countdown Timer (single RAF loop) ---
export function tick() {
  const now = Date.now();
  const parts = iso => {
    let s = Math.floor((new Date(iso) - now) / 1000);
    const pre = s < 0 ? 'T+' : '';
    s = Math.abs(s);
    return { pre, d: Math.floor(s / 86400), h: Math.floor(s % 86400 / 3600), m: Math.floor(s % 3600 / 60), s: s % 60 };
  };
  $$('[data-t]').forEach(e => {
    const t = parts(e.dataset.t);
    e.textContent = `${t.pre}${p2(t.d)}d : ${p2(t.h)}h : ${p2(t.m)}m : ${p2(t.s)}s`;
  });
  $$('[data-cd]').forEach(b => {
    const t = parts(b.dataset.cd);
    for (const k of ['d', 'h', 'm', 's']) {
      const e = $(`[data-u=${k}]`, b);
      if (e) e.textContent = p2(t[k]);
    }
  });
}

// Start the single RAF loop for all countdowns
let _tickRaf = null;
export function startTickLoop() {
  if (_tickRaf) return;
  function loop() {
    tick();
    _tickRaf = requestAnimationFrame(loop);
  }
  loop();
}

export function stopTickLoop() {
  if (_tickRaf) {
    cancelAnimationFrame(_tickRaf);
    _tickRaf = null;
  }
}

// --- Plotly Chart Helpers ---
export function plot(id, data, lay = {}) {
  const g = {
    gridcolor: '#1E293B',
    zerolinecolor: '#334155',
    linecolor: '#334155',
    tickfont: { family: 'JetBrains Mono', size: 11, color: COL.mu }
  };
  const el = typeof id === 'string' ? document.getElementById(id) : id;
  return Plotly.react(el, data, {
    paper_bgcolor: 'rgba(0,0,0,0)',
    plot_bgcolor: 'rgba(0,0,0,0)',
    font: { family: 'Space Grotesk', color: COL.mu, size: 12 },
    margin: { l: 44, r: 12, t: 10, b: 36 },
    legend: { orientation: 'h', y: 1.16, font: { family: 'JetBrains Mono', size: 11 } },
    hoverlabel: { bgcolor: '#0B1020', bordercolor: '#22D3EE', font: { family: 'JetBrains Mono', color: '#F1F5F9' } },
    ...lay,
    xaxis: { ...g, ...lay.xaxis },
    yaxis: { ...g, ...lay.yaxis }
  }, { responsive: true, displayModeBar: false });
}

export const chartBox = (id, h = 260) => `<div id="${id}" class="bg-deep-space/70 border border-outline-variant rounded-md p-gutter-sm" style="height:${h}px"></div>`;