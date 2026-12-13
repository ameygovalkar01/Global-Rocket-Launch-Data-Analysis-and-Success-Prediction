import {
  api, summary, dataMode, CFG,
  panel, chartBox, skel, unavailable, emptyState,
  head, hbars, table, opts, badge, setBadge, COL,
  icon, esc, num, pct, download, csvCell,
  when, utc, debounce, qs, LABEL, FIELD, BTN_P, BTN_S, dash,
  PAGES, plot, $, $$
} from '../app.js';

PAGES.spacex = async m => {
  m.innerHTML = head('FALCON FLEET • HISTORICAL ARCHIVE', 'SpaceX', 'Deep Dive', 'Rockets, launch history, pads and booster reuse.') +
  `<section role="status" class="rounded-lg bg-surface-container border border-warning/60 px-gutter-md md:px-gutter-lg py-gutter-md flex items-center gap-gutter-md"><span class="material-symbols-outlined text-warning text-title-lg" aria-hidden="true">info</span><p class="font-body text-body-md text-on-surface"><strong class="text-warning">Archive Notice:</strong> The SpaceX API snapshot below is historical only (no new launches added since 2024). SpaceX launch records through 2026 come from our CSV dataset on <a class="text-primary underline" href="explorer.html">Global Explorer</a>, <a class="text-primary underline" href="compare.html">Compare</a>, and <a class="text-primary underline" href="predict.html">Predict</a>, while live upcoming launches are on <a class="text-primary underline" href="launches.html">Next Launches</a>.</p></section>
   ${panel({ eye: 'LAUNCH VEHICLES', title: 'SpaceX Rocket Fleet', id: 'o', body: '<div id="rk" class="grid grid-cols-1 md:grid-cols-3 gap-gutter-lg items-stretch">' + skel(200) + '</div>' })}
   <section class="grid grid-cols-1 lg:grid-cols-2 gap-gutter-lg items-stretch">
    ${panel({ eye: 'CADENCE • ALL YEARS', title: 'SpaceX Launch Timeline', id: 'l', body: chartBox('c1', 300) })}
    ${panel({ eye: 'INFRASTRUCTURE', title: 'Launch Pad Comparison', id: 'p', body: chartBox('c2', 300) })}
   </section>
   ${panel({ eye: 'REUSABILITY', title: 'Booster Landings &amp; Reuse', id: 'r', body: chartBox('c3', 320) })}`;
  const [o, l, d] = await Promise.all([api('/spacex/overview'), api('/spacex/launches'), api('/spacex/landings')]);
  setBadge('o', o.meta); setBadge('l', l.meta); setBadge('p', l.meta); setBadge('r', d.meta);
  const rate = r => r >= .95 ? 'text-success' : r >= .7 ? 'text-primary' : 'text-warning';
  $('#rk').innerHTML = o.data ? o.data.map((r, i) => `<article class="glass-card hud-brackets rounded-lg p-gutter-lg flex flex-col gap-gutter-md ${r.name === 'Falcon 9' ? 'border-primary/50' : ''}"><header class="flex items-center justify-between gap-2"><h3 class="font-headline text-headline-sm text-on-surface">${esc(r.name)}</h3></header>
    <div class="grid grid-cols-2 gap-gutter-sm font-mono text-mono-sm">${[['HEIGHT', r.height_m != null ? r.height_m + ' m' : null], ['MASS', r.mass_kg != null ? num(r.mass_kg) + ' kg' : null], ['STAGES', r.stages], ['FIRST FLIGHT', r.first_flight]].map(([k, v]) => `<div class="bg-surface-container/70 p-2 rounded-DEFAULT"><div class="text-on-surface-variant">${k}</div><div class="text-on-surface mt-0.5">${dash(v)}</div></div>`).join('')}</div>
    <div class="pt-gutter-sm border-t border-outline-variant flex justify-between font-mono text-mono-sm"><span class="text-on-surface-variant">SUCCESS RATE</span><span class="${rate(r.success_rate)}">${r.success_rate != null ? pct(r.success_rate) : '—'}</span></div></article>`).join('') : unavailable();
  if (l.data) {
    plot('c1', [{ x: l.data.years, y: l.data.success, type: 'bar', name: 'Success', marker: { color: COL.ok } }, { x: l.data.years, y: l.data.failure, type: 'bar', name: 'Failure', marker: { color: COL.er } }], { barmode: 'stack', bargap: .2 });
    const pads = [...l.data.pads].sort((a, b) => b.launches - a.launches);
    plot('c2', [{ x: pads.map(p => p.pad), y: pads.map(p => p.launches), type: 'bar', marker: { color: [COL.cy, COL.vi, COL.wa, COL.ok] }, hovertemplate: '%{x}: %{y}<extra></extra>' }], { margin: { l: 44, r: 12, t: 10, b: 70 }, xaxis: { tickangle: -20 } });
  } else { $('#c1').innerHTML = $('#c2').innerHTML = unavailable() }
  if (d.data) plot('c3', [{ x: d.data.years, y: d.data.attempts, type: 'bar', name: 'Landing attempts', marker: { color: '#334155' } }, { x: d.data.years, y: d.data.landed, type: 'bar', name: 'Landed', marker: { color: COL.ok } }, { x: d.data.years, y: d.data.reused, type: 'scatter', mode: 'lines+markers', name: 'Reused boosters', line: { color: COL.cy, width: 3 } }], { barmode: 'group', bargap: .2 });
  else $('#c3').innerHTML = unavailable();
};