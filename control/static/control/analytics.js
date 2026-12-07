(function () {
  if (!window.Chart) return;
  var dark = document.documentElement.getAttribute("data-bs-theme") === "dark";
  var grid = dark ? "rgba(255,255,255,.06)" : "rgba(15,23,42,.06)", text = dark ? "#8D99AB" : "#64748B";
  var ink = dark ? "#C3CCD8" : "#071426";
  document.addEventListener("xv:theme", function () { location.reload(); });
  var base = {responsive: true, maintainAspectRatio: false, interaction: {mode: "index", intersect: false},
    plugins: {legend: {labels: {color: text, usePointStyle: true, boxWidth: 8, boxHeight: 8}}},
    scales: {x: {grid: {display: false}, ticks: {color: text, maxRotation: 0, autoSkip: true, maxTicksLimit: 8}},
             y: {beginAtZero: true, grid: {color: grid}, ticks: {color: text, precision: 0}}}};
  var v = JSON.parse(document.getElementById("visits-data").textContent);
  new Chart(document.getElementById("visits"), {type: "line", options: base, data: {labels: v.labels, datasets: [
    {label: "Page views", data: v.views, borderColor: "#8A2BE2", backgroundColor: "rgba(138,43,226,.12)", fill: true, tension: .35, pointRadius: 0, borderWidth: 2},
    {label: "Visitors", data: v.visitors, borderColor: ink, borderDash: [5, 4], tension: .35, pointRadius: 0, borderWidth: 2}]}});
  var f = JSON.parse(document.getElementById("forms-data").textContent);
  var colors = ["#8A2BE2", "#FF5722", "#22A06B", ink];
  var o = JSON.parse(JSON.stringify(base)); o.scales.x.stacked = true; o.scales.y.stacked = true;
  new Chart(document.getElementById("forms"), {type: "bar", options: o, data: {labels: f.labels, datasets: f.series.map(function (s, i) {
    return {label: s.name, data: s.data, backgroundColor: colors[i], borderRadius: 3, maxBarThickness: 16}; })}});
})();
