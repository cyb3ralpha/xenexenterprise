/* Overview charts (data comes from real database counts in the page). */
(function () {
  "use strict";
  var el = document.getElementById("xv-charts");
  if (!el || !window.Chart) return;
  var d = JSON.parse(el.textContent);
  var dark = document.documentElement.getAttribute("data-bs-theme") === "dark";
  var text = dark ? "#8D99AB" : "#64748B", grid = dark ? "rgba(255,255,255,.06)" : "rgba(15,23,42,.06)";
  var colors = ["#8A2BE2", "#FF5722", "#22A06B", "#8B5CF6", "#EF4444", "#94A3B8"];
  Chart.defaults.font.family = getComputedStyle(document.body).fontFamily;
  Chart.defaults.color = text;
  document.addEventListener("xv:theme", function () { location.reload(); });
  if (d.weekly && document.getElementById("xvWeekly")) {
    new Chart(document.getElementById("xvWeekly"), {type: "bar",
      data: {labels: d.weekly.labels, datasets: d.weekly.series.map(function (s, i) {
        return {label: s.name, data: s.data, backgroundColor: colors[i], borderRadius: 4, maxBarThickness: 18}; })},
      options: {maintainAspectRatio: false, plugins: {legend: {position: "bottom", labels: {usePointStyle: true, boxWidth: 8, boxHeight: 8}}},
        scales: {x: {grid: {display: false}}, y: {beginAtZero: true, grid: {color: grid}, ticks: {precision: 0}}}}});
  }
  if (d.apps && document.getElementById("xvApps")) {
    var total = d.apps.data.reduce(function (a, b) { return a + b; }, 0);
    new Chart(document.getElementById("xvApps"), {type: "doughnut",
      data: {labels: d.apps.labels, datasets: [{data: total ? d.apps.data : [1], backgroundColor: total ? colors : [grid], borderWidth: 0}]},
      options: {maintainAspectRatio: false, cutout: "68%", plugins: {legend: {position: "bottom", labels: {usePointStyle: true, boxWidth: 8, boxHeight: 8,
        filter: function () { return !!total; }}}, tooltip: {enabled: !!total}}}});
  }
})();
