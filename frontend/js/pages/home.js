import {
  api, summary, dataMode, CFG,
  panel, chartBox, skel, unavailable, emptyState,
  eyebrow, grad, head, tile, statusPill, icon, esc, num, pct,
  hbars, table, opts, badge, setBadge, COL, download, csvCell,
  when, utc, debounce, digits, counter, tick,
  PAGES, plot, dash, $, $$,
  BTN_P, BTN_S
} from '../app.js';
import { ART_ROCKET } from '../art.js';

PAGES.home = async m => {
  const kpi = (lbl, ic, icc, note, id, cls = 'text-on-surface') =>
    `<article class="glass-card hud-brackets rounded-lg p-gutter-md md:p-gutter-lg flex flex-col justify-between gap-gutter-sm"><div class="flex items-center justify-between"><span class="font-label text-label-md text-on-surface-variant uppercase">${lbl}</span><span class="material-symbols-outlined ${icc} text-title-lg" aria-hidden="true">${ic}</span></div><div id="${id}" class="flex items-center gap-1 font-mono text-mono-xl-mobile md:text-mono-xl ${cls} tabular-nums min-h-[42px]"></div><p class="font-body text-body-sm text-on-surface-variant" data-note="${id}">${note}</p></article>`;

  const modules = [
    ['explorer.html', 'travel_explore', 'primary', 'Global Explorer', 'Filter missions since 1957 by agency, country, and outcome with CSV export.'],
    ['compare.html', 'compare_arrows', 'secondary', 'Compare', 'Benchmark 2–4 launch agencies side-by-side across reliability and cadence.'],
    ['predict.html', 'speed', 'primary', 'Predict', 'Run ML success probability with verdict gauge and factor impact breakdown.'],
    ['spacex.html', 'flight_takeoff', 'secondary', 'SpaceX', 'Falcon 1, Falcon 9, and Falcon Heavy specs, pad stats, and booster reuse.'],
    ['launches.html', 'schedule', 'primary', 'Next Launches', 'Upcoming orbital manifest with live countdowns and provider filter chips.'],
    ['today.html', 'satellite_alt', 'secondary', 'Space Today', 'NASA APOD, near-Earth asteroids, solar flares, and live ISS crew map.'],
    ['performance.html', 'analytics', 'primary', 'Performance', 'ROC-AUC, PR-AUC, confusion matrix, and failure-class diagnostics.'],
    ['about.html', 'dns', 'secondary', 'About', 'External API health, rate limits, and platform tech stack.']
  ];

  m.innerHTML = `
  <section class="relative overflow-hidden border-b border-outline-variant/60">
    <div class="absolute -top-24 left-1/4 w-[600px] h-[500px] bg-gradient-to-b from-primary/10 via-secondary/5 to-transparent blur-3xl rotate-12 pointer-events-none" aria-hidden="true"></div>
    <div class="absolute inset-x-0 bottom-0 h-32 md:h-56 hero-perspective-grid pointer-events-none" aria-hidden="true"></div>
    <div class="relative max-w-[1360px] mx-auto px-gutter-md md:px-page-margin py-gutter-xl md:py-section grid grid-cols-1 lg:grid-cols-12 gap-gutter-xl items-center lg:min-h-[620px]">
      <div class="lg:col-span-7 flex flex-col gap-gutter-md md:gap-gutter-lg">
        <div class="flex flex-wrap items-center gap-2"><div class="inline-flex items-center gap-gutter-sm self-start px-gutter-md py-gutter-xs rounded-full bg-surface-container/90 border border-primary/40"><span class="w-2 h-2 rounded-full bg-primary animate-pulse" aria-hidden="true"></span><span class="font-mono text-mono-sm text-primary uppercase tracking-wider">Space Technology • <span data-slot="since">Historical archive</span> + Live APIs</span></div><span data-slot="through" class="lg:hidden px-gutter-sm py-gutter-xs rounded-full bg-surface-container border border-outline-variant font-mono text-mono-sm text-on-surface-variant">Loading…</span></div>
        <h1 class="font-display text-display-lg-mobile md:text-display-lg text-on-surface text-balance">Rocket Launch Data Analysis &amp; ${grad('Success Prediction')}</h1>
        <p class="font-body text-body-md md:text-body-lg text-on-surface-variant max-w-prose text-pretty">Mission-grade orbital analytics from the world's launch agencies, paired with ensemble ML success forecasting and live orbital telemetry.</p>
        <div class="flex flex-col sm:flex-row sm:flex-wrap sm:items-center gap-gutter-sm md:gap-gutter-md pt-gutter-xs">
          <a href="predict.html" class="${BTN_P}">${icon('psychology')}<span>Predict Launch Success</span></a>
          <a href="explorer.html" class="${BTN_S}">${icon('explore')}<span>Explore All Years</span></a>
        </div>
        <div id="agencies" class="flex flex-wrap items-center gap-x-gutter-md gap-y-1 pt-gutter-sm text-on-surface-variant"><span class="font-mono text-mono-sm uppercase">Tracked Agencies:</span></div>
      </div>
      <div class="lg:col-span-5 relative flex flex-col items-center justify-center lg:min-h-[460px]">
        <div class="hidden lg:block absolute w-[380px] h-[380px] rounded-full border border-primary/20 shadow-[0_0_60px_rgba(34,211,238,0.12)]" aria-hidden="true"></div>
        <div class="hidden lg:block absolute w-[310px] h-[310px] rounded-full border border-dashed border-secondary/30" aria-hidden="true"></div>
        <div class="w-full grid grid-cols-2 gap-gutter-sm lg:contents">
          <div class="glass-card rounded-md px-gutter-md py-gutter-sm border border-primary/40 z-20 lg:absolute lg:top-6 lg:right-2"><div class="font-mono text-mono-sm text-primary">DATASET ARCHIVE</div><div class="font-mono text-mono-sm md:text-mono-md text-on-surface tabular-nums">Launches in dataset: <span id="hero-launches">…</span></div></div>
          <div class="glass-card rounded-md px-gutter-md py-gutter-sm border border-secondary/40 z-20 lg:absolute lg:bottom-14 lg:left-0"><div class="font-mono text-mono-sm text-on-secondary-container">ML BENCHMARK</div><div class="font-mono text-mono-sm md:text-mono-md text-success tabular-nums">Best model: <span id="hero-model">…</span></div></div>
        </div>
        ${ART_ROCKET}
      </div>
    </div>
  </section>
  <section class="max-w-[1360px] mx-auto px-gutter-md md:px-page-margin py-gutter-xl"><div class="grid grid-cols-2 lg:grid-cols-4 gap-gutter-md lg:gap-gutter-lg">
    ${kpi('Total Launches', 'rocket', 'text-primary', 'Orbital missions in the archive', 'k-launches')}${kpi('Organisations', 'apartment', 'text-secondary', 'Agencies &amp; commercial providers', 'k-orgs')}${kpi('Launch Countries', 'public', 'text-primary', 'Active &amp; historic launch nations', 'k-countries')}${kpi('Success Rate', 'verified', 'text-success', 'Global mission success (all years)', 'k-rate', 'text-success')}
  </div></section>
  <section class="max-w-[1360px] mx-auto px-gutter-md md:px-page-margin pb-gutter-xl grid grid-cols-1 lg:grid-cols-12 gap-gutter-lg items-stretch">
    <article class="lg:col-span-7 glass-card hud-brackets scanline-shimmer rounded-lg p-gutter-md md:p-gutter-lg flex flex-col justify-between gap-gutter-md"><div id="next">${skel(300)}</div></article>
    <article class="lg:col-span-5 glass-card hud-brackets scanline-shimmer rounded-lg p-gutter-md md:p-gutter-lg flex flex-col justify-between gap-gutter-md"><div id="iss" class="flex flex-col gap-gutter-md h-full">${skel(300)}</div></article>
  </section>
  <section class="max-w-[1360px] mx-auto px-gutter-md md:px-page-margin pb-gutter-xl"><article class="glass-card rounded-lg p-gutter-md md:p-gutter-lg flex flex-col gap-gutter-md">
    <header class="flex flex-wrap items-center justify-between gap-gutter-md"><div>${eyebrow('HISTORICAL CADENCE')}<h2 class="font-headline text-headline-md text-on-surface">Orbital Launches Per Year</h2></div><div class="flex items-center gap-gutter-md"><div class="flex items-center gap-gutter-sm font-mono text-mono-sm text-on-surface-variant"><span class="inline-block w-3 h-1.5 rounded-full bg-primary"></span><span>Annual Launches</span></div><span data-b="chart"></span></div></header>
    <div class="relative bg-deep-space/70 border border-outline-variant rounded-md p-gutter-sm"><div id="yearly" style="height:260px"></div><div id="peak" class="hidden md:block absolute top-4 right-8 glass-card rounded-md px-gutter-md py-gutter-sm border border-primary/50"></div></div>
  </article></section>
  <section class="max-w-[1360px] mx-auto px-gutter-md md:px-page-margin pb-section">
    <div class="flex items-end justify-between mb-gutter-lg gap-gutter-md"><div>${eyebrow('MISSION CONTROL MODULES')}<h2 class="font-headline text-headline-lg-mobile md:text-headline-lg text-on-surface mt-1">Navigate the Platform</h2></div><span class="hidden sm:inline font-mono text-mono-sm text-on-surface-variant">SPECIALIZED CONSOLES</span></div>
    <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-gutter-md lg:gap-gutter-lg items-stretch">${modules.map(([h, ic, c, t, d]) => `<a href="${h}" class="group glass-card rounded-lg p-gutter-md lg:p-gutter-lg flex flex-col justify-between gap-gutter-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"><div class="flex items-center justify-between"><div class="w-10 h-10 rounded-md bg-${c}-container border border-${c}/40 flex items-center justify-center text-${c} text-title-lg">${icon(ic)}</div><span class="material-symbols-outlined text-on-surface-variant group-hover:text-primary transition duration-state-change" aria-hidden="true">arrow_outward</span></div><div><h3 class="font-title text-title-lg text-on-surface group-hover:text-primary transition duration-state-change">${t}</h3><p class="font-body text-body-sm text-on-surface-variant mt-1">${d}</p></div></a>`).join('')}</div>
  </section>`;

  const [s, n, c, me, orgs] = await Promise.all([summary(), api('/launches/next'), api('/charts/launches-per-year'), api('/model/meta'), api('/organisations')]);

  if (s.data) {
    const d = s.data;
    counter($('#k-launches'), d.launches);
    counter($('#k-orgs'), d.organisations, { accent: 'text-secondary' });
    counter($('#k-countries'), d.countries);
    counter($('#k-rate'), d.success_rate * 100, { d: 1, suf: '%', accent: 'text-success' });
    $('#hero-launches').textContent = num(d.launches);
    $$('[data-slot=since]').forEach(e => e.textContent = `Since ${d.year_min}`);
    $('[data-note=k-launches]').textContent = `Orbital missions (since ${d.year_min})`;
  } else $$('[id^=k-]').forEach(e => e.innerHTML = '<span class="text-on-surface-variant">—</span>');
  $('#hero-model').textContent = me.data ? me.data.best_model : '—';
  if (orgs.data) $('#agencies').insertAdjacentHTML('beforeend', orgs.data.slice(0, 8).map(o => `<span class="font-mono text-mono-sm text-on-surface">${esc(o.name)}</span>`).join('<span class="text-outline">•</span>'));

  /* next launch */
  const x = n.data, N = $('#next');
  if (!x) N.innerHTML = unavailable();
  else N.parentElement.innerHTML = `<header class="flex items-start justify-between gap-gutter-md"><div><div class="flex flex-wrap items-center gap-gutter-sm mb-1"><span class="font-mono text-mono-sm text-primary uppercase">NEXT ORBITAL LAUNCH</span>${x.status ? statusPill(x.status) : ''}</div><div class="flex flex-wrap items-baseline gap-x-gutter-xs"><span class="font-mono text-mono-sm text-on-surface-variant uppercase">Mission:</span><h2 class="font-headline text-headline-md text-on-surface">${dash(x.name)}</h2></div></div>${badge(n.meta)}</header>
    <div class="grid grid-cols-2 lg:grid-cols-4 gap-gutter-sm">${tile('Provider', dash(x.provider))}${tile('Rocket', dash(x.rocket))}${tile('Launch pad', dash(x.pad))}${tile('Target orbit', dash(x.orbit), 'text-primary')}</div>
    <div class="flex flex-col gap-gutter-sm"><div data-cd="${esc(x.net)}" class="grid grid-cols-4 gap-gutter-sm md:gap-gutter-md">${[['d', 'Days', 'text-primary'], ['h', 'Hours', 'text-on-surface'], ['m', 'Minutes', 'text-on-surface'], ['s', 'Seconds', 'text-secondary']].map(([k, l, c]) => `<div class="flip-digit-box rounded-md p-gutter-sm md:p-gutter-md flex flex-col items-center justify-center"><span data-u="${k}" class="font-mono text-mono-xl-mobile md:text-mono-xl ${c} tabular-nums">--</span><span class="font-mono text-mono-sm text-on-surface-variant uppercase mt-1">${l}</span></div>`).join('')}</div><p class="font-body text-body-sm text-on-surface-variant">Next launch worldwide from Launch Library 2</p></div>
    <footer class="pt-gutter-md border-t border-outline-variant flex flex-wrap items-center justify-between gap-gutter-sm"><span class="font-mono text-mono-sm text-on-surface-variant tabular-nums">NET (UTC): ${esc(utc(x.net))}</span><a href="launches.html" class="inline-flex items-center gap-gutter-xs font-label text-label-lg text-primary hover:text-on-primary-container transition duration-state-change"><span>See all upcoming launches</span>${icon('arrow_forward')}</a></footer>`;
  tick();

  /* yearly chart */
  if (c.data) {
    const d = c.data, tot = d.years.map((_, i) => d.success[i] + d.failure[i]);
    plot('yearly', [{ x: d.years, y: tot, type: 'scatter', mode: 'lines', fill: 'tozeroy', fillcolor: 'rgba(34,211,238,0.12)', line: { color: COL.cy, width: 2.5, shape: 'spline', smoothing: .6 }, name: 'Launches', hovertemplate: '%{x}: %{y} launches<extra></extra>' }], { margin: { l: 40, r: 12, t: 10, b: 32 } });
    const k = tot.indexOf(Math.max(...tot)); $('#peak').innerHTML = `<div class="font-mono text-mono-sm text-primary">PEAK CADENCE • ${d.years[k]}</div><div class="font-mono text-mono-md text-on-surface tabular-nums">${num(tot[k])} Launches • ${pct(d.success[k] / tot[k])} Success</div>`;
  } else $('#yearly').innerHTML = unavailable();
  setBadge('chart', c.meta);

  /* ISS panel (sequential 5 s refresh). Map = equirectangular grid, marker placed from real lat/lon */
  const I = $('#iss'), hemi = (v, p, q) => `${Math.abs(v).toFixed(4)}° ${v >= 0 ? p : q}`;
  const first = await api('/iss/position');
  if (!first.data) I.innerHTML = unavailable();
  else {
    I.innerHTML = `<header class="flex items-start justify-between gap-gutter-md"><div>${eyebrow('ORBITAL STATION TRACKER')}<h2 class="font-headline text-headline-md text-on-surface">ISS (ZARYA)</h2></div><span data-b="iss"></span></header>
    <div class="relative rounded-md bg-deep-space/90 border border-outline-variant overflow-hidden" style="aspect-ratio:2/1"><svg viewBox="0 0 360 180" class="absolute inset-0 w-full h-full" aria-hidden="true"><g stroke="#1E293B" stroke-width="1">${[30, 60, 120, 150].map(y => `<line x1="0" y1="${y}" x2="360" y2="${y}"/>`).join('')}<line x1="0" y1="90" x2="360" y2="90" stroke-dasharray="4 4"/>${[60, 120, 180, 240, 300].map(x => `<line x1="${x}" y1="0" x2="${x}" y2="180"/>`).join('')}</g><polyline id="trail" fill="none" stroke="#22D3EE" stroke-width="1.5" stroke-opacity=".6"/></svg><span id="dot" class="absolute w-3 h-3 -ml-1.5 -mt-1.5 rounded-full bg-primary shadow-[0_0_12px_#22D3EE] animate-pulse"></span></div>
    <div class="grid grid-cols-3 gap-gutter-sm">${tile('Latitude', '<span id="i-lat">…</span>')}${tile('Longitude', '<span id="i-lon">…</span>')}${tile('Velocity', '<span id="i-spd">…</span>', 'text-primary')}</div>
    <div class="font-mono text-mono-sm text-on-surface-variant tabular-nums">Updated (UTC): <span id="i-utc">—</span></div>`;
    let trail = [];
    const draw = r => { if (!r.data) return; const d = r.data, x = (d.longitude + 180) / 360 * 360, y = (90 - d.latitude) / 180 * 180;
      $('#dot').style.left = (x / 360 * 100) + '%'; $('#dot').style.top = (y / 180 * 100) + '%';
      if (trail.length && Math.abs(trail.at(-1)[0] - x) > 180) trail = []; trail.push([x, y]); trail = trail.slice(-40); $('#trail').setAttribute('points', trail.map(p => p.join(',')).join(' '));
      $('#i-lat').textContent = hemi(d.latitude, 'N', 'S'); $('#i-lon').textContent = hemi(d.longitude, 'E', 'W'); $('#i-spd').textContent = num(d.velocity_kmh) + ' km/h'; $('#i-utc').textContent = r.meta && r.meta.fetched_at ? utc(r.meta.fetched_at) : '—'; setBadge('iss', r.meta) };
    draw(first);
    const poll = async () => { try { draw(await api('/iss/position')) } finally { setTimeout(poll, 5000) } };
    setTimeout(poll, 5000);
  }
};