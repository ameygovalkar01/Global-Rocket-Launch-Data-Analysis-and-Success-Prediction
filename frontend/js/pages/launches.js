import {
  api, summary, dataMode, CFG,
  panel, chartBox, skel, unavailable, emptyState,
  head, hbars, table, opts, badge, setBadge, COL,
  icon, esc, num, pct, download, csvCell,
  when, utc, debounce, qs, LABEL, FIELD, BTN_P, BTN_S, dash,
  statusPill, tick,
  PAGES, $, $$
} from '../app.js';

PAGES.launches = async m => {
  m.innerHTML = head('LAUNCH LIBRARY 2', 'Next', 'Launches', 'Upcoming and recently launched orbital missions worldwide with live T-minus countdowns.', '<span data-b="hd"></span>') +
  `<section class="glass-card rounded-lg p-gutter-md flex flex-wrap items-center justify-between gap-gutter-md">
    <div class="flex items-center gap-gutter-xs bg-surface-container p-1 rounded-md border border-outline-variant" role="tablist" id="tabs"></div>
    <div id="chips" class="flex flex-wrap items-center gap-gutter-xs font-mono text-mono-sm"></div></section>
   ${panel({ eye: 'WORLDWIDE MANIFEST', title: '<span id="ttl">Orbital Launch Schedule</span>', id: 'ls', body: '<div id="ls" class="grid grid-cols-1 lg:grid-cols-2 gap-gutter-lg items-stretch">' + skel(180) + '</div>' })}`;
  const [u, r] = await Promise.all([api('/launches/upcoming'), api('/launches/recent')]);
  const D = { up: u.data || [], re: r.data || [] }, M = { up: u.meta, re: r.meta }; let tab = 'up', prov = '';
  const TABS = [['up', 'Upcoming'], ['re', 'Recently launched']];
  const draw = () => {
    $('#tabs').innerHTML = TABS.map(([k, l]) => `<button type="button" role="tab" aria-selected="${k === tab}" data-tab="${k}" class="px-gutter-md py-2 rounded-DEFAULT font-label text-label-md ${k === tab ? 'bg-primary text-on-primary' : 'text-on-surface-variant hover:text-on-surface'}">${l}</button>`).join('');
    const provs = [...new Set(D[tab].map(x => x.provider))].sort(); if (prov && !provs.includes(prov)) prov = '';
    $('#chips').innerHTML = ['', ...provs].map(p => `<button type="button" data-p="${esc(p)}" class="px-3 py-1.5 rounded-full border ${p === prov ? 'bg-primary-container border-primary text-on-primary-container' : 'bg-surface-container border-outline text-on-surface-variant hover:border-primary'}">${p ? esc(p) : 'All'}</button>`).join('');
    setBadge('hd', M[tab]); setBadge('ls', M[tab]);
    const a = D[tab].filter(x => !prov || x.provider === prov);
    $('#ttl').textContent = tab === 'up' ? 'Orbital Launch Schedule' : 'Recent Launches';
    $('#ls').innerHTML = a.length ? a.map((x, i) => `<article class="glass-card hud-brackets rounded-lg p-gutter-md md:p-gutter-lg flex flex-col justify-between gap-gutter-md"><header class="flex items-start justify-between gap-gutter-sm"><div class="min-w-0"><span class="font-mono text-mono-sm text-primary uppercase">${dash(x.provider)} • ${dash(x.rocket)}</span><h3 class="font-headline text-headline-sm text-on-surface mt-0.5">${dash(x.name)}</h3><p class="font-body text-body-sm text-on-surface-variant mt-0.5">${dash(x.pad)}${x.orbit ? ` • Target: ${esc(x.orbit)}` : ''}</p></div>${statusPill(x.status)}</header>
      <div class="bg-surface-container/70 border border-outline-variant rounded-md p-gutter-md flex flex-wrap items-center justify-between gap-2"><span class="font-mono text-mono-sm text-on-surface-variant">${tab === 'up' ? 'T-MINUS' : 'T-PLUS'}</span><span data-t="${esc(x.net)}" class="font-mono text-mono-lg ${i === 0 && tab === 'up' ? 'text-primary' : 'text-on-surface'} tabular-nums"></span></div>
      <footer class="font-mono text-mono-sm text-on-surface-variant">NET (UTC): ${esc(utc(x.net))}</footer></article>`).join('') : `<div class="col-span-full">${emptyState('No launches match these filters', `<button type="button" data-p="" class="px-4 py-2 rounded-md bg-surface-container border border-primary/50 text-primary font-label text-label-md">Clear filters</button>`)}</div>`;
    tick();
  };
  m.addEventListener('click', e => { const t = e.target.closest('[data-tab]'), p = e.target.closest('[data-p]'); if (t) { tab = t.dataset.tab; prov = ''; draw() } else if (p) { prov = p.dataset.p; draw() } });
  if (!u.data && !r.data) { $('#ls').innerHTML = unavailable(); return }
  draw();
};