/* No metrics are computed or inferred in this presentation layer. */
(() => {
  'use strict';
  if (!window.Chart) return;
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const options = {responsive: true, maintainAspectRatio: false, animation: reduced ? false : undefined, plugins: {legend: {position: 'bottom'}}, scales: {y: {beginAtZero: true}}};
  const read = id => {
    const source = document.getElementById(id);
    try { return source ? JSON.parse(source.textContent) : null; } catch (_) { return null; }
  };
  const data = read('ml-chart-data');
  const target = document.getElementById('ml-comparison');
  if (target && Array.isArray(data) && data.length) {
    const metrics = [['accuracy', 'Accuracy', '#047857'], ['precision', 'Precision macro', '#0284c7'], ['recall', 'Recall macro', '#d97706'], ['f1', 'F1 macro', '#7c3aed']];
    new Chart(target, {type: 'bar', data: {labels: data.map(row => row.label), datasets: metrics.map(([key, label, color]) => ({label, data: data.map(row => Number.isFinite(row[key]) ? row[key] : null), backgroundColor: color, borderRadius: 3}))}, options: {...options, scales: {y: {min: 0, max: 1}, x: {ticks: {maxRotation: 45, maxTicksLimit: 12}}}}});
  }
  const detail = read('ml-detail-data');
  if (!detail) return;
  const bars = (id, labels, values, label) => {
    const canvas = document.getElementById(id);
    if (!canvas || !Array.isArray(values) || !values.every(Number.isFinite)) return;
    new Chart(canvas, {type: 'bar', data: {labels, datasets: [{label, data: values, backgroundColor: ['#047857', '#64748b'], borderRadius: 5}]}, options: {...options, plugins: {legend: {display: false}}, scales: {y: {beginAtZero: true, ticks: {precision: 0}}}}});
  };
  bars('ml-split', ['Training', 'Testing'], detail.split, 'Jumlah alternatif');
  bars('ml-support', ['0 · Tidak Layak', '1 · Layak'], detail.support, 'Support testing');
})();
