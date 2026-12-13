/* app.js - shared core, loaded on every page.
   Data flow:  page script -> api(path) -> FastAPI backend (Kaggle CSV + live APIs)
                                        -> if unreachable: js/sample.js (data/kaggle/launches.json if present, else data/sample/*)
   No page contains a hard-coded number: every value is filled from api(). */

// Re-export all UI kit functions and constants
export * from './ui.js';
// Local imports for app.js's own usage
import {
  CFG, NAV, PAGES, $, $$, icon,
  toast, startTickLoop, stopTickLoop
} from './ui.js';

/* ---------- data access ---------- */
let BACKEND = null;
async function probe() {
  if (BACKEND !== null) return BACKEND;
  if (CFG.MODE === 'sample') return BACKEND = false;
  try {
    const r = await fetch(CFG.API + '/health', { cache: 'no-store' });
    BACKEND = r.ok && (r.headers.get('content-type') || '').includes('json');
  } catch {
    BACKEND = false;
  }
  return BACKEND;
}

/* api(path, body?) -> {data, meta}. Never throws. POST when body given. */
async function api(path, body) {
  if (await probe()) {
    try {
      const r = await fetch(CFG.API + path, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {});
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return await r.json();
    } catch (e) {
      if (CFG.MODE === 'api') { toast('Could not load ' + path.split('?')[0], 'er'); return { data: null, meta: { source: 'error', note: e.message } }; }
    }
  }
  try {
    if (typeof SAMPLE === 'undefined') throw new Error('sample.js not loaded');
    const r = await SAMPLE.get(path, body);
    return r;
  } catch (e) { toast('Could not load ' + path.split('?')[0], 'er'); return { data: null, meta: { source: 'error', note: e.message } }; }
}

const dataMode = () => BACKEND ? 'backend' : (typeof SAMPLE !== 'undefined' && SAMPLE.source() === 'kaggle' ? 'kaggle' : 'sample');
let _sum; const summary = () => _sum || (_sum = api('/stats/summary'));

