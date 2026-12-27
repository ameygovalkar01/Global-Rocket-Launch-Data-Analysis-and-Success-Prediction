import {
  api, summary, dataMode, CFG,
  panel, chartBox, skel, unavailable, emptyState,
  head, hbars, table, opts, badge, setBadge, COL,
  icon, esc, num, pct, download, csvCell,
  when, utc, debounce, qs, LABEL, FIELD, BTN_P, BTN_S, dash,
  PAGES, plot, $, $$
} from '../app.js';

PAGES.performance = async m => {
  m.innerHTML = head('ML BENCHMARK', 'Model', 'Performance', 'How well the trained classifiers and simple baselines catch failed launches.', '<span data-b="meta"></span>') +
  `<aside class="glass-card rounded-lg p-gutter-md border-l-4 border-l-warning flex items-start md:items-center gap-gutter-md"><div class="w-10 h-10 rounded-md bg-warning/15 border border-warning/40 flex items-center justify-center shrink-0 text-warning text-title-lg">${icon('warning')}</div><div><h2 class="font-headline text-title-md text-on-surface" id="why">Why accuracy alone is misleading</h2><p class="font-body text-body-sm text-on-surface-variant mt-0.5">A model that always predicts "success" scores high accuracy while catching zero failures (0.00 precision, recall and F1). We evaluate the <span class="text-on-surface font-medium">failure class</span> using <span class="text-on-surface font-medium">PR-AUC</span>, <span class="text-on-surface font-medium">ROC-AUC</span> and <span class="text-on-surface font-medium">F1</span>.</p></div></aside>
   ${panel({ eye: 'FAILURE CLASS METRICS (FAILURE = POSITIVE)', title: 'Models &amp; Baselines Comparison', id: 'mt', hud: true, right: '<span id="best" class="px-2.5 py-0.5 rounded-full bg-surface-container border border-primary/40 text-primary font-mono text-mono-sm">…</span>', body: '<div id="tbl">' + skel(200) + '</div><p id="split" class="font-mono text-mono-sm text-on-surface-variant"></p>' })}
   <section class="grid grid-cols-1 lg:grid-cols-2 gap-gutter-lg items-stretch">
    ${panel({ eye: 'DISCRIMINATION', title: 'ROC Curve', id: 'c1', body: chartBox('roc', 300) })}
    ${panel({ eye: 'PRECISION VS RECALL', title: 'Precision–Recall Curve', id: 'c2', body: chartBox('pr', 300) })}
    ${panel({ eye: 'TEST SET', title: 'Confusion Matrix', id: 'c3', body: '<div id="cm">' + skel(220) + '</div>' })}
    ${panel({ eye: 'EXPLAINABILITY', title: 'Feature Importance', id: 'c4', body: '<div id="fi">' + skel(220) + '</div>' })}
   </section>`;
  const [me, mt, cv, im, s] = await Promise.all([api('/model/meta'), api('/model/metrics'), api('/model/curves'), api('/model/importance'), summary()]);
  setBadge('meta', me.meta); setBadge('mt', mt.meta); setBadge('c1', cv.meta); setBadge('c2', cv.meta); setBadge('c3', cv.meta); setBadge('c4', im.meta);
  if (s.data) $('#why').textContent = `Why accuracy alone is misleading: about ${Math.round(s.data.success_rate * 100)}% of launches succeed`;
  if (me.data) $('#split').textContent = `Trained ${me.data.trained_on} • ${me.data.rows_total != null ? `${num(me.data.rows_total)} rows • ` : ''}data ${me.data.data_range.join('–')} • test split: ${me.data.test_split}${me.data.threshold != null ? ` • threshold: ${me.data.threshold}` : ''} • target: ${me.data.target}`;
  if (mt.data) {
    const best = mt.data.filter(x => !/^baseline/i.test(x.model)).reduce((a, b) => b.pr_auc > a.pr_auc ? b : a), isBase = x => /^baseline/i.test(x.model);
    $('#best').textContent = `Best by PR-AUC: ${best.model} (${best.pr_auc.toFixed(3)})`;
    const order = [...mt.data].sort((a, b) => isBase(a) - isBase(b) || b.pr_auc - a.pr_auc);
    const zero = v => v === 0 ? 'text-error' : '';
    $('#tbl').innerHTML = table([['Model / Baseline', x => `<span class="${isBase(x) ? 'text-on-surface-variant' : 'text-on-surface font-semibold'}">${esc(x.model)}</span>${x === best ? ' <span class="ml-2 px-2 py-0.5 rounded-full bg-surface-container border border-primary/50 text-primary text-[11px]">BEST PR-AUC</span>' : ''}`], ['Precision', x => `<span class="${zero(x.precision)}">${x.precision.toFixed(3)}</span>`, 'r'], ['Recall', x => `<span class="${zero(x.recall)}">${x.recall.toFixed(3)}</span>`, 'r'], ['F1', x => `<span class="${zero(x.f1)}">${x.f1.toFixed(3)}</span>`, 'r'], ['ROC-AUC', x => `<span class="${x === best ? 'text-primary font-bold' : ''}">${x.roc_auc.toFixed(3)}</span>`, 'r'], ['PR-AUC', x => `<span class="${x === best ? 'text-primary font-bold' : ''}">${x.pr_auc.toFixed(3)}</span>`, 'r']], order);
  } else $('#tbl').innerHTML = unavailable();
  if (cv.data) {
    plot('roc', [{ x: cv.data.roc.fpr, y: cv.data.roc.tpr, type: 'scatter', mode: 'lines', name: me.data ? me.data.best_model : 'Model', fill: 'tozeroy', fillcolor: 'rgba(34,211,238,0.10)', line: { color: COL.cy, width: 3 } }, { x: [0, 1], y: [0, 1], mode: 'lines', name: 'Random', line: { color: COL.mu, dash: 'dot' } }], { xaxis: { title: 'False positive rate' }, yaxis: { title: 'True positive rate' } });
    plot('pr', [{ x: cv.data.pr.recall, y: cv.data.pr.precision, type: 'scatter', mode: 'lines', name: me.data ? me.data.best_model : 'Model', line: { color: COL.vi, width: 3 } }], { xaxis: { title: 'Recall' }, yaxis: { title: 'Precision' }, showlegend: false });
    const c = cv.data.confusion, cell = (v, l, good) => `<div class="rounded-md border ${good ? 'border-success/40 bg-success/10' : 'border-error/40 bg-error/10'} p-gutter-md flex flex-col items-center justify-center"><span class="font-mono text-mono-xl-mobile md:text-mono-xl ${good ? 'text-success' : 'text-error'} tabular-nums">${num(v)}</span><span class="font-mono text-mono-sm text-on-surface-variant uppercase mt-1">${l}</span></div>`, hd = t => `<div class="font-mono text-mono-sm text-on-surface-variant uppercase flex items-center justify-center text-center">${t}</div>`;
    $('#cm').innerHTML = `<div class="grid gap-gutter-sm" style="grid-template-columns:auto 1fr 1fr">${hd('')}${hd('Pred. success')}${hd('Pred. failure')}${hd('Actual success')}${cell(c.tn, 'True negative', 1)}${cell(c.fp, 'False positive', 0)}${hd('Actual failure')}${cell(c.fn, 'False negative', 0)}${cell(c.tp, 'True positive', 1)}</div>`;
  } else { $('#roc').innerHTML = $('#pr').innerHTML = $('#cm').innerHTML = unavailable() }
  $('#fi').innerHTML = im.data ? hbars([...im.data].sort((a, b) => b.value - a.value).map(x => ({ label: x.feature, value: x.value })), { fmt: v => (v * 100).toFixed(0) + '%' }) : unavailable();
};