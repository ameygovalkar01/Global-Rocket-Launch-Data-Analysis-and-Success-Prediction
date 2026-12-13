import {
  api, summary, dataMode, CFG,
  panel, chartBox, skel, unavailable, emptyState,
  head, hbars, table, opts, badge, setBadge, COL,
  icon, esc, num, pct, download, csvCell,
  when, utc, debounce, qs, LABEL, FIELD, BTN_P, BTN_S, dash,
  eyebrow, grad, toast,
  PAGES, $, $$
} from '../app.js';

PAGES.predict = async m => {
  m.innerHTML = head('ENSEMBLE ML SIMULATOR', 'Predict a', 'Launch', 'Configure agency, vehicle, launch pad, and target year to compute mission success probability and factor impact.') +
  `<section class="grid grid-cols-1 lg:grid-cols-12 gap-gutter-lg items-stretch">
    <article class="lg:col-span-5 glass-card hud-brackets rounded-lg p-gutter-md md:p-gutter-lg flex flex-col justify-between gap-gutter-md">
      <header>${eyebrow('MISSION PARAMETERS')}<h2 class="font-headline text-headline-sm text-on-surface">Launch Configuration</h2></header>
      <div class="flex flex-col gap-gutter-md">
        <div class="flex flex-col gap-1"><div class="flex items-center justify-between gap-2"><label for="org" class="${LABEL}">Organisation</label><span id="org-hint" class="font-mono text-mono-sm text-on-surface-variant"></span></div><input id="org-q" type="search" placeholder="Search all organisations…" aria-label="Search all organisations" class="${FIELD}"><select id="org" class="${FIELD}"></select></div>
        <div class="flex flex-col gap-1"><label for="rocket" class="${LABEL}">Rocket</label><select id="rocket" class="${FIELD}"></select></div>
        <div class="flex flex-col gap-1"><label for="site" class="${LABEL}">Launch Site</label><select id="site" class="${FIELD}"></select></div>
        <div class="flex flex-col gap-1"><label for="year" class="${LABEL}">Launch Year</label><input id="year" type="number" class="${FIELD}"></div>
      </div>
      <div class="flex flex-col gap-2"><button type="button" id="go" class="${BTN_P} w-full">${icon('psychology')}<span>Run ML Prediction</span></button><p class="font-mono text-mono-sm text-on-surface-variant text-center">Partial and prelaunch failures count as failures.</p></div>
    </article>
    <article id="verdict" class="lg:col-span-7 glass-card rounded-lg p-gutter-md md:p-gutter-lg flex flex-col justify-between gap-gutter-md">
      <header class="flex flex-wrap items-center justify-between gap-gutter-sm"><div><span id="v-eye" class="font-mono text-mono-sm text-on-surface-variant uppercase">PREDICTION VERDICT</span><h2 class="font-headline text-headline-md text-on-surface">Success Probability Gauge</h2></div><div class="flex items-center gap-2 flex-wrap"><span data-b="p"></span><span id="conf" class="px-3 py-1 rounded-full bg-surface-container border border-outline font-mono text-mono-sm text-on-surface-variant">CONFIDENCE: —</span></div></header>
      <div id="gauge" class="flex flex-col items-center justify-center py-gutter-sm">${skel(190)}</div>
      <div id="track" class="grid grid-cols-1 sm:grid-cols-3 gap-gutter-sm"></div>
    </article>
  </section>
  <section class="grid grid-cols-1 lg:grid-cols-2 gap-gutter-lg items-stretch">
    ${panel({ eye: 'FACTOR IMPACT', title: 'Why This Result', id: 'f', body: '<div id="fx" class="flex flex-col gap-gutter-sm font-mono text-mono-sm"></div>' })}
    ${panel({ eye: 'SENSITIVITY ANALYSIS', title: 'What-If Scenarios', id: 'w', body: '<div id="wi"></div>' })}
  </section>`;
  const [o, s] = await Promise.all([api('/predict/options'), summary()]);
  if (!o.data) { $('#verdict').innerHTML = unavailable('Prediction options unavailable.'); return }
  const D = o.data, yr = s.data ? s.data.year_max : new Date().getFullYear();
  $('#year').min = s.data ? s.data.year_min : 1957; $('#year').max = new Date().getFullYear() + 4; $('#year').value = yr;
  let curOrg = D.orgs.find(x => /^SpaceX\b/i.test(x)) || D.orgs[0];
  const fill = () => { const g = $('#org').value; $('#rocket').innerHTML = opts(D.rockets[g] || []); $('#site').innerHTML = opts(D.sites[g] || []) };
  const renderOrgs = () => {
    const q = ($('#org-q').value || '').trim().toLowerCase();
    const top30 = D.orgs.slice(0, 30);
    const list = q ? D.orgs.filter(x => x.toLowerCase().includes(q)) : (curOrg && !top30.includes(curOrg) ? [...top30, curOrg] : top30);
    $('#org-hint').textContent = q ? `${list.length} / ${D.orgs.length}` : `Top ${Math.min(30, D.orgs.length)} of ${D.orgs.length}`;
    $('#org').innerHTML = list.length ? opts(list) : '<option value="">No matching organisation</option>';
    if (list.includes(curOrg)) $('#org').value = curOrg;
    else if (list.length) { curOrg = list[0]; $('#org').value = curOrg }
    fill();
  };
  renderOrgs();
  $('#org').onchange = () => { curOrg = $('#org').value; fill() };
  $('#org-q').oninput = renderOrgs;

  /* semicircle neon gauge (Stitch geometry): 0% = left, 100% = right, centre (180,170) r=140 */
  const pt = (p, r = 140) => { const a = Math.PI * (1 - p); return [180 + r * Math.cos(a), 170 - r * Math.sin(a)] };
  const arc = (p0, p1, c, op) => { const [a, b] = pt(p0), [x, y] = pt(p1); return `<path d="M ${a.toFixed(1)} ${b.toFixed(1)} A 140 140 0 0 1 ${x.toFixed(1)} ${y.toFixed(1)}" fill="none" stroke="${c}" stroke-width="18" stroke-linecap="butt" stroke-opacity="${op}"/>` };
  const gauge = (p, verdict, c) => { const [nx, ny] = pt(p, 120); return `<svg viewBox="0 0 360 200" class="w-full max-w-[340px]" role="img" aria-label="Predicted success probability ${pct(p)}">${arc(0, .85, COL.er, .35)}${arc(.85, .93, COL.wa, .5)}${arc(.93, 1, COL.ok, 1)}<line x1="180" y1="170" x2="${nx.toFixed(1)}" y2="${ny.toFixed(1)}" stroke="#22D3EE" stroke-width="4" stroke-linecap="round"/><circle cx="180" cy="170" r="10" fill="#22D3EE" stroke="#05070F" stroke-width="3"/><text x="180" y="132" text-anchor="middle" fill="${c}" font-family="JetBrains Mono" font-size="40" font-weight="700">${pct(p)}</text><text x="180" y="196" text-anchor="middle" fill="#94A3B8" font-family="Space Grotesk" font-size="12" font-weight="600">${esc(verdict.toUpperCase())}</text></svg>` };
  const tone = p => p >= .93 ? ['text-success', 'border-success/50', COL.ok] : p >= .85 ? ['text-warning', 'border-warning/50', COL.wa] : ['text-error', 'border-error/50', COL.er];
  const rec = (k, x, p) => { const c = tone(x.rate)[0]; return `<div class="bg-surface-container/75 border border-outline-variant rounded-md p-gutter-sm min-w-0"><div class="font-mono text-mono-sm text-on-surface-variant">${k}</div><div class="font-title text-title-md text-on-surface mt-0.5 truncate">${dash(x.name)}</div><div class="font-mono text-mono-sm ${c} mt-0.5">${x.launches ? `${pct(x.rate)} (${num(x.launches)} launches)` : 'No history'}</div></div>` };

  const run = async () => {
    if (!$('#org').value) return toast('Select a matching organisation first');
    const b = { org: $('#org').value, rocket: $('#rocket').value, site: $('#site').value, year: +$('#year').value };
    $('#gauge').innerHTML = skel(190); $('#fx').innerHTML = skel(150); $('#wi').innerHTML = skel(150);
    const [r, w] = await Promise.all([api('/predict', b), api('/predict/whatif', b)]);
    setBadge('p', r.meta); setBadge('f', r.meta); setBadge('w', w.meta);
    if (!r.data) { $('#gauge').innerHTML = unavailable('Prediction unavailable.'); $('#fx').innerHTML = $('#wi').innerHTML = ''; return }
    const d = r.data, t = tone(d.p_success);
    $('#verdict').className = `lg:col-span-7 glass-card rounded-lg p-gutter-md md:p-gutter-lg flex flex-col justify-between gap-gutter-md ${d.p_success >= .93 ? 'verdict-glow-success' : ''}`;
    $('#v-eye').className = `font-mono text-mono-sm ${t[0]} uppercase`;
    $('#conf').className = `px-3 py-1 rounded-full bg-surface-container border ${t[1]} font-mono text-mono-sm ${t[0]}`; $('#conf').textContent = `CONFIDENCE: ${String(d.confidence).toUpperCase()}`;
    $('#gauge').innerHTML = gauge(d.p_success, d.verdict, t[2]);
    $('#track').innerHTML = rec('ORGANISATION', d.records.org) + rec('ROCKET', d.records.rocket) + rec('LAUNCH SITE', d.records.site);
    const mx = Math.max(...d.factors.map(f => Math.abs(f.impact)), .01);
    $('#fx').innerHTML = d.factors.map(f => { const up = f.impact >= 0; return `<div class="flex items-center gap-3"><span class="w-32 sm:w-44 shrink-0 text-on-surface">${esc(f.name)}</span><div class="flex-1 h-3 bg-surface-container rounded-full overflow-hidden"><div class="h-full ${up ? 'bg-success' : 'bg-error'} rounded-full" style="width:${Math.max(3, Math.abs(f.impact) / mx * 100).toFixed(1)}%"></div></div><span class="w-16 text-right ${up ? 'text-success' : 'text-error'} tabular-nums">${up ? '+' : ''}${f.impact.toFixed(1)}%</span></div>` }).join('') + `<p class="text-on-surface-variant mt-1">Percentage points versus the global average.</p>`;
    $('#wi').innerHTML = w.data ? table([['Scenario Change', x => esc(x.change)], ['Predicted %', x => `<span class="${tone(x.p_success)[0]}">${pct(x.p_success)}</span>`, 'r'], ['Delta', x => { if (x.base) return '<span class="text-on-surface-variant">Baseline</span>'; const dl = (x.p_success - w.data.base) * 100; return `<span class="${dl >= 0 ? 'text-success' : 'text-error'}">${dl >= 0 ? '+' : ''}${dl.toFixed(1)}%</span>` }, 'r']], [{ change: `Current (${b.org} • ${b.rocket} • ${b.year})`, p_success: w.data.base, base: 1 }, ...w.data.rows]) : unavailable();
  };
  $('#go').onclick = run; run();
};