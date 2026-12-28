import {
  api, summary, dataMode, CFG,
  panel, chartBox, skel, unavailable, emptyState,
  head, hbars, table, opts, badge, setBadge, COL,
  icon, esc, num, pct, download, csvCell,
  when, utc, debounce, qs, LABEL, FIELD, BTN_P, BTN_S,
  PAGES, plot, $, $$
} from '../app.js';

PAGES.explorer = async m => {
  m.innerHTML = head('HISTORICAL ARCHIVE', 'Global Launch', 'Explorer', 'Filter orbital launches across all years, organisations, and countries. Inspect outcome distributions, rocket families, and mission records.') +
  `<section class="glass-card hud-brackets rounded-lg p-gutter-md md:p-gutter-lg"><div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-12 gap-gutter-md items-end">
    <div class="lg:col-span-3 flex flex-col gap-1"><div class="flex items-center justify-between"><span class="${LABEL}">Year range</span><span id="yr" class="font-mono text-mono-sm text-primary tabular-nums">…</span></div>
      <input id="y0" type="range" aria-label="From year" class="w-full accent-primary cursor-pointer"><input id="y1" type="range" aria-label="To year" class="w-full accent-primary cursor-pointer"></div>
    <div class="lg:col-span-2 flex flex-col gap-1"><label for="country" class="${LABEL}">Country</label><select id="country" class="${FIELD}"></select></div>
    <div class="lg:col-span-2 flex flex-col gap-1"><label for="org" class="${LABEL}">Organisation</label><select id="org" class="${FIELD}"></select></div>
    <div class="lg:col-span-3 flex flex-col gap-1"><span class="${LABEL}">Outcome</span><div id="outcome" class="grid grid-cols-3 gap-1"></div></div>
    <div class="lg:col-span-2 flex flex-col gap-1"><label for="q" class="${LABEL}">Search</label><input id="q" placeholder="rocket, site…" class="${FIELD}"></div>
  </div>
  <div class="mt-3 pt-3 border-t border-outline-variant flex flex-wrap items-center justify-end gap-3">
    <div class="flex items-center gap-2">
      <label for="cat" class="${LABEL}">Category</label>
      <select id="cat" class="${FIELD} min-w-[220px]">
        <option value="">All categories</option>
        <option value="orbital">Orbital</option>
        <option value="failure">Failure (F)</option>
        <option value="experimental_prelaunch">Experimental / Pre-launch (E)</option>
        <option value="unconfirmed_test">Unconfirmed / Test (U)</option>
        <option value="suborbital">Suborbital (e.g. HASTE)</option>
      </select>
    </div>
  </div></section>
  <section class="grid grid-cols-1 lg:grid-cols-12 gap-gutter-lg items-stretch">
    <div class="lg:col-span-7 flex">${panel({ eye: 'OUTCOME BREAKDOWN', title: 'Launches Per Year by Outcome', id: 'c1', cls: 'w-full', right: `<span class="inline-flex items-center gap-1 font-mono text-mono-sm text-success"><span class="w-2.5 h-2.5 rounded-sm bg-success"></span>Success</span><span class="inline-flex items-center gap-1 font-mono text-mono-sm text-error"><span class="w-2.5 h-2.5 rounded-sm bg-error"></span>Failure</span>`, body: chartBox('c1', 280) })}</div>
    <div class="lg:col-span-5 flex">${panel({ eye: 'RELIABILITY TRAJECTORY', title: 'Global Success Rate Trend (%)', id: 'c2', cls: 'w-full', body: chartBox('c2', 280) })}</div>
  </section>
  <section class="grid grid-cols-1 lg:grid-cols-2 gap-gutter-lg items-stretch">
    ${panel({ eye: 'VEHICLES', title: 'Top Rocket Families', id: 'c3', body: '<div id="rk">' + skel(180) + '</div>' })}
    ${panel({ eye: 'GEOGRAPHY', title: 'Launches Per Country', id: 'c4', body: '<div id="ct">' + skel(180) + '</div>' })}
  </section>
  ${panel({ eye: 'RANKINGS • ALL YEARS', title: 'Organisation Leaderboard', id: 'c5', cls: '', body: '<div id="lb">' + skel(180) + '</div>' })}
  ${panel({ eye: 'MISSION RECORDS', title: '<span id="tt">Launches</span>', id: 'c6', right: `<button id="dl" type="button" class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md bg-surface-container border border-primary/40 text-primary font-label text-label-md hover:border-primary">${icon('download')}Download CSV</button>`,
    body: `<div id="tb">${skel(200)}</div><div class="flex items-center justify-between gap-gutter-md"><span id="pgs" class="font-mono text-mono-sm text-on-surface-variant"></span><div class="flex items-center gap-2"><button id="pv" type="button" class="px-4 py-2 rounded-md bg-surface-container border border-outline text-on-surface font-label text-label-md hover:border-primary disabled:opacity-40 disabled:hover:border-outline">← Prev</button><span id="pg" class="font-mono text-mono-sm text-on-surface-variant tabular-nums"></span><button id="nx" type="button" class="px-4 py-2 rounded-md bg-surface-container border border-outline text-on-surface font-label text-label-md hover:border-primary disabled:opacity-40 disabled:hover:border-outline">Next →</button></div></div>` })}`;

  let page = 1, outcome = ''; const SIZE = 15;
  const F = () => ({ y0: +$('#y0').value === +$('#y0').min ? '' : $('#y0').value, y1: +$('#y1').value === +$('#y1').max ? '' : $('#y1').value, country: $('#country').value, org: $('#org').value, outcome, category: $('#cat').value, q: $('#q').value.trim(), include_suborbital: ['suborbital', 'unconfirmed_test', 'experimental_prelaunch'].includes($('#cat').value) ? 'true' : 'false' });
  const [s, orgs, ctr, rk, tr] = await Promise.all([summary(), api('/organisations'), api('/countries'), api('/charts/rockets'), api('/charts/success-trend')]);
  if (s.data) { for (const id of ['y0', 'y1']) { const e = $('#' + id); e.min = s.data.year_min; e.max = s.data.year_max } $('#y0').value = s.data.year_min; $('#y1').value = s.data.year_max }
  const showYr = () => $('#yr').textContent = `${$('#y0').value} – ${$('#y1').value}`; showYr();
  $('#country').innerHTML = opts((ctr.data || []).map(x => x.country), 'All countries'); $('#org').innerHTML = opts((orgs.data || []).map(x => x.name), 'All organisations');
  const segs = [['', 'All', 'bg-primary text-on-primary'], ['success', 'Success', 'bg-surface-container border border-outline text-success hover:border-success'], ['failure', 'Failure', 'bg-surface-container border border-outline text-error hover:border-error']];
  const drawSeg = () => $('#outcome').innerHTML = segs.map(([v, l, c]) => `<button type="button" data-v="${v}" class="min-h-[40px] rounded-DEFAULT font-label text-label-md ${v === outcome ? 'bg-primary text-on-primary' : c.replace('bg-primary text-on-primary', 'bg-surface-container border border-outline text-on-surface-variant hover:border-primary')}">${l}</button>`).join('');
  drawSeg();

  if (tr.data) { plot('c2', [{ x: tr.data.years, y: tr.data.rate.map(v => v * 100), type: 'scatter', mode: 'lines', fill: 'tozeroy', fillcolor: 'rgba(139,92,246,0.12)', line: { color: COL.vi, width: 2.5 }, hovertemplate: '%{x}: %{y:.1f}%<extra></extra>' }], { yaxis: { ticksuffix: '%', range: [Math.max(0, Math.floor(Math.min(...tr.data.rate.map(v => v * 100)) / 10) * 10 - 5), 100] } }) } else $('#c2').innerHTML = unavailable();
  setBadge('c2', tr.meta); setBadge('c3', rk.meta); setBadge('c4', ctr.meta); setBadge('c5', orgs.meta);
  $('#rk').innerHTML = rk.data ? hbars(rk.data.map(r => ({ label: r.name, value: r.launches, sub: pct(r.rate, 0) }))) : unavailable();
  $('#ct').innerHTML = ctr.data ? hbars(ctr.data.slice(0, 8).map(c => ({ label: c.country, value: c.launches, sub: pct(c.rate, 0) }))) : unavailable();
  $('#lb').innerHTML = orgs.data ? table([['Rank', o => `<span class="text-primary">${o.rank}</span>`], ['Organisation', o => `<span class="font-body text-body-md text-on-surface">${esc(o.name)}</span>`], ['Country', o => esc(o.country)], ['Launches', o => num(o.launches), 'r'], ['Success %', o => `<span class="text-success">${pct(o.rate)}</span>`, 'r'], ['First', o => o.first, 'r'], ['Last', o => o.last, 'r']], orgs.data.map((o, i) => ({ ...o, rank: i + 1 }))) : unavailable();

  const clear = () => { ['country', 'org', 'q', 'cat'].forEach(k => $('#' + k).value = ''); $('#y0').value = $('#y0').min; $('#y1').value = $('#y1').max; outcome = ''; drawSeg(); showYr(); page = 1; load() };
  const load = async () => {
    const f = F(), [r, c] = await Promise.all([api('/history/launches?' + qs({ ...f, page, size: SIZE })), api('/charts/launches-per-year?' + qs(f))]);
    setBadge('c1', c.meta); setBadge('c6', r.meta);
    if (c.data && c.data.years.length) plot('c1', [{ x: c.data.years, y: c.data.success, type: 'bar', name: 'Success', marker: { color: COL.ok } }, { x: c.data.years, y: c.data.failure, type: 'bar', name: 'Failure', marker: { color: COL.er } }], { barmode: 'stack', showlegend: false, bargap: .15 });
    else { Plotly.purge('c1'); $('#c1').innerHTML = emptyState('No launches match these filters', `<button type="button" data-clear class="px-4 py-2 rounded-md bg-surface-container border border-primary/50 text-primary font-label text-label-md">Clear filters</button>`) }
    if (!r.data) { $('#tb').innerHTML = unavailable(); return }
    const total = r.data.total, pages = Math.max(1, Math.ceil(total / SIZE));
    $('#tt').textContent = `Launches (${num(total)})`;
    const out = x => `<span class="px-2 py-0.5 rounded-full bg-surface-container border ${x.outcome === 'Success' ? 'border-success/40 text-success' : 'border-error/40 text-error'}">${esc(x.outcome)}</span>`;
    const catMeta = {
      experimental_prelaunch: ['Pre-launch (E)', 'GCAT E-tag: experimental or pre-launch pad failure', 'bg-amber-500/15 border-amber-500/40 text-amber-400'],
      unconfirmed_test: ['Test / Unconfirmed (U)', 'GCAT U-tag: unconfirmed, unclassified, or suborbital-boundary test flight', 'bg-sky-500/15 border-sky-500/40 text-sky-400'],
      failure: ['Failure (F)', 'GCAT F-tag: failed orbital launch attempt', 'bg-error/15 border-error/40 text-error'],
      suborbital: ['Suborbital', 'Suborbital flight profile (e.g. Rocket Lab HASTE)', 'bg-amber-500/15 border-amber-500/40 text-amber-400']
    };
    const rkt = x => {
      const c = x.launch_category && x.launch_category !== 'orbital' ? catMeta[x.launch_category] : (x.flight_profile === 'suborbital' ? catMeta.suborbital : null);
      return `${esc(x.rocket)}${c ? ` <span title="${esc(c[1])}" class="ml-1 px-1.5 py-0.5 text-[10px] font-mono uppercase tracking-wider rounded border ${c[2]}">${esc(c[0])}</span>` : ''}`;
    };
    $('#tb').innerHTML = total ? `<div class="hidden md:block">${table([['Date', x => esc(x.date)], ['Organisation', x => esc(x.org)], ['Rocket', rkt], ['Site', x => esc(x.site)], ['Country', x => esc(x.country)], ['Outcome', out]], r.data.rows)}</div>
      <div class="md:hidden flex flex-col gap-gutter-sm">${r.data.rows.map(x => `<div class="bg-surface-container/70 border border-outline-variant rounded-md p-gutter-sm font-mono text-mono-sm"><div class="flex justify-between gap-2"><span class="text-on-surface">${rkt(x)}</span>${out(x)}</div><div class="text-on-surface-variant mt-1">${esc(x.date)} • ${esc(x.org)}</div><div class="text-on-surface-variant">${esc(x.site)} • ${esc(x.country)}</div></div>`).join('')}</div>`
      : emptyState('No launches match these filters', `<button type="button" data-clear class="px-4 py-2 rounded-md bg-surface-container border border-primary/50 text-primary font-label text-label-md">Clear filters</button>`);
    $('#pgs').textContent = total ? `Showing ${num((page - 1) * SIZE + 1)}–${num(Math.min(page * SIZE, total))} of ${num(total)}` : '';
    $('#pg').textContent = `${page} / ${pages}`; $('#pv').disabled = page <= 1; $('#nx').disabled = page >= pages;
  };
  const reset = debounce(() => { page = 1; load() });
  m.addEventListener('input', e => { if (e.target.matches('#y0,#y1')) { if (+$('#y0').value > +$('#y1').value) (e.target.id === 'y0' ? $('#y1') : $('#y0')).value = e.target.value; showYr() } if (e.target.matches('input,select')) reset() });
  m.addEventListener('click', e => { const b = e.target.closest('#outcome button'); if (b) { outcome = b.dataset.v; drawSeg(); page = 1; load() } if (e.target.closest('[data-clear]')) clear() });
  $('#pv').onclick = () => { page--; load() }; $('#nx').onclick = () => { page++; load() };
  $('#dl').onclick = async () => { const r = await api('/history/launches?' + qs({ ...F(), page: 1, size: 5000 })); if (!r.data) return; const k = ['date', 'org', 'rocket', 'site', 'country', 'outcome', 'flight_profile', 'launch_tag', 'launch_category'];
    download('launches.csv', [k.join(','), ...r.data.rows.map(x => k.map(c => csvCell(x[c])).join(','))].join('\n')) };
  load();
};