/* Xenex dashboard behaviour: collapsible sidebar, confirmations, bulk selection, image previews. */
(function () {
  "use strict";
  var body = document.body;
  var root = document.documentElement;

  // Light / dark theme, remembered per browser (defaults to the device setting).
  var themeBtn = document.getElementById("xvTheme");
  if (themeBtn) themeBtn.addEventListener("click", function () {
    var next = root.getAttribute("data-bs-theme") === "dark" ? "light" : "dark";
    root.setAttribute("data-bs-theme", next);
    try { localStorage.setItem("xv-theme", next); } catch (e) {}
    document.dispatchEvent(new CustomEvent("xv:theme", {detail: next}));
  });

  // Press "/" to jump to the global search.
  document.addEventListener("keydown", function (ev) {
    var s = document.getElementById("xvGlobalSearch");
    var tag = (ev.target.tagName || "").toLowerCase();
    if (ev.key === "/" && s && tag !== "input" && tag !== "textarea" && tag !== "select" && !ev.target.isContentEditable) {
      ev.preventDefault(); s.focus(); s.select();
    }
  });

  // Sidebar collapse (desktop), remembered per browser.
  var KEY = "xv-sidebar-collapsed";
  try { if (localStorage.getItem(KEY) === "1") body.classList.add("xv-collapsed"); } catch (e) {}
  var tips = [];
  function syncTooltips() {
    tips.forEach(function (t) { t.dispose(); });
    tips = [];
    if (body.classList.contains("xv-collapsed") && window.matchMedia("(min-width: 992px)").matches && window.bootstrap) {
      document.querySelectorAll(".xv-nav-link[data-bs-title]").forEach(function (el) {
        tips.push(new bootstrap.Tooltip(el, {placement: "right", trigger: "hover focus"}));
      });
    }
  }
  var btn = document.getElementById("xvCollapse");
  if (btn) btn.addEventListener("click", function () {
    body.classList.toggle("xv-collapsed");
    try { localStorage.setItem(KEY, body.classList.contains("xv-collapsed") ? "1" : "0"); } catch (e) {}
    syncTooltips();
  });
  syncTooltips();

  // Sidebar groups open and close; the choice is remembered. A group you're inside always stays open.
  var GKEY = "xv-nav-groups";
  var saved = {};
  try { saved = JSON.parse(localStorage.getItem(GKEY) || "{}"); } catch (e) {}
  document.querySelectorAll(".xv-nav-group[data-group]").forEach(function (g) {
    var head = g.querySelector(".xv-nav-heading");
    var name = g.dataset.group;
    var hasActive = !!g.querySelector(".xv-nav-link.active");
    var open = hasActive ? true : (name in saved ? saved[name] : g.hasAttribute("data-open"));
    function apply(o) { g.classList.toggle("is-open", o); head.setAttribute("aria-expanded", o ? "true" : "false"); }
    apply(open);
    head.addEventListener("click", function () {
      var o = !g.classList.contains("is-open");
      apply(o);
      saved[name] = o;
      try { localStorage.setItem(GKEY, JSON.stringify(saved)); } catch (e) {}
    });
  });

  // Long forms: highlight the section you're reading in the "Jump to" bar.
  var jump = document.querySelector(".xv-jump");
  if (jump && "IntersectionObserver" in window) {
    var links = {};
    jump.querySelectorAll("a[href^='#']").forEach(function (a) { links[a.getAttribute("href").slice(1)] = a; });
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (en.isIntersecting && links[en.target.id]) {
          Object.values(links).forEach(function (a) { a.classList.remove("active"); });
          links[en.target.id].classList.add("active");
        }
      });
    }, {rootMargin: "-120px 0px -60% 0px"});
    Object.keys(links).forEach(function (id) { var el = document.getElementById(id); if (el) io.observe(el); });
  }

  // Confirmation dialog for any form/button with data-confirm.
  var modalEl = document.getElementById("xvConfirm");
  var pending = null;
  document.addEventListener("submit", function (ev) {
    var form = ev.target;
    var trigger = ev.submitter && ev.submitter.dataset.confirm ? ev.submitter : form;
    var text = trigger.dataset ? trigger.dataset.confirm : null;
    if (!text || form.dataset.confirmed === "1" || !modalEl || !window.bootstrap) return;
    ev.preventDefault();
    pending = {form: form, submitter: ev.submitter};
    document.getElementById("xvConfirmText").textContent = text;
    var ok = document.getElementById("xvConfirmOk");
    ok.className = "btn " + (trigger.dataset.confirmStyle || "btn-primary");
    ok.textContent = trigger.dataset.confirmLabel || "Continue";
    bootstrap.Modal.getOrCreateInstance(modalEl).show();
  }, true);
  var okBtn = document.getElementById("xvConfirmOk");
  if (okBtn) okBtn.addEventListener("click", function () {
    if (!pending) return;
    var f = pending.form, s = pending.submitter;
    f.dataset.confirmed = "1";
    if (s && s.name) { var h = document.createElement("input"); h.type = "hidden"; h.name = s.name; h.value = s.value; f.appendChild(h); }
    bootstrap.Modal.getInstance(modalEl).hide();
    okBtn.disabled = true;
    f.submit();
  });

  // Loading state on submit.
  document.addEventListener("submit", function (ev) {
    if (ev.defaultPrevented) return;
    var b = ev.submitter;
    if (b && b.classList.contains("btn") && !b.dataset.noSpinner) {
      setTimeout(function () { b.disabled = true; b.insertAdjacentHTML("afterbegin", '<span class="spinner-border spinner-border-sm me-1" aria-hidden="true"></span>'); }, 0);
    }
  });

  // Bulk selection on list pages.
  var all = document.getElementById("xvSelectAll");
  var bar = document.getElementById("xvBulkBar");
  function boxes() { return Array.prototype.slice.call(document.querySelectorAll("input.xv-row-check")); }
  function refresh() {
    if (!bar) return;
    var picked = boxes().filter(function (b) { return b.checked; });
    bar.classList.toggle("show", picked.length > 0);
    var c = document.getElementById("xvBulkCount");
    if (c) c.textContent = picked.length;
    var holder = document.getElementById("xvBulkIds");
    if (holder) {
      holder.innerHTML = "";
      picked.forEach(function (b) { var i = document.createElement("input"); i.type = "hidden"; i.name = "ids"; i.value = b.value; holder.appendChild(i); });
    }
  }
  if (all) all.addEventListener("change", function () { boxes().forEach(function (b) { b.checked = all.checked; }); refresh(); });
  document.addEventListener("change", function (ev) { if (ev.target.classList && ev.target.classList.contains("xv-row-check")) refresh(); });
  // Keep desktop and mobile checkboxes for the same row in sync.
  document.addEventListener("change", function (ev) {
    var t = ev.target;
    if (!t.classList || !t.classList.contains("xv-row-check")) return;
    document.querySelectorAll('input.xv-row-check[value="' + t.value + '"]').forEach(function (b) { b.checked = t.checked; });
    refresh();
  });

  // Auto-submit filter selects.
  document.querySelectorAll("select[data-autosubmit]").forEach(function (s) {
    s.addEventListener("change", function () { s.form.submit(); });
  });

  // Live preview for image uploads.
  document.querySelectorAll('input[type=file][accept^="image"]').forEach(function (input) {
    input.addEventListener("change", function () {
      var f = input.files && input.files[0];
      var target = document.getElementById("preview-" + input.name);
      if (!f || !target) return;
      if (f.size > 4 * 1024 * 1024) { alert("This image is larger than 4 MB. Please choose a smaller file."); input.value = ""; return; }
      var url = URL.createObjectURL(f);
      target.innerHTML = '<img src="' + url + '" alt="Preview of the new image">';
    });
  });

  // Warn before leaving a form with unsaved changes.
  var dirty = false;
  var guarded = document.querySelector("form[data-guard]");
  if (guarded) {
    guarded.addEventListener("input", function () { dirty = true; });
    guarded.addEventListener("submit", function () { dirty = false; });
    window.addEventListener("beforeunload", function (e) { if (dirty) { e.preventDefault(); e.returnValue = ""; } });
  }
})();

