import {
  api, summary, dataMode, CFG,
  panel, chartBox, skel, unavailable, emptyState,
  head, hbars, table, opts, badge, setBadge, COL,
  icon, esc, num, pct, download, csvCell,
  when, utc, debounce, qs, LABEL, FIELD, BTN_P, BTN_S, dash,
  PAGES, plot, $, $$
} from '../app.js';

PAGES.spacex = async m => {
  m.innerHTML = head('FALCON FLEET • LAUNCH ANALYTICS', 'SpaceX', 'Deep Dive', 'Rockets, launch history, pads and booster reuse through 2026.') +
  `<section role="status" class="rounded-lg bg-surface-container border border-primary/40 px-gutter-md md:px-gutter-lg py-gutter-md flex items-center gap-gutter-md"><span class="material-symbols-outlined text-primary text-title-lg" aria-hidden="true">verified</span><p class="font-body text-body-md text-on-surface"><strong class="text-primary">Data through 2026:</strong> Fleet specs, Launch Timeline, Pads, and Recent Missions come from our 2026 CSV dataset. Explore global history on <a class="text-primary underline" href="explorer.html">Global Explorer</a>, <a class="text-primary underline" href="compare.html">Compare</a>, and <a class="text-primary underline" href="launches.html">Next Launches</a>.</p></section>
   <section id="kpi" class="grid grid-cols-2 lg:grid-cols-4 gap-gutter-md"></section>
   ${panel({ eye: 'LAUNCH VEHICLES', title: 'SpaceX Rocket Fleet', id: 'o', body: '<div id="rk" class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-gutter-lg items-stretch">' + skel(200) + '</div>' })}
   <section class="grid grid-cols-1 lg:grid-cols-2 gap-gutter-lg items-stretch">
    ${panel({ eye: 'CADENCE • 2006–2026', title: 'SpaceX Launch Timeline', id: 'l', body: `<div class="overflow-x-auto pb-2"><div style="min-width:560px">${chartBox('c1', 300)}</div></div>` })}
    ${panel({ eye: 'INFRASTRUCTURE', title: 'Launch Pad Comparison', id: 'p', body: chartBox('c2', 300) })}
   </section>
   ${panel({ eye: 'REUSABILITY • 2013–2022 HISTORICAL ARCHIVE', title: 'Booster Landings &amp; Reuse', id: 'r', body: `<div class="overflow-x-auto pb-2"><div style="min-width:560px">${chartBox('c3', 320)}</div></div>` })}
   ${panel({ eye: 'FLIGHT LOG • LATEST 2026', title: 'Recent SpaceX Missions', id: 'rec', body: '<div id="recent-tbl" class="overflow-x-auto">' + skel(180) + '</div>' })}`;

  const [o, l, d] = await Promise.all([api('/spacex/overview'), api('/spacex/launches'), api('/spacex/landings')]);
  setBadge('o', o.meta); setBadge('l', l.meta); setBadge('p', l.meta); setBadge('r', d.meta); setBadge('rec', l.meta);

  if (l.data && l.data.kpis) {
    const k = l.data.kpis;
    $('#kpi').innerHTML = [
      ['TOTAL LAUNCHES', num(k.total), '2006–2026'],
      ['SUCCESS RATE', pct(k.success_rate), 'All-time'],
      ['PEAK YEAR', String(k.peak_year), `${num(k.peak_count)} launches`],
      ['2026 LAUNCHES', num(k.launches_2026), 'Through Dec 2026'],
    ].map(([lbl, val, sub]) => `<article class="glass-card hud-brackets rounded-lg p-gutter-md flex flex-col gap-1"><span class="font-mono text-mono-sm text-on-surface-variant">${lbl}</span><span class="font-headline text-headline-md text-on-surface">${val}</span><span class="font-mono text-mono-sm text-primary">${sub}</span></article>`).join('');
  }

  const rate = r => r >= .95 ? 'text-success' : r >= .7 ? 'text-primary' : 'text-warning';
  $('#rk').innerHTML = o.data ? o.data.map(r => `<article class="glass-card hud-brackets rounded-lg p-gutter-lg flex flex-col gap-gutter-md ${r.name === 'Falcon 9' ? 'border-primary/50' : ''}"><header class="flex items-center justify-between gap-2"><h3 class="font-headline text-headline-sm text-on-surface">${esc(r.name)}</h3></header>
    <div class="grid grid-cols-2 gap-gutter-sm font-mono text-mono-sm">${[['HEIGHT', r.height_m != null ? r.height_m + ' m' : null], ['MASS', r.mass_kg != null ? num(r.mass_kg) + ' kg' : null], ['STAGES', r.stages], ['FIRST FLIGHT', r.first_flight]].map(([k, v]) => `<div class="bg-surface-container/70 p-2 rounded-DEFAULT"><div class="text-on-surface-variant">${k}</div><div class="text-on-surface mt-0.5">${dash(v)}</div></div>`).join('')}</div>
    <div class="pt-gutter-sm border-t border-outline-variant flex justify-between font-mono text-mono-sm"><span class="text-on-surface-variant">SUCCESS RATE</span><span class="${rate(r.success_rate)}">${r.success_rate != null ? pct(r.success_rate) : '—'}</span></div></article>`).join('') : unavailable();

  if (l.data) {
    plot('c1', [
      { x: l.data.years, y: l.data.success, type: 'bar', name: 'Success', marker: { color: COL.ok }, hovertemplate: 'Success: %{y}<extra></extra>' },
      { x: l.data.years, y: l.data.failure, type: 'bar', name: 'Failure', marker: { color: COL.er }, hovertemplate: 'Failure: %{y}<extra></extra>' }
    ], { barmode: 'stack', bargap: .2, hovermode: 'closest', xaxis: { dtick: 2 } });

    const pads = [...l.data.pads].sort((a, b) => a.launches - b.launches);
    plot('c2', [
      {
        y: pads.map(p => p.pad),
        x: pads.map(p => p.launches),
        type: 'bar',
        orientation: 'h',
        marker: { color: pads.map((_, i) => [COL.ok, COL.wa, COL.vi, COL.cy, '#38bdf8', '#a78bfa'][i % 6]) },
        hovertemplate: '%{y}: %{x} launches<extra></extra>'
      }
    ], { margin: { l: 150, r: 20, t: 10, b: 36 }, xaxis: { title: 'Launches' }, yaxis: { automargin: true } });

    if (l.data.recent && l.data.recent.length) {
      $('#recent-tbl').innerHTML = `<table class="w-full text-left border-collapse font-mono text-mono-sm">
        <thead><tr class="border-b border-outline-variant text-on-surface-variant"><th class="py-2 pr-4">DATE</th><th class="py-2 pr-4">ROCKET</th><th class="py-2 pr-4">MISSION</th><th class="py-2 pr-4">PAD</th><th class="py-2">STATUS</th></tr></thead>
        <tbody>${l.data.recent.map(r => `<tr class="border-b border-outline-variant/40">
          <td class="py-2 pr-4 text-on-surface-variant whitespace-nowrap">${esc(r.date)}</td>
          <td class="py-2 pr-4 text-on-surface whitespace-nowrap">${esc(r.rocket)}</td>
          <td class="py-2 pr-4 text-on-surface">${esc(r.tag)}</td>
          <td class="py-2 pr-4 text-on-surface-variant whitespace-nowrap">${esc(r.pad)}</td>
          <td class="py-2"><span class="px-2 py-0.5 rounded-DEFAULT ${r.failed ? 'bg-error/20 text-error' : 'bg-success/20 text-success'}">${r.failed ? 'FAILURE' : 'SUCCESS'}</span></td>
        </tr>`).join('')}</tbody></table>`;
    } else {
      $('#recent-tbl').innerHTML = emptyState('No recent missions available.');
    }
  } else {
    $('#c1').innerHTML = $('#c2').innerHTML = unavailable();
    $('#recent-tbl').innerHTML = unavailable();
  }

  if (d.data) {
    plot('c3', [
      { x: d.data.years, y: d.data.attempts, type: 'bar', name: 'Attempts', marker: { color: '#334155' }, hovertemplate: 'Attempts: %{y}<extra></extra>' },
      { x: d.data.years, y: d.data.landed, type: 'bar', name: 'Landed', marker: { color: COL.ok }, hovertemplate: 'Landed: %{y}<extra></extra>' },
      { x: d.data.years, y: d.data.reused, type: 'scatter', mode: 'lines+markers', name: 'Reused', line: { color: COL.cy, width: 3 }, hovertemplate: 'Reused: %{y}<extra></extra>' }
    ], { barmode: 'group', bargap: .2, hovermode: 'closest' });
  } else {
    $('#c3').innerHTML = unavailable();
  }
};
