import {
  api, summary, dataMode, CFG, probe,
  panel, chartBox, skel, unavailable, emptyState,
  head, hbars, table, opts, badge, setBadge, COL,
  icon, esc, num, pct, download, csvCell,
  when, utc, debounce, qs, LABEL, FIELD, BTN_P, BTN_S, dash,
  tile,
  PAGES, $, $$
} from '../app.js';

PAGES.about = async m => {
  m.innerHTML = head('PLATFORM', 'About &amp;', 'API Status', 'External data feeds, cache fallback modes, machine learning pipeline, and platform tech stack.', '<span id="hl" class="inline-flex items-center gap-gutter-xs px-gutter-sm py-gutter-xs rounded-full bg-surface-container border border-outline font-label text-label-md text-on-surface-variant">Checking…</span>') +
  `${panel({ eye: 'UPSTREAM TELEMETRY &amp; RATE LIMITS', title: 'External API Health Matrix', id: 'h', hud: true, right: '<span class="hidden sm:inline font-mono text-mono-sm text-on-surface-variant">Auto-fallback to cache/snapshot</span>', body: '<div id="hs">' + skel(220) + '</div><p id="mdl" class="font-mono text-mono-sm text-on-surface-variant"></p>' })}
   <section class="grid grid-cols-1 lg:grid-cols-2 gap-gutter-lg items-stretch">
    ${panel({ eye: 'WHERE THE NUMBERS COME FROM', title: 'Data Pipeline', body: `<div id="pipe" class="flex flex-col gap-gutter-sm font-body text-body-md text-on-surface-variant"></div>
      <div><span class="${LABEL}">Tech stack</span><div class="flex flex-wrap gap-2 mt-2 font-mono text-mono-sm">${[['FastAPI', 'primary'], ['scikit-learn', 'secondary'], ['XGBoost', 'primary'], ['Tailwind', 'mu'], ['Plotly', 'mu'], ['Leaflet', 'mu']].map(([t, c]) => `<span class="px-3 py-1.5 rounded-full bg-surface-container border ${c === 'primary' ? 'border-primary/40 text-primary' : c === 'secondary' ? 'border-secondary/40 text-on-secondary-container' : 'border-outline-variant text-on-surface'}">${t}</span>`).join('')}</div></div>` })}
    ${panel({ eye: 'DATASET &amp; MODEL', title: 'Project Snapshot', body: '<div id="st" class="grid grid-cols-2 gap-gutter-sm">' + skel(120) + '</div>' })}
   </section>`;
  const [h, s, me] = await Promise.all([api('/health'), summary(), api('/model/meta')]);
  setBadge('h', h.meta);
  if (h.data) {
    const ok = h.data.sources.filter(x => x.status === 'ok').length, n = h.data.sources.length, all = ok === n;
    $('#hl').className = `inline-flex items-center gap-gutter-xs px-gutter-sm py-gutter-xs rounded-full bg-surface-container border ${all ? 'border-success/40 text-success' : 'border-warning/40 text-warning'} font-label text-label-md`;
    $('#hl').innerHTML = `<span class="w-2 h-2 rounded-full ${all ? 'bg-success animate-pulse' : 'bg-warning'}" aria-hidden="true"></span><span>${ok} / ${n} APIs Healthy</span>`;
    const ageSec = x => x.mode === 'cache' && x.updated ? Math.max(0, Math.floor((Date.now() - Date.parse(x.updated)) / 1000)) : 0;
    const mode = x => badge({ source: x.mode === 'live' ? 'live' : x.mode === 'cache' ? 'cache' : 'snapshot', age_seconds: ageSec(x) });
    const stCls = s => s === 'ok' ? 'text-success' : s === 'idle' ? 'text-on-surface-variant' : 'text-warning';
    $('#hs').innerHTML = table([['Source', x => `<span class="text-on-surface">${esc(x.name)}</span>`], ['Status', x => `<span class="${stCls(x.status)}">${esc(x.status)}</span>`], ['Mode', mode], ['Last updated', x => esc(when(x.updated))], ['Rate limit', x => esc(x.limit)]], h.data.sources);
    $('#mdl').textContent = `ML model: ${h.data.model}`;
  } else { $('#hs').innerHTML = unavailable(); $('#hl').textContent = 'Status unavailable' }
  await probe();
  const M = dataMode(), steps = { backend: ['Connected to the FastAPI backend.', 'Launch history comes from the GCAT launch archive loaded by the backend (organisations come from GCAT groupings; suborbital flights are excluded by default and toggleable in the Explorer); live feeds (Launch Library 2, NASA, ISS, SpaceX, Spaceflight News) are cached, circuit-broken, and rate-limited server-side with disk snapshot fallback.'], kaggle: ['Backend offline: reading data/kaggle/launches.json.', 'Launch history is your converted GCAT/Kaggle file (organisations come from GCAT groupings). Live feeds (launches, NASA, ISS) fall back to saved snapshots in data/sample/external.json.'], sample: ['Backend offline: showing built-in sample data.', 'Launch history is synthetic (data/sample/launches.json). Drop a converted Kaggle file into data/kaggle/ or start the FastAPI backend to replace it.'] }[M];
  $('#pipe').innerHTML = `<p><span class="text-on-surface font-semibold">${steps[0]}</span></p><p>${steps[1]}</p><p class="font-mono text-mono-sm">Fallback order: FastAPI backend → data/kaggle/launches.json → data/sample/*</p>`;
  const d = s.data;
  $('#st').innerHTML = d ? [['LAUNCHES', num(d.launches)], ['ORGANISATIONS', d.organisations], ['COUNTRIES', d.countries], ['YEARS', `${d.year_min}–${d.year_max}`], ['SUCCESS RATE', pct(d.success_rate)], ['BEST MODEL', me.data ? me.data.best_model : '—']].map(([k, v]) => tile(k, esc(v))).join('') : unavailable();
};