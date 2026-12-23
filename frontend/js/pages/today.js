import {
  api, summary, dataMode, CFG,
  panel, chartBox, skel, unavailable, emptyState,
  head, hbars, table, opts, badge, setBadge, COL,
  icon, esc, num, pct, download, csvCell,
  when, utc, debounce, qs, LABEL, FIELD, BTN_P, BTN_S, dash,
  tile,
  PAGES, $, $$
} from '../app.js';

PAGES.today = async m => {
  m.innerHTML = head('NASA OPEN APIS', 'Space', 'Today', 'Astronomy Picture of the Day, near-Earth asteroids this week, solar flares (30 days), and the live ISS orbital map.') +
  `<section class="grid grid-cols-1 lg:grid-cols-12 gap-gutter-lg items-stretch">
    <div class="lg:col-span-7 flex">${panel({ eye: 'IMAGE FROM NASA • <span id="a-date">…</span>', title: '<span id="a-title">Astronomy Picture of the Day</span>', id: 'a', hud: true, cls: 'w-full', body: '<div id="apod">' + skel(300) + '</div>' })}</div>
    <div class="lg:col-span-5 flex">${panel({ eye: 'ORBITAL STATION', title: 'Live ISS Map &amp; Crew', id: 'i', hud: true, cls: 'w-full', right: '<span id="crew" class="px-2.5 py-0.5 rounded-full bg-surface-container border border-primary/40 text-primary font-mono text-mono-sm">… crew</span>',
      body: `<div id="map" class="rounded-md border border-outline-variant overflow-hidden bg-deep-space/90" style="height:260px"></div><div class="grid grid-cols-3 gap-gutter-sm font-mono text-mono-sm">${tile('Position', '<span id="i-pos">…</span>')}${tile('Altitude', '<span id="i-alt">…</span>')}${tile('Speed', '<span id="i-spd">…</span>', 'text-primary')}</div><p id="names" class="font-mono text-mono-sm text-on-surface-variant"></p>` })}</div>
  </section>
  <section class="grid grid-cols-1 lg:grid-cols-12 gap-gutter-lg items-stretch">
    <div class="lg:col-span-7 flex">${panel({ eye: 'NASA NEOWS FEED', title: 'Asteroids This Week', id: 's', cls: 'w-full', body: '<div id="as">' + skel(200) + '</div>' })}</div>
    <div class="lg:col-span-5 flex">${panel({ eye: 'NASA DONKI', title: 'Solar Flares (Last 30 Days)', id: 'f', cls: 'w-full', body: '<div id="fl" class="flex flex-col gap-gutter-sm">' + skel(200) + '</div>' })}</div>
  </section>`;
  const [a, s, f, c] = await Promise.all([api('/nasa/apod'), api('/nasa/asteroids'), api('/nasa/flares'), api('/iss/crew')]);
  setBadge('a', a.meta); setBadge('s', s.meta); setBadge('f', f.meta);
    if (a.data) {
    const u = /^https:\/\//.test(a.data.url || '') ? a.data.url : '';
    const isVid = a.data.media_type === 'video';
    const v = /^https:\/\//.test(a.data.video_url || '') ? a.data.video_url : '';
    const mediaHtml = u
      ? (isVid && v
          ? `<a href="${esc(v)}" target="_blank" rel="noopener noreferrer" class="relative block"><img alt="${esc(a.data.title)}" src="${esc(u)}" referrerpolicy="no-referrer" class="w-full h-64 object-cover rounded-md border border-outline-variant"><span class="absolute bottom-2 right-2 px-2.5 py-1 rounded bg-black/75 text-white font-mono text-mono-sm">▶ Watch Video</span></a>`
          : `<img alt="${esc(a.data.title)}" src="${esc(u)}" referrerpolicy="no-referrer" class="w-full h-64 object-cover rounded-md border border-outline-variant" onerror="this.outerHTML='<div class=&quot;w-full h-64 rounded-md border border-outline-variant bg-surface-container flex items-center justify-center text-on-surface-variant font-mono text-mono-sm&quot;>Image unavailable</div>'">`)
      : (isVid && v
          ? `<a href="${esc(v)}" target="_blank" rel="noopener noreferrer" class="w-full h-64 rounded-md border border-outline-variant bg-surface-container flex items-center justify-center text-on-surface-variant font-mono text-mono-sm hover:underline">▶ Watch NASA Video ↗</a>`
          : `<div class="w-full h-64 rounded-md border border-outline-variant bg-surface-container flex items-center justify-center text-on-surface-variant font-mono text-mono-sm">Image unavailable</div>`);
    $('#a-date').textContent = a.data.date || '';
    $('#a-title').textContent = a.data.title || 'Astronomy Picture of the Day';
    $('#apod').innerHTML = `<div class="flex flex-col gap-gutter-md">${mediaHtml}<p class="font-body text-body-md text-on-surface-variant text-pretty">${esc(a.data.explanation)}</p></div>`;
  } else $('#apod').innerHTML = unavailable();

  $('#as').innerHTML = s.data ? table([['Name', x => `<span class="text-on-surface">${esc(x.name)}</span>`], ['Date', x => esc(x.date)], ['Size', x => x.diameter_m + ' m', 'r'], ['Speed', x => num(x.velocity_kmh) + ' km/h', 'r'], ['Miss distance', x => num(x.miss_km) + ' km', 'r'], ['', x => x.hazardous ? '<span class="px-2 py-0.5 rounded-full bg-surface-container border border-error/50 text-error">Hazardous</span>' : '<span class="text-on-surface-variant">Safe</span>']], s.data) : unavailable();
  $('#fl').innerHTML = f.data ? (f.data.length ? f.data.map(x => { const k = String(x.class)[0], cl = k === 'X' ? 'border-error/50 text-error' : k === 'M' ? 'border-warning/50 text-warning' : 'border-outline text-on-surface-variant'; return `<div class="p-3 rounded-DEFAULT bg-surface-container/70 border border-outline-variant flex items-center justify-between gap-3 font-mono text-mono-sm"><div class="min-w-0"><div class="text-on-surface truncate">${x.region ? esc(x.region) + ' • ' : ''}Peak ${esc(utc(x.net))}</div></div><span class="px-2.5 py-0.5 rounded-full bg-surface-container border ${cl} shrink-0">${esc(x.class)}</span></div>` }).join('') : emptyState('No flares recorded in this period')) : unavailable();
  if (c.data) { $('#crew').textContent = `${c.data.count} Crew Aboard`; $('#names').textContent = (c.data.names || []).join(' • ') } else $('#crew').textContent = 'Crew unknown';

  /* Leaflet ISS map with trail (dark Esri World Dark Gray tiles, no API key required) */
  const M = $('#map');
  if (typeof L === 'undefined') { M.innerHTML = '<p class="p-4 font-mono text-mono-sm text-on-surface-variant">Map library could not load (check internet).</p>' }
  else {
    const map = L.map(M, { worldCopyJump: true, zoomControl: false, attributionControl: false }).setView([20, 0], 1);
    L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}', { maxZoom: 6 }).addTo(map);
    const mk = L.circleMarker([0, 0], { radius: 7, color: COL.cy, fillColor: COL.cy, fillOpacity: .9 }).addTo(map); let trail = []; const line = L.polyline([], { color: COL.vi, weight: 2 }).addTo(map);
    const go = async () => { const r = await api('/iss/position'); if (!r.data) return; const d = r.data, p = [d.latitude, d.longitude]; setBadge('i', r.meta);
      if (trail.length && Math.abs(trail.at(-1)[1] - p[1]) > 180) trail = []; trail.push(p); trail = trail.slice(-80); line.setLatLngs(trail); mk.setLatLng(p);
      $('#i-pos').textContent = `${p[0].toFixed(1)}°, ${p[1].toFixed(1)}°`; $('#i-alt').textContent = d.altitude_km + ' km'; $('#i-spd').textContent = num(d.velocity_kmh) + ' km/h' };
    go(); setInterval(go, 5000);
  }
};