import {
  api, summary, dataMode, CFG,
  panel, chartBox, skel, unavailable, emptyState,
  head, hbars, table, opts, badge, setBadge, COL,
  icon, esc, num, pct, download, csvCell,
  when, utc, debounce, qs, LABEL, FIELD, BTN_P, BTN_S, dash,
  toast,
  PAGES, plot, $, $$
} from '../app.js';

PAGES.compare = async m => {
  m.innerHTML = head('AGENCY BENCHMARKING', 'Compare', 'Organisations', 'Select 2 to 4 launch providers to benchmark total launches, reliability, active years, and favourite vehicles.') +
  `<section class="glass-card rounded-lg p-gutter-md flex flex-col gap-gutter-sm">
    <div class="flex flex-wrap items-center justify-between gap-gutter-sm">
      <div class="flex items-center gap-gutter-sm"><span class="font-mono text-mono-sm text-on-surface-variant uppercase">Selected (2–4):</span><span id="org-hint" class="font-mono text-mono-sm text-primary"></span></div>
      <input id="org-q" type="search" placeholder="Search all organisations…" aria-label="Search all organisations" class="${FIELD} sm:w-72">
    </div>
    <div id="chips" class="flex flex-wrap items-center gap-gutter-sm">${skel(36)}</div>
   </section>
   <section id="cards" class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-gutter-lg items-stretch"></section>
   <section class="grid grid-cols-1 lg:grid-cols-2 gap-gutter-lg items-stretch">
    ${panel({ eye: 'CADENCE', title: 'Launches Per Year', id: 'c1', body: chartBox('c1', 300) })}
    ${panel({ eye: 'RELIABILITY', title: 'Success Rate Per Year (%)', id: 'c2', body: chartBox('c2', 300) })}
   </section>`;
  const o = await api('/organisations');
  if (!o.data) { $('#chips').innerHTML = unavailable(); return }
  const THEME = [['primary', 'text-primary', COL.cy, 'bg-primary-container border-primary text-on-primary-container'], ['secondary', 'text-on-secondary-container', COL.vi, 'bg-secondary-container border-secondary text-on-secondary-container'], ['success', 'text-success', COL.ok, 'bg-surface-container border-success text-success'], ['warning', 'text-warning', COL.wa, 'bg-surface-container border-warning text-warning']];
  const top30 = o.data.slice(0, 30);
  let sel = o.data.slice(0, 4).map(x => x.name), q = '';
  const chips = () => {
    const list = q ? o.data.filter(x => x.name.toLowerCase().includes(q) || x.country.toLowerCase().includes(q)) : [...top30, ...o.data.slice(30).filter(x => sel.includes(x.name))];
    $('#org-hint').textContent = q ? `${list.length} match${list.length === 1 ? '' : 'es'} of ${o.data.length}` : `Top ${Math.min(30, o.data.length)} of ${o.data.length} organisations`;
    $('#chips').innerHTML = list.length ? list.map(x => { const i = sel.indexOf(x.name); return `<button type="button" data-n="${esc(x.name)}" class="px-3 py-1.5 rounded-full border font-mono text-mono-sm ${i >= 0 ? THEME[i][3] : 'bg-surface-container border-outline text-on-surface-variant hover:border-primary'}">${i >= 0 ? '✓' : '+'} ${esc(x.name)}</button>` }).join('') : `<span class="font-mono text-mono-sm text-on-surface-variant">No organisations match "${esc(q)}"</span>`;
  };
  const draw = async () => {
    chips();
    const r = await api('/compare?orgs=' + encodeURIComponent(sel.join(',')));
    setBadge('c1', r.meta); setBadge('c2', r.meta);
    if (!r.data) { $('#cards').innerHTML = `<div class="col-span-full">${unavailable()}</div>`; return }
    $('#cards').innerHTML = r.data.map((d, i) => { const t = THEME[i]; return `<article class="glass-card hud-brackets rounded-lg p-gutter-md md:p-gutter-lg flex flex-col gap-gutter-md border-t-2 border-t-${t[0]}">
      <div class="flex items-center justify-between gap-2"><div class="min-w-0"><h2 class="font-headline text-headline-sm text-on-surface truncate">${esc(d.name)}</h2><p class="font-mono text-mono-sm text-on-surface-variant">${esc(d.country)}</p></div><span class="w-3 h-3 rounded-full bg-${t[0]} shrink-0"></span></div>
      <div class="grid grid-cols-2 gap-gutter-sm font-mono">
       <div class="bg-surface-container/70 p-2 rounded-DEFAULT"><div class="text-mono-sm text-on-surface-variant">LAUNCHES</div><div class="text-mono-lg ${t[1]} tabular-nums">${num(d.launches)}</div></div>
       <div class="bg-surface-container/70 p-2 rounded-DEFAULT"><div class="text-mono-sm text-on-surface-variant">SUCCESS</div><div class="text-mono-lg text-success tabular-nums">${pct(d.rate)}</div></div>
       <div class="bg-surface-container/70 p-2 rounded-DEFAULT"><div class="text-mono-sm text-on-surface-variant">ACTIVE</div><div class="text-mono-sm text-on-surface mt-1">${d.first}–${d.last}</div></div>
       <div class="bg-surface-container/70 p-2 rounded-DEFAULT min-w-0"><div class="text-mono-sm text-on-surface-variant">FAV ROCKET</div><div class="text-mono-sm text-on-surface mt-1 truncate">${dash(d.top_rocket)}</div></div></div></article>` }).join('');
    const t = (k, mode) => r.data.map((d, i) => ({ x: d.series.years, y: k === 'rate' ? d.series.rate.map(v => v == null ? null : v * 100) : d.series[k], name: d.name, type: 'scatter', mode, connectgaps: false, line: { color: THEME[i][2], width: 2.5 } }));
    plot('c1', t('launches', 'lines')); plot('c2', t('rate', 'lines+markers'), { yaxis: { ticksuffix: '%', range: [0, 102] } });
  };
  $('#org-q').addEventListener('input', e => { q = e.target.value.trim().toLowerCase(); chips() });
  $('#chips').addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; const n = b.dataset.n, i = sel.indexOf(n);
    if (i >= 0) { if (sel.length <= 2) return toast('Pick at least 2 organisations'); sel.splice(i, 1) } else { if (sel.length >= 4) return toast('Maximum 4 organisations'); sel.push(n) } draw() });
  draw();
};