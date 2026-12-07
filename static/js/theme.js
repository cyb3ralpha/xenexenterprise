/* Xenex public site: vanilla JS, no dependencies. Every effect respects prefers-reduced-motion. */
(function () {
  'use strict';
  var doc = document, win = window;
  win.__xv = true;
  var reduce = win.matchMedia && win.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var fine = win.matchMedia && win.matchMedia('(pointer:fine)').matches;
  var $ = function (s, c) { return (c || doc).querySelector(s); };
  var $$ = function (s, c) { return Array.prototype.slice.call((c || doc).querySelectorAll(s)); };
  var hasIO = 'IntersectionObserver' in win;

  /* ---------- Split headings into masked words ---------- */
  function splitWords(el) {
    var i = 0;
    (function walk(node) {
      Array.prototype.slice.call(node.childNodes).forEach(function (n) {
        if (n.nodeType === 3) {
          var parts = n.textContent.split(/(\s+)/), frag = doc.createDocumentFragment();
          parts.forEach(function (p) {
            if (!p) return;
            if (/^\s+$/.test(p)) { frag.appendChild(doc.createTextNode(' ')); return; }
            var w = doc.createElement('span'), inner = doc.createElement('span');
            w.className = 'w'; inner.textContent = p; inner.style.setProperty('--wi', i++);
            w.appendChild(inner); frag.appendChild(w);
          });
          node.replaceChild(frag, n);
        } else if (n.nodeType === 1 && !n.classList.contains('w')) walk(n);
      });
    })(el);
  }
  if (!reduce) $$('[data-split]').forEach(splitWords);

  /* ---------- In-view observer (reveals, masks, dividers, footer word) ---------- */
  var inView = $$('.reveal, [data-split], [data-observe]');
  if (hasIO && !reduce) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) { if (en.isIntersecting) { en.target.classList.add('in'); io.unobserve(en.target); } });
    }, { threshold: 0.14, rootMargin: '0px 0px -6% 0px' });
    inView.forEach(function (el) { io.observe(el); });
  } else inView.forEach(function (el) { el.classList.add('in'); });

  /* ---------- Hero entrance ---------- */
  var hero = $('.hero');
  if (hero) requestAnimationFrame(function () { setTimeout(function () { hero.classList.add('in'); }, 60); });

  /* ---------- Header: solid on scroll, hide on scroll down ---------- */
  var header = $('#siteHeader'), toTop = $('#toTop'), lastY = 0, ticking = false;
  function onScroll() {
    var y = win.pageYOffset || doc.documentElement.scrollTop;
    if (header) {
      header.classList.toggle('is-scrolled', y > 24);
      if (y > 360 && y > lastY + 4) header.classList.add('is-hidden');
      else if (y < lastY - 4 || y < 360) header.classList.remove('is-hidden');
    }
    if (toTop) toTop.classList.toggle('show', y > 700);
    lastY = y; ticking = false;
  }
  win.addEventListener('scroll', function () { if (!ticking) { ticking = true; requestAnimationFrame(onScroll); } }, { passive: true });
  onScroll();
  if (toTop) toTop.addEventListener('click', function () { win.scrollTo({ top: 0, behavior: reduce ? 'auto' : 'smooth' }); });

  /* ---------- Mobile menu (full screen) ---------- */
  var burger = $('#burger'), mnav = $('#mnav'), mclose = $('#mnavClose');
  function setMenu(open) {
    if (!mnav) return;
    mnav.classList.toggle('is-open', open);
    mnav.setAttribute('aria-hidden', open ? 'false' : 'true');
    if (burger) burger.setAttribute('aria-expanded', open ? 'true' : 'false');
    doc.body.classList.toggle('no-scroll', open);
    if (open && mclose) mclose.focus(); else if (!open && burger) burger.focus();
  }
  if (burger) burger.addEventListener('click', function () { setMenu(true); });
  if (mclose) mclose.addEventListener('click', function () { setMenu(false); });
  doc.addEventListener('keydown', function (e) { if (e.key === 'Escape' && mnav && mnav.classList.contains('is-open')) setMenu(false); });
  $$('.mnav__toggle').forEach(function (b) {
    b.addEventListener('click', function () {
      var item = b.parentNode, open = !item.classList.contains('open');
      item.classList.toggle('open', open); b.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
  });
  win.addEventListener('resize', function () { if (win.innerWidth > 1000 && mnav && mnav.classList.contains('is-open')) setMenu(false); });

  /* ---------- Toasts ---------- */
  $$('.toast').forEach(function (t) {
    var x = $('.toast__x', t);
    function hide() { t.classList.add('is-hide'); setTimeout(function () { t.remove(); }, 450); }
    if (x) x.addEventListener('click', hide); setTimeout(hide, 7000);
  });

  /* ---------- Counters ---------- */
  function runCounter(el) {
    var end = parseInt(el.getAttribute('data-count'), 10) || 0;
    if (reduce || end === 0) { el.textContent = end.toLocaleString(); return; }
    var dur = 1800, start = null;
    function step(ts) {
      if (!start) start = ts; var p = Math.min((ts - start) / dur, 1), eased = 1 - Math.pow(1 - p, 4);
      el.textContent = Math.floor(eased * end).toLocaleString();
      if (p < 1) requestAnimationFrame(step); else el.textContent = end.toLocaleString();
    }
    requestAnimationFrame(step);
  }
  var counters = $$('[data-count]');
  if (counters.length) {
    if (hasIO) {
      var cio = new IntersectionObserver(function (es) { es.forEach(function (e) { if (e.isIntersecting) { setTimeout(function () { runCounter(e.target); }, 900); cio.unobserve(e.target); } }); }, { threshold: 0.5 });
      counters.forEach(function (c) { cio.observe(c); });
    } else counters.forEach(runCounter);
  }

  /* ---------- Pinned scroll sections (scroll-linked on wide screens; stacked on phones & tablets) ---------- */
  var pinMQ = win.matchMedia('(min-width: 1px)');
  var hpins = $$('[data-hpin]').map(function (sec) {
    return { sec: sec, track: $('[data-hpin-track]', sec), n: $$('.panel', sec).length, dots: $$('.pinbar__dots span', sec), cur: $('[data-pin-cur]', sec), cue: $('[data-pin-cue]', sec), last: -1 };
  });
  var vpins = $$('[data-vpin]').map(function (sec) {
    return { sec: sec, cards: $$('[data-scard]', sec), dots: $$('.pinbar__dots span', sec), cur: $('[data-pin-cur]', sec), last: -1 };
  });
  function pad2(n) { return (n < 10 ? '0' : '') + n; }
  function setActive(p, k, accent) {
    if (k === p.last) return; p.last = k;
    p.dots.forEach(function (d, i) { d.classList.toggle('on', i === k); });
    if (p.cur) { p.cur.textContent = pad2(k + 1); if (accent) p.cur.style.color = accent; }
  }
  var scaled = doc.documentElement.hasAttribute('data-xv-scaled');   // phone showing the laptop layout
  function sizePins() {
    var on = pinMQ.matches && !reduce && !scaled;
    hpins.forEach(function (p) {
      if (!on) { p.sec.style.height = ''; p.track.style.transform = ''; return; }
      var narrow = win.innerWidth < 900;
      p.panels = Array.prototype.slice.call(p.track.children);
      p.dist = (p.n - 1) * p.track.firstElementChild.offsetWidth;   // sideways travel
      // travel + a hold at the end (shorter on phones so it never feels stuck)
      p.sec.style.height = (p.dist * (narrow ? 1.6 : 1) + win.innerHeight * (narrow ? 1.35 : 2)) + 'px';
      p.speed = narrow ? 1.6 : 1;
    });
    vpins.forEach(function (p) {
      if (!on) { p.sec.style.height = ''; p.cards.forEach(function (c) { c.style.transform = ''; }); return; }
      p.sec.style.height = ((p.cards.length + (win.innerWidth < 900 ? 0.4 : 1)) * win.innerHeight) + 'px';
    });
    updatePins();
  }
  function updatePins() {
    if (!pinMQ.matches || reduce || scaled) return;
    hpins.forEach(function (p) {
      var y = -p.sec.getBoundingClientRect().top;
      var t = Math.max(0, Math.min(1, y / (p.dist * (p.speed || 1))));
      p.track.style.transform = 'translate3d(' + (-t * p.dist).toFixed(1) + 'px,0,0)';
      var k = Math.round(t * (p.n - 1));
      if (win.innerWidth < 900 && p.panels) {   // phones: fade the neighbouring slide so texts never collide
        var pos = t * (p.n - 1);
        p.panels.forEach(function (el, i) {
          var o = Math.max(0, Math.min(1, 1 - Math.abs(pos - i) * 1.8)).toFixed(3);
          var l = el.querySelector('.panel__left'), c = el.querySelector('.tiltcard');
          if (l) l.style.opacity = o; if (c) c.style.opacity = o;
        });
      }
      setActive(p, k, getComputedStyle(p.track.children[k]).getPropertyValue('--ac'));
      if (p.cue) p.cue.classList.toggle('is-off', t > 0.02);
    });
    vpins.forEach(function (p) {
      var n = p.cards.length, total = n * win.innerHeight;
      var t = Math.max(0, Math.min(1, -p.sec.getBoundingClientRect().top / total)), active = 0;
      p.cards.forEach(function (c, i) {
        if (i === 0) { c.classList.add('is-on'); return; }
        var a = (i - 1) / n, b = i / n, o = Math.max(0, Math.min(1, (t - a) / (b - a)));
        c.style.transform = 'translate3d(0,' + ((1 - o) * 100).toFixed(2) + '%,0)';
        c.classList.toggle('is-on', o > 0.35);
        if (o > 0.5) active = i;
      });
      setActive(p, active, getComputedStyle(p.cards[active]).getPropertyValue('--ac'));
    });
  }
  if (scaled) hpins.forEach(function (p) {   // laptop layout on a phone: swipe the initiative slides sideways
    p.track.addEventListener('scroll', function () {
      var k = Math.round(p.track.scrollLeft / p.track.clientWidth);
      setActive(p, Math.max(0, Math.min(p.n - 1, k)), getComputedStyle(p.track.children[Math.max(0, Math.min(p.n - 1, k))]).getPropertyValue('--ac'));
    }, { passive: true });
  });
  if (hpins.length || vpins.length) {
    var pinTick = false;
    win.addEventListener('scroll', function () { if (!pinTick) { pinTick = true; requestAnimationFrame(function () { updatePins(); pinTick = false; }); } }, { passive: true });
    win.addEventListener('resize', sizePins);
    if (pinMQ.addEventListener) pinMQ.addEventListener('change', sizePins);
    win.addEventListener('load', sizePins);
    sizePins();
  }

  /* ---------- Scroll-drawn step paths (Chapters: start a chapter) ---------- */
  var paths = $$('[data-path]').map(function (el) { return { el: el, steps: $$('[data-step]', el) }; });
  function updatePaths() {
    paths.forEach(function (p) {
      var n = p.steps.length, t = 1;
      if (!reduce) {
        var r = p.el.getBoundingClientRect(), vh = win.innerHeight;
        var span = Math.max(vh * 0.45, r.height * 0.85);        // scroll distance over which the line draws
        t = Math.max(0, Math.min(1, (vh * 0.82 - r.top) / span));
      }
      p.el.style.setProperty('--p', t.toFixed(4));
      p.el.classList.toggle('is-drawing', t > 0.01 && t < 0.99);
      p.steps.forEach(function (s, i) { s.classList.toggle('on', t >= (n > 1 ? i / (n - 1) : 0) - 0.015 && t > 0); });
    });
  }
  if (paths.length) {
    var pathTick = false;
    win.addEventListener('scroll', function () { if (!pathTick) { pathTick = true; requestAnimationFrame(function () { updatePaths(); pathTick = false; }); } }, { passive: true });
    win.addEventListener('resize', updatePaths);
    updatePaths();
  }

  /* ---------- Hero mark: auto-spins 360° always; cursor rotates it only while hovering the logo ---------- */
  (function () {
    var mark = $('[data-heromark]');
    var stage = $('[data-heromark-spin]');
    if (!mark || !stage || reduce) return;
    var host = mark;
    var tRy = 0, tRx = 0, ry = 0, rx = 0, active = false, over = false;
    function loop() {
      ry += (tRy - ry) * 0.08;    // slow, smooth follow
      rx += (tRx - rx) * 0.08;
      host.style.setProperty('--ry', ry.toFixed(2) + 'deg');
      host.style.setProperty('--rx', rx.toFixed(2) + 'deg');
      if (over || Math.abs(tRy - ry) > 0.05 || Math.abs(tRx - rx) > 0.05) requestAnimationFrame(loop);
      else { active = false; host.classList.remove('is-rotating'); }
    }
    function hmStart() { over = true; host.classList.add('is-hover', 'is-rotating'); if (!active) { active = true; loop(); } }
    function hmMove(e) {
      if (!over) return;
      var r = host.getBoundingClientRect();
      var px = (e.clientX - r.left) / r.width - 0.5, py = (e.clientY - r.top) / r.height - 0.5;
      tRy = px * 360;           // moving across the logo turns it a full 360°
      tRx = -py * 40;           // tilt up / down
    }
    function hmEnd() { over = false; host.classList.remove('is-hover'); tRy = 0; tRx = 0; }
    // Pointer events cover mouse hover, touch drag and pen on every device
    host.addEventListener('pointerenter', function (e) { if (e.pointerType === 'mouse') hmStart(); });
    host.addEventListener('pointerdown', hmStart);
    host.addEventListener('pointermove', hmMove);
    host.addEventListener('pointerup', function (e) { if (e.pointerType !== 'mouse') hmEnd(); });
    host.addEventListener('pointercancel', hmEnd);
    host.addEventListener('pointerleave', function (e) { if (e.pointerType === 'mouse') hmEnd(); });
  })();

  /* ---------- Pointer effects (mouse, touch and pen — all devices) ---------- */
  if (!reduce) {
    /* Background grid drifts with the pointer across the whole window */
    var followers = $$('[data-follow]');
    if (followers.length) win.addEventListener('pointermove', function (e) {
      var px = e.clientX / win.innerWidth - 0.5, py = e.clientY / win.innerHeight - 0.5;
      followers.forEach(function (f) { f.style.setProperty('--gx', (px * 18).toFixed(1) + 'px'); f.style.setProperty('--gy', (py * 10).toFixed(1) + 'px'); });
      if (hero) { hero.style.setProperty('--px', px.toFixed(3)); hero.style.setProperty('--py', py.toFixed(3)); }
    }, { passive: true });
    /* 3D tilt cards with a moving spotlight */
    $$('[data-tilt]').forEach(function (c) {
      function tilt(e) {
        var r = c.getBoundingClientRect(), a = (e.clientX - r.left) / r.width - 0.5, s = (e.clientY - r.top) / r.height - 0.5;
        c.style.transition = 'transform .3s cubic-bezier(.25,.46,.45,.94), border-color .3s';
        c.style.transform = 'perspective(800px) rotateY(' + (14 * a).toFixed(2) + 'deg) rotateX(' + (-10 * s).toFixed(2) + 'deg)';
        c.style.setProperty('--sx', ((a + 0.5) * 100).toFixed(1) + '%'); c.style.setProperty('--sy', ((s + 0.5) * 100).toFixed(1) + '%'); c.style.setProperty('--so', '1');
      }
      function untilt() {
        c.style.transition = 'transform .9s cubic-bezier(.34,1.56,.64,1), border-color .3s';
        c.style.transform = 'perspective(800px) rotateY(0) rotateX(0)'; c.style.setProperty('--so', '0');
      }
      c.addEventListener('pointermove', tilt);
      c.addEventListener('pointerleave', untilt);
      c.addEventListener('pointerup', untilt);
      c.addEventListener('pointercancel', untilt);
    });
    /* Cursor-following glow on cards */
    $$('.card, .xcard, .path').forEach(function (card) {
      card.addEventListener('pointermove', function (e) {
        var r = card.getBoundingClientRect();
        card.style.setProperty('--mx', (e.clientX - r.left) + 'px');
        card.style.setProperty('--my', (e.clientY - r.top) + 'px');
      });
    });
    /* Footer wordmark light */
    var word = $('.footer-word');
    if (word) word.addEventListener('pointermove', function (e) {
      var r = word.getBoundingClientRect();
      word.style.setProperty('--fx', (e.clientX - r.left) + 'px');
      word.style.setProperty('--fy', (e.clientY - r.top) + 'px');
    });
    /* Magnetic buttons: follow the pointer, spring back elastically */
    $$('[data-magnetic]').forEach(function (b) {
      function pull(e) {
        var r = b.getBoundingClientRect(), x = e.clientX - r.left - r.width / 2, y = e.clientY - r.top - r.height / 2;
        b.style.transition = 'transform .3s cubic-bezier(.25,.46,.45,.94), background .2s, box-shadow .2s';
        b.style.transform = 'translate(' + (x * 0.35).toFixed(1) + 'px,' + (y * 0.3).toFixed(1) + 'px)';
      }
      function springBack() {
        b.style.transition = 'transform .65s cubic-bezier(.34,1.8,.5,1), background .2s, box-shadow .2s';
        b.style.transform = '';
      }
      b.addEventListener('pointermove', pull);
      b.addEventListener('pointerleave', springBack);
      b.addEventListener('pointerup', springBack);
      b.addEventListener('pointercancel', springBack);
    });
  }

  /* ---------- Event gallery lightbox ---------- */
  var gal = $('#gallery');
  if (gal) {
    var gItems = $$('.gitem', gal), lb = $('#lightbox'), lbImg = $('img', lb), lbCap = $('figcaption', lb), idx = 0, lastFocus = null;
    function show(i) {
      idx = (i + gItems.length) % gItems.length; var it = gItems[idx];
      lbImg.src = it.getAttribute('data-full'); lbImg.alt = it.getAttribute('data-title') || '';
      lbCap.textContent = [it.getAttribute('data-title'), it.getAttribute('data-caption')].filter(Boolean).join(' · ');
    }
    function open(i) { lastFocus = doc.activeElement; show(i); lb.classList.add('open'); doc.body.classList.add('no-scroll'); $('.lb-close', lb).focus(); }
    function close() { lb.classList.remove('open'); doc.body.classList.remove('no-scroll'); if (lastFocus) lastFocus.focus(); }
    gItems.forEach(function (it, i) { it.addEventListener('click', function () { open(i); }); });
    $('.lb-close', lb).addEventListener('click', close);
    $('.lb-prev', lb).addEventListener('click', function () { show(idx - 1); });
    $('.lb-next', lb).addEventListener('click', function () { show(idx + 1); });
    lb.addEventListener('click', function (e) { if (e.target === lb) close(); });
    doc.addEventListener('keydown', function (e) { if (!lb.classList.contains('open')) return; if (e.key === 'Escape') close(); if (e.key === 'ArrowLeft') show(idx - 1); if (e.key === 'ArrowRight') show(idx + 1); });
  }

  /* ---------- Multi-step application wizard ---------- */
  $$('[data-wizard]').forEach(function (form) {
    var panels = $$('.wpanel', form), dots = $$('.wstep', form), bar = $('[data-wbar]', form);
    var total = panels.length, cur = Math.min(Math.max(parseInt(form.getAttribute('data-start'), 10) || 1, 1), total) - 1;

    function roleFilter() {
      var cat = (form.querySelector('[name=category]') || {}).value;
      $$('[data-role]', form).forEach(function (f) {
        var off = f.getAttribute('data-role') !== cat;
        f.classList.toggle('is-off', off);
        $$('input,select,textarea', f).forEach(function (el) {
          el.disabled = off;
          if (el.hasAttribute('data-req')) el.required = !off;
        });
      });
    }
    function paint() {
      panels.forEach(function (p, i) { p.hidden = i !== cur; });
      dots.forEach(function (d, i) { d.classList.toggle('is-active', i === cur); d.classList.toggle('is-done', i < cur); });
      if (bar) bar.style.width = ((cur + 1) / total * 100) + '%';
    }
    function invalidIn(panel) {
      var bad = null;
      $$('input,select,textarea', panel).forEach(function (el) {
        if (bad || el.disabled || el.type === 'hidden') return;
        if (!el.checkValidity()) bad = el;
      });
      return bad;
    }
    function go(to, validate) {
      if (to > cur && validate) {
        var bad = invalidIn(panels[cur]);
        if (bad) { if (bad.reportValidity) bad.reportValidity(); else bad.focus(); return; }
      }
      cur = Math.min(Math.max(to, 0), total - 1);
      paint();
      var top = form.getBoundingClientRect().top + win.pageYOffset - 100;
      win.scrollTo({ top: top, behavior: reduce ? 'auto' : 'smooth' });
      var first = panels[cur].querySelector('input:not([type=hidden]),select,textarea');
      if (first && fine) setTimeout(function () { try { first.focus({ preventScroll: true }); } catch (e) {} }, 300);
    }
    $$('[data-wnext]', form).forEach(function (b) { b.addEventListener('click', function () { go(cur + 1, true); }); });
    $$('[data-wprev]', form).forEach(function (b) { b.addEventListener('click', function () { go(cur - 1, false); }); });
    // Clicking a completed step jumps back to it
    dots.forEach(function (d, i) { d.addEventListener('click', function () { if (i < cur) go(i, false); }); d.style.cursor = 'pointer'; });
    // Enter in a text field advances instead of submitting early
    form.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' && e.target.tagName === 'INPUT' && e.target.type !== 'submit' && cur < total - 1) { e.preventDefault(); go(cur + 1, true); }
    });
    form.addEventListener('submit', function (e) {
      var bad = invalidIn(panels[total - 1]);
      if (bad) { e.preventDefault(); if (cur !== total - 1) go(total - 1, false); if (bad.reportValidity) bad.reportValidity(); else bad.focus(); }
    });
    var catSel = form.querySelector('[name=category]');
    if (catSel) catSel.addEventListener('change', roleFilter);

    /* --- Live character counters --- */
    $$('[data-counter]', form).forEach(function (el) {
      var min = parseInt(el.getAttribute('data-counter'), 10) || 0, out = $('[data-counter-for="' + el.name + '"]', form);
      function upd() {
        if (!out) return; var n = el.value.trim().length;
        out.textContent = n < min ? (min - n) + ' more characters needed' : n + ' characters';
        out.classList.toggle('ok', n >= min);
      }
      el.addEventListener('input', upd); upd();
    });

    /* --- Review step summary --- */
    var reviewBox = $('[data-review]', form);
    var reviewMap = [
      { step: 1, title: 'Who you are', rows: [['Full name', 'full_name'], ['Email', 'email'], ['Phone / WhatsApp', 'phone'], ['City', 'city'], ['Gender', 'gender'], ['Photo', '__photo']] },
      { step: 2, title: 'Education', rows: [['Institution', 'institution'], ['Department', 'department'], ['Student ID', 'student_id'], ['Education level', 'education_level'], ['Year of study', 'year_of_study']] },
      { step: 3, title: 'Skills & interests', rows: [['Areas of interest', '__interests'], ['Skills', 'skills'], ['Experience', 'experience'], ['LinkedIn', 'linkedin']] },
      { step: 4, title: 'Your motivation', rows: [['Why Xenex', 'motivation'], ['Campus plan', 'campus_plan'], ['Hours per week', 'availability'], ['Heard about us via', 'referral_source']] }
    ];
    function reqNames() { return ['full_name', 'email', 'phone', 'city', 'institution', 'education_level', 'motivation', 'campus_plan']; }
    function fieldVal(name) {
      if (name === '__photo') {
        var fi = form.querySelector('[name=photo]'), ex = form.querySelector('[name=photo_existing]');
        return (fi && fi.files && fi.files.length) || ex ? '<img src="' + ((fi && fi.files && fi.files[0]) ? URL.createObjectURL(fi.files[0]) : (ex ? ex.value.replace(/^uploads/, (doc.body.getAttribute('data-base') || '') + '/uploads') : '')) + '" alt=""> Added' : '';
      }
      if (name === '__interests') return $$('[name="interests[]"]:checked', form).map(function (c) { return c.value; }).join(', ');
      var el = form.querySelector('[name="' + name + '"]');
      if (!el) return '';
      if (el.tagName === 'SELECT') return el.value ? el.options[el.selectedIndex].text : '';
      return el.value.trim();
    }
    function buildReview() {
      if (!reviewBox) return;
      var req = reqNames(), html = '';
      reviewMap.forEach(function (g) {
        var rows = '';
        g.rows.forEach(function (r) {
          var cp = g.step === 4 && r[1] === 'campus_plan';
          if (cp) { var f = form.querySelector('[data-role]'); if (f && f.classList.contains('is-off')) return; }
          var v = fieldVal(r[1]), isPhoto = r[1] === '__photo';
          var empty = !v && req.indexOf(r[1]) >= 0;
          rows += '<div class="wrrow' + (isPhoto ? ' wrrow--photo' : '') + '"><dt>' + r[0] + '</dt><dd class="' + (empty ? 'empty' : '') + '">' + (v || (empty ? 'Please complete this' : '—')) + '</dd></div>';
        });
        html += '<div class="wrgroup"><div class="wrgroup__head"><h4>' + g.title + '</h4><button type="button" class="wredit" data-goto="' + g.step + '"><i class="fa-solid fa-pen"></i> Edit</button></div><div class="wrrows">' + rows + '</div></div>';
      });
      reviewBox.innerHTML = html;
      $$('[data-goto]', reviewBox).forEach(function (b) { b.addEventListener('click', function () { go(parseInt(b.getAttribute('data-goto'), 10) - 1, false); }); });
    }
    var _go = go;
    go = function (to, v) { _go(to, v); if (cur === total - 1) buildReview(); };

    /* --- Draft autosave / restore (text fields only; the photo file cannot be saved) --- */
    var DKEY = 'xv_join_draft';
    function draftFields() { return $$('input,select,textarea', form).filter(function (el) { return el.name && el.type !== 'file' && el.type !== 'hidden' && el.name !== 'declaration' && el.name !== 'website_url'; }); }
    function saveDraft() {
      try {
        var data = {};
        draftFields().forEach(function (el) {
          if (el.type === 'checkbox') { if (el.checked) (data[el.name] = data[el.name] || []).push(el.value); }
          else if (el.value) data[el.name] = el.value;
        });
        localStorage.setItem(DKEY, JSON.stringify(data));
      } catch (e) {}
    }
    function clearDraft() { try { localStorage.removeItem(DKEY); } catch (e) {} }
    if ($('.success-box')) clearDraft();   // submitted successfully
    if (form.getAttribute('data-haserrors') !== '1') {
      var raw; try { raw = localStorage.getItem(DKEY); } catch (e) {}
      var nameEl = form.querySelector('[name=full_name]');
      if (raw && nameEl && !nameEl.value) {
        try {
          var data = JSON.parse(raw);
          draftFields().forEach(function (el) {
            var v = data[el.name]; if (v == null) return;
            if (el.type === 'checkbox') el.checked = v.indexOf(el.value) >= 0;
            else el.value = v;
          });
          $$('[data-counter]', form).forEach(function (el) { el.dispatchEvent(new Event('input')); });
          roleFilter();
          var banner = doc.createElement('div'); banner.className = 'wdraft';
          banner.innerHTML = '<i class="fa-solid fa-circle-check"></i><span>We restored your saved progress on this device.</span><button type="button">Start over</button>';
          form.insertBefore(banner, form.firstChild);
          banner.querySelector('button').addEventListener('click', function () { clearDraft(); location.href = location.pathname; });
        } catch (e) {}
      }
    }
    var saveT; form.addEventListener('input', function () { clearTimeout(saveT); saveT = setTimeout(saveDraft, 400); });
    form.addEventListener('change', saveDraft);

    // Photo upload preview
    $$('[data-photo]', form).forEach(function (box) {
      var input = $('[data-photo-input]', box), prev = $('.photo-up__preview', box), txt = $('.photo-up__text b', box);
      input.addEventListener('change', function () {
        var f = input.files && input.files[0]; if (!f) return;
        if (f.size > 5 * 1024 * 1024) { alert('That image is larger than 5 MB. Please choose a smaller one.'); input.value = ''; return; }
        var img = prev.querySelector('img') || doc.createElement('img');
        img.src = URL.createObjectURL(f); prev.appendChild(img);
        box.classList.add('has-photo'); if (txt) txt.textContent = 'Photo added';
        var ex = form.querySelector('[name=photo_existing]'); if (ex) ex.parentNode.removeChild(ex);
        input.required = false;
      });
    });
    roleFilter(); paint();
  });

  /* ---------- Forms: loading state ---------- */
  $$('form[data-loading]').forEach(function (f) {
    f.addEventListener('submit', function () {
      var b = $('button[type=submit]', f); if (b && f.checkValidity()) { b.classList.add('is-loading'); b.setAttribute('disabled', 'disabled'); var s = $('span', b); if (s) s.textContent = 'Sending…'; }
    });
  });

  /* ---------- Smooth in-page anchors ---------- */
  $$('a[href^="#"]').forEach(function (a) {
    a.addEventListener('click', function (e) {
      var id = a.getAttribute('href'); if (id.length < 2) return; var t; try { t = $(id); } catch (err) { return; } if (!t) return;
      e.preventDefault(); t.scrollIntoView({ behavior: reduce ? 'auto' : 'smooth', block: 'start' }); history.pushState(null, '', id);
    });
  });

  /* ---------- Partner logo carousel: auto-rotates through slides (sponsor-slider style) ---------- */
  $$('[data-plogos]').forEach(function (root) {
    var track = $('[data-plogos-track]', root);
    if (!track) return;
    var slides = $$('.plogos__slide', track);
    var n = slides.length;
    if (n < 2) return;
    // Clone the full set once so the rotation loops seamlessly
    slides.forEach(function (s) { track.appendChild(s.cloneNode(true)); });
    var i = 0, timer = null;
    function stepWidth() { return slides[0].getBoundingClientRect().width; }
    function move(animate) {
      track.style.transition = animate ? 'transform .7s cubic-bezier(.4,0,.2,1)' : 'none';
      track.style.transform = 'translate3d(' + (-i * stepWidth()) + 'px,0,0)';
    }
    function advance() { i++; move(true); }
    track.addEventListener('transitionend', function () {
      if (i >= n) { i = 0; move(false); }   // jump back invisibly after a full cycle
    });
    function start() { if (!reduce && !timer) timer = setInterval(advance, 2600); }
    function stop() { if (timer) { clearInterval(timer); timer = null; } }
    root.addEventListener('mouseenter', stop);
    root.addEventListener('mouseleave', start);
    var rz; win.addEventListener('resize', function () { clearTimeout(rz); rz = setTimeout(function () { move(false); }, 150); });
    move(false);
    start();
  });
})();