/* ---------- page shell: starfield, navbar (xl) / menu + bottom nav (mobile), footer ---------- */
function layout(page) {
  const link = ([f, l, k]) => k === page
    ? `<a href="${f}" aria-current="page" class="relative px-gutter-sm py-gutter-xs rounded-DEFAULT font-label text-label-md text-primary whitespace-nowrap">${l}<span class="absolute left-2 right-2 -bottom-1 h-0.5 rounded-full bg-primary shadow-[0_0_8px_#22D3EE]"></span></a>`
    : `<a href="${f}" class="px-gutter-sm py-gutter-xs rounded-DEFAULT font-label text-label-md text-on-surface-variant hover:text-on-surface hover:bg-surface-container/60 whitespace-nowrap transition duration-state-change">${l}</a>`;

  const menu = NAV.map(([f, l, k, ic]) => `<a href="${f}" class="flex items-center gap-gutter-sm min-h-[44px] px-gutter-sm rounded-md ${k === page ? 'bg-primary-container text-primary' : 'text-on-surface hover:bg-surface-container'}">${icon(ic)}<span class="font-label text-label-md">${l}</span></a>`).join('');

  const bn = [0, 1, 3, 5].map(i => NAV[i]).map(([f, l, k, ic, s]) => `<a href="${f}" ${k === page ? 'aria-current="page"' : ''} class="flex flex-col items-center justify-center min-h-[48px] ${k === page ? 'text-primary' : 'text-on-surface-variant hover:text-on-surface'}">${icon(ic)}<span class="font-label text-label-sm mt-0.5">${s}</span></a>`).join('') + `<button type="button" id="more" class="flex flex-col items-center justify-center min-h-[48px] text-on-surface-variant hover:text-on-surface">${icon('apps')}<span class="font-label text-label-sm mt-0.5">More</span></button>`;

  document.body.className = 'bg-deep-space text-on-surface font-body antialiased selection:bg-primary selection:text-on-primary';
  document.body.innerHTML = `<div class="fixed inset-0 pointer-events-none z-0 overflow-hidden opacity-30 md:opacity-40" aria-hidden="true"><div class="absolute inset-0 nebula-backdrop"></div><div class="absolute inset-0 starfield-layer-1"></div><div class="absolute inset-0 starfield-layer-2"></div><div class="absolute inset-0 starfield-layer-3"></div></div>
  <div class="relative z-10 min-h-screen flex flex-col pb-20 md:pb-0">
   <header id="top-navbar" class="sticky top-0 z-50 w-full bg-deep-space/95 backdrop-blur-xl border-b border-outline-variant/80 py-gutter-sm md:py-gutter-md transition-all duration-state-change">
    <div class="max-w-[1360px] mx-auto px-gutter-md md:px-page-margin flex items-center justify-between gap-gutter-md">
     <a href="index.html" class="flex items-center gap-gutter-sm shrink-0 min-h-[44px] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary rounded-md"><div class="w-9 h-9 rounded-md bg-primary-container border border-primary/50 flex items-center justify-center shadow-[0_0_14px_rgba(34,211,238,0.28)] text-primary text-title-lg">${icon('rocket_launch')}</div><div class="flex flex-col"><span class="font-display text-title-md text-on-surface tracking-tight leading-none whitespace-nowrap">Rocket Launch <span class="text-primary">Analytics</span></span><span class="font-mono text-mono-sm text-on-surface-variant leading-none mt-1">MISSION CONTROL</span></div></a>
     <nav aria-label="Primary Navigation" class="hidden xl:flex items-center gap-gutter-xs">${NAV.map(link).join('')}</nav>
     <div class="flex items-center gap-gutter-sm shrink-0"><span data-slot="through" class="hidden 2xl:inline-flex px-gutter-sm py-gutter-xs rounded-full bg-surface-container border border-outline-variant font-mono text-mono-sm text-on-surface-variant whitespace-nowrap">Loading…</span><div id="mode" class="flex items-center gap-1.5 px-2 py-1 rounded-full bg-surface-container border border-outline-variant shrink-0"><span class="inline-block w-2 h-2 rounded-full bg-on-surface-variant"></span><span class="font-mono text-mono-sm text-on-surface-variant">…</span></div>
      <button type="button" id="mn" aria-label="Open navigation menu" class="xl:hidden inline-flex items-center justify-center w-[44px] h-[44px] rounded-md bg-surface-container border border-outline-variant text-on-surface hover:border-primary hover:text-primary transition duration-state-change">${icon('menu')}</button></div>
    </div>
    <nav id="mm" class="hidden xl:hidden max-w-[1360px] mx-auto px-gutter-md md:px-page-margin pt-gutter-sm grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-1">${menu}</nav>
   </header>
   <main id="main" class="flex-1 w-full ${page === 'home' ? '' : 'max-w-[1360px] mx-auto px-gutter-md md:px-page-margin py-gutter-lg md:py-gutter-xl flex flex-col gap-gutter-lg md:gap-gutter-xl'}"></main>
   <footer class="border-t border-outline-variant bg-surface/80 backdrop-blur-md"><div class="max-w-[1360px] mx-auto px-gutter-md md:px-page-margin py-gutter-lg flex items-center gap-gutter-md"><span class="material-symbols-outlined text-primary text-title-lg" aria-hidden="true">rocket_launch</span><div><div class="font-title text-title-md text-on-surface">Rocket Launch Data Analysis &amp; Success Prediction</div><div class="font-body text-body-sm text-on-surface-variant">Space Technology Project • Historical Archive &amp; Live Orbital Telemetry</div></div></footer>
  </div>
  <nav aria-label="Mobile Bottom Navigation" class="md:hidden fixed bottom-0 inset-x-0 z-50 bg-deep-space/95 backdrop-blur-lg border-t border-outline-variant px-gutter-xs py-1"><div class="grid grid-cols-5 items-center">${bn}</div></nav>`;

  const mm = $('#mm'), tog = () => mm.classList.toggle('hidden');
  $('#mn').onclick = tog;
  $('#more').onclick = () => { scrollTo({ top: 0, behavior: 'smooth' }); mm.classList.remove('hidden') };
  addEventListener('scroll', () => $('#top-navbar').classList.toggle('nav-scrolled', scrollY > 24), { passive: true });

  /* data-through pill + data-source chip, filled from the real summary */
  summary().then(async s => {
    await probe(); const m = dataMode(), d = s.data;
    const label = { backend: ['Live', 'text-success', 'bg-success animate-pulse', 'border-success/40'], kaggle: ['Kaggle', 'text-primary', 'bg-primary', 'border-primary/40'], sample: ['Sample', 'text-warning', 'bg-warning', 'border-warning/40'] }[m];
    $('#mode').className = `flex items-center gap-1.5 px-2 py-1 rounded-full bg-surface-container border ${label[3]} shrink-0`;
    $('#mode').title = { backend: 'Connected to the FastAPI backend (Kaggle data + live APIs)', kaggle: 'Backend offline: using data/kaggle/launches.json', sample: 'Backend offline: using the built-in sample data (synthetic)' }[m];
    $('#mode').innerHTML = `<span role="status" class="inline-block w-2 h-2 rounded-full ${label[2]}"></span><span class="font-mono text-mono-sm ${label[1]}">${label[0].toUpperCase()}</span>`;
    const txt = !d ? 'Data unavailable' : m === 'backend' ? `Data through ${d.year_max} • Versioned archive` : `${m === 'kaggle' ? 'Kaggle file' : 'Sample data'} ${d.year_min}–${d.year_max} • Backend offline`;
    $$('[data-slot=through]').forEach(e => e.textContent = txt);
  });
}

/* Start the single RAF loop for countdowns */
startTickLoop();

addEventListener('DOMContentLoaded', () => {
  const p = document.body.dataset.page; layout(p);
  const run = () => PAGES[p] && PAGES[p]($('#main')).catch(e => { console.error(e); toast('Page error: ' + e.message, 'er'); });
  run();
});

// Export data access functions for page scripts
export { api, summary, dataMode, probe };