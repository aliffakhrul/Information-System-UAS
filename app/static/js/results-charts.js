/* Charts visualize persisted server values; tables remain the canonical fallback. */
(() => {
  'use strict';
  const source = document.getElementById('wp-chart-data');
  if (!source || !window.Chart) return;
  let data;
  try { data = JSON.parse(source.textContent); } catch (_) { return; }
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const colors = ['#047857', '#64748b', '#0284c7', '#d97706', '#7c3aed'];
  const render = (id, type, labels, values, label, extra = {}) => {
    const target = document.getElementById(id);
    if (!target || !values.length || !values.every(Number.isFinite)) return;
    new Chart(target, {type, data: {labels, datasets: [{label, data: values, backgroundColor: type === 'doughnut' ? colors : '#047857', borderRadius: type === 'bar' ? 4 : 0}]}, options: {responsive: true, maintainAspectRatio: false, animation: reduced ? false : undefined, plugins: {legend: {display: type === 'doughnut', position: 'bottom'}}, ...extra}});
  };
  render('wp-distribution', 'doughnut', ['Layak menurut WP', 'Tidak Layak menurut WP'], data.distribution, 'Alternatif');
  render('wp-weights', 'bar', data.weights.map(r => r.code), data.weights.map(r => r.value), 'Bobot normalisasi', {scales: {y: {beginAtZero: true, max: 1}}});
  render('wp-ranking', 'bar', data.ranking.map(r => `${r.code} (#${r.rank})`), data.ranking.map(r => r.v), 'Vektor V', {scales: {y: {beginAtZero: true}, x: {ticks: {maxTicksLimit: 12, maxRotation: 45}}}});
})();