/* Media library: copy links, drag & drop upload, tooltips. */
(function () {
  "use strict";
  document.addEventListener("click", function (ev) {
    var b = ev.target.closest("[data-copy]");
    if (!b) return;
    var url = new URL(b.dataset.copy, location.origin).href;
    var done = function () { var t = b.innerHTML; b.innerHTML = '<i class="bi bi-check2"></i> Copied'; setTimeout(function () { b.innerHTML = t; }, 1400); };
    if (navigator.clipboard) navigator.clipboard.writeText(url).then(done, function () { prompt("Copy this link:", url); });
    else prompt("Copy this link:", url);
  });
  var drop = document.querySelector(".xv-drop"), input = document.getElementById("xvFiles"), list = document.getElementById("xvFileList");
  if (drop && input) {
    var show = function () { list.textContent = input.files.length ? Array.prototype.map.call(input.files, function (f) { return f.name; }).join(", ") : ""; };
    input.addEventListener("change", show);
    ["dragenter", "dragover"].forEach(function (e) { drop.addEventListener(e, function (ev) { ev.preventDefault(); drop.classList.add("is-over"); }); });
    ["dragleave", "drop"].forEach(function (e) { drop.addEventListener(e, function () { drop.classList.remove("is-over"); }); });
    drop.addEventListener("drop", function (ev) { ev.preventDefault(); if (ev.dataTransfer.files.length) { input.files = ev.dataTransfer.files; show(); } });
  }
  if (window.bootstrap) document.querySelectorAll('[data-bs-toggle="tooltip"]').forEach(function (el) { new bootstrap.Tooltip(el); });
})();

// Text boxes start small and grow with their content.
(function () {
  function fit(el) { el.style.height = "auto"; el.style.height = Math.min(el.scrollHeight + 2, 600) + "px"; }
  document.querySelectorAll("textarea[data-autogrow]").forEach(function (el) {
    el.style.overflowY = "hidden"; el.style.resize = "vertical";
    fit(el); el.addEventListener("input", function () { fit(el); });
  });
})();
