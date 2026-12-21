/* ==========================================================================
   BRA-84 v2 — Jarvis control centre behaviour.
   ONE persistent screen: dials reveal in-place panels (no modal, no
   navigation). With JS the document never scrolls; panel bodies scroll
   internally. Esc closes a panel and returns focus to its trigger dial.
   Number keys 1-8 toggle area panels (disabled while typing in the form).
   ========================================================================== */
(() => {
  'use strict';
  const $ = (s, c = document) => c.querySelector(s);
  const $$ = (s, c = document) => Array.from(c.querySelectorAll(s));
  const RM = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const mqMobile = window.matchMedia('(max-width: 767px)');
  const isMobile = () => mqMobile.matches;

  document.documentElement.classList.add('js');

  const AREAS = ['about', 'skills', 'experience', 'education', 'projects', 'companies', 'github', 'contact'];
  const KEY_TO_AREA = { 1: 'about', 2: 'skills', 3: 'experience', 4: 'education', 5: 'projects', 6: 'companies', 7: 'github', 8: 'contact' };
  const AREA_NAMES = { about: 'OPERATOR', skills: 'SKILLS', experience: 'EXPERIENCE', education: 'EDUCATION', projects: 'PROJECTS', companies: 'COMPANIES', github: 'GITHUB', contact: 'CONTACT' };

  const open = new Set();
  const openOrder = [];
  let lastOpened = null;

  const slotFor = (a) => document.getElementById(`slot-${a}`);
  const bodyFor = (a) => document.getElementById(`body-${a}`);
  const stageDialFor = (a) => $(`.stage [data-area="${a}"]`);
  const allDialsFor = (a) => $$(`[data-area="${a}"]`);

  function updateScan(area) {
    const el = document.getElementById('scan-label');
    if (!el) return;
    el.textContent = 'SCAN: ' + (area ? AREA_NAMES[area] : 'CORE');
  }

  function setMobileActive(area) {
    $$('.slot').forEach((s) => s.classList.toggle('is-mobile-active', s.dataset.area === area));
  }

  function scrollBodyTo(body, target) {
    const top = target.getBoundingClientRect().top - body.getBoundingClientRect().top + body.scrollTop - 6;
    try { body.scrollTo({ top: Math.max(0, top), behavior: RM ? 'auto' : 'smooth' }); }
    catch (e) { body.scrollTop = Math.max(0, top); }
  }

  function setState(slot, txt) {
    const st = slot && slot.querySelector('.slot__state');
    if (st) st.textContent = txt;
  }

  function applySelect(area, value) {
    if (!value) return;
    if (area === 'companies') {
      $$('.seg[data-co], .co-sel[data-co]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.co === value)));
      $$('.s-co__card').forEach((c) => c.classList.toggle('is-sel', c.dataset.co === value));
      const card = document.getElementById(`co-${value}`);
      const body = bodyFor('companies');
      if (card && body) scrollBodyTo(body, card);
    } else if (area === 'skills') {
      $$('.sk-cat').forEach((c) => c.classList.toggle('is-hl', c.dataset.cat === value));
      const t = document.getElementById(`sk-${value}`);
      const body = bodyFor('skills');
      if (t && body) scrollBodyTo(body, t);
    } else if (area === 'contact') {
      $$('.s-contact__line').forEach((l) => l.classList.toggle('is-hl', l.dataset.channel === value));
      const t = $(`.s-contact__line[data-channel="${value}"]`);
      const body = bodyFor('contact');
      if (t && body) scrollBodyTo(body, t);
    }
  }

  function openArea(area, opts = {}) {
    if (!AREAS.includes(area)) return;
    if (area === 'projects') { openProjects(opts); return; }
    const body = bodyFor(area);
    if (!body) return;
    if (!open.has(area)) {
      open.add(area);
      openOrder.push(area);
    }
    const slot = slotFor(area);
    slot.classList.add('is-open');
    setState(slot, 'ACTIVE');
    allDialsFor(area).forEach((d) => { if (d.hasAttribute('aria-controls')) d.setAttribute('aria-expanded', 'true'); });
    lastOpened = area;
    if (isMobile()) setMobileActive(area);
    updateScan(area);
    if (opts.focus !== false) body.focus({ preventScroll: true });
    if (opts.select != null) applySelect(area, opts.select);
  }

  function closeArea(area, opts = {}) {
    if (!AREAS.includes(area)) return;
    if (area === 'projects') { closeProjects(opts); return; }
    if (!open.has(area)) return;
    open.delete(area);
    const i = openOrder.indexOf(area);
    if (i >= 0) openOrder.splice(i, 1);
    const slot = slotFor(area);
    if (slot) {
      slot.classList.remove('is-open');
      setState(slot, 'STANDBY');
    }
    allDialsFor(area).forEach((d) => { if (d.hasAttribute('aria-controls')) d.setAttribute('aria-expanded', 'false'); });
    if (open.size === 0) updateScan(null);
    if (isMobile()) {
      const stillOpen = openOrder.filter((a) => a !== 'projects');
      if (slot && slot.classList.contains('is-mobile-active')) setMobileActive(stillOpen.length ? stillOpen[stillOpen.length - 1] : 'about');
    }
    if (opts.focus !== false) {
      const dial = stageDialFor(area);
      if (dial) dial.focus({ preventScroll: true });
    }
  }

  function openProjects(opts = {}) {
    const proj = $('.proj');
    if (proj) proj.classList.add('is-open');
    open.add('projects');
    if (!openOrder.includes('projects')) openOrder.push('projects');
    const dial = stageDialFor('projects');
    if (dial) dial.setAttribute('aria-expanded', 'true');
    lastOpened = 'projects';
    updateScan('projects');
    if (opts.select) selectProject(opts.select);
    if (opts.focus !== false) { const d = $('#proj-detail'); if (d) d.focus({ preventScroll: true }); }
  }

  function closeProjects(opts = {}) {
    const proj = $('.proj');
    if (proj) proj.classList.remove('is-open');
    open.delete('projects');
    const i = openOrder.indexOf('projects');
    if (i >= 0) openOrder.splice(i, 1);
    const dial = stageDialFor('projects');
    if (dial) dial.setAttribute('aria-expanded', 'false');
    if (open.size === 0) updateScan(null);
    if (opts.focus !== false) {
      if (dial) dial.focus({ preventScroll: true });
    }
  }

  function toggleArea(area, opts = {}) {
    if (!AREAS.includes(area)) return;
    if (open.has(area)) closeArea(area, opts);
    else openArea(area, opts);
  }

  /* ------------------------------------------------ projects selection */
  let currentProject = null;
  function selectProject(id) {
    const card = document.getElementById(`card-${id}`);
    if (!card) return;
    currentProject = id;
    $$('.proj-bar').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.proj === id)));
    $$('.proj-card').forEach((c) => c.classList.toggle('is-sel', c.dataset.proj === id));
    const body = $('#proj-detail');
    if (body) scrollBodyTo(body, card);
  }

  /* ------------------------------------------------ dial + control wiring */
  $$('[data-area]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const area = btn.dataset.area;
      const co = btn.dataset.co;
      const ch = btn.dataset.channel;
      if (area === 'projects') { toggleArea('projects', { focus: false }); return; }
      if (!open.has(area)) openArea(area, { select: co || null });
      else if (co) applySelect(area, co);
      else if (ch) applySelect(area, ch);
      else closeArea(area);
    });
  });

  $$('[data-close]').forEach((b) => b.addEventListener('click', () => closeArea(b.dataset.close, { focus: true })));

  $$('.sk-gauge').forEach((b) => {
    b.addEventListener('click', () => {
      const cat = b.dataset.cat;
      if (!open.has('skills')) openArea('skills', { select: cat });
      else applySelect('skills', cat);
    });
  });

  $$('.proj-bar').forEach((b) => {
    b.addEventListener('click', () => {
      selectProject(b.dataset.proj);
      if (!open.has('projects')) openProjects({ focus: false });
    });
  });

  /* ------------------------------------------------ keyboard */
  const isTyping = (t) => !!(t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA' || t.tagName === 'SELECT' || t.isContentEditable));

  window.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      if (isTyping(e.target)) { if (e.target && e.target.blur) e.target.blur(); return; }
      const active = document.activeElement;
      const slot = active && active.closest ? active.closest('.slot') : null;
      if (slot) { closeArea(slot.dataset.area); return; }
      const last = openOrder[openOrder.length - 1];
      if (last) closeArea(last);
      return;
    }
    if (isTyping(e.target)) return;
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    const area = KEY_TO_AREA[e.key];
    if (area) toggleArea(area);
  });

  mqMobile.addEventListener
    ? mqMobile.addEventListener('change', () => setMobileActive(openOrder[openOrder.length - 1] && openOrder[openOrder.length - 1] !== 'projects' ? openOrder[openOrder.length - 1] : 'about'))
    : mqMobile.addListener(() => setMobileActive('about'));

  /* ------------------------------------------------ clock (EAT, real time) */
  const tzMs = 3 * 3600 * 1000;
  const DAYS = ['SUN', 'MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT'];
  const MONTHS = ['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'];
  const p2 = (n) => String(n).padStart(2, '0');
  const timeEl = document.getElementById('clock-time');
  const dateEl = document.getElementById('clock-date');
  function tick() {
    const now = new Date(Date.now() + tzMs);
    if (timeEl) timeEl.textContent = `${p2(now.getUTCHours())}:${p2(now.getUTCMinutes())}:${p2(now.getUTCSeconds())}`;
    if (dateEl) dateEl.textContent = `${DAYS[now.getUTCDay()]} ${p2(now.getUTCDate())} ${MONTHS[now.getUTCMonth()]} ${now.getUTCFullYear()} EAT`;
  }
  tick();
  setInterval(tick, 1000);

  /* ------------------------------------------------ SCAN sweep (real-data attention cycle) */
  const swScan = $('#sw-scan');
  let scanOn = !RM;
  let scanIdx = 0;
  let scanTimer = null;
  function scanStep() {
    const chips = $$('.tele__chip');
    chips.forEach((c, i) => c.classList.toggle('is-scan', scanOn && i === scanIdx));
    scanIdx = (scanIdx + 1) % Math.max(1, chips.length);
  }
  function setScan(on) {
    scanOn = on;
    if (swScan) swScan.setAttribute('aria-pressed', String(on));
    if (scanTimer) { clearInterval(scanTimer); scanTimer = null; }
    if (on) { scanTimer = setInterval(scanStep, 1200); scanStep(); }
    else { $$('.tele__chip').forEach((c) => c.classList.remove('is-scan')); }
  }
  if (swScan) swScan.addEventListener('click', () => setScan(!scanOn));
  setScan(scanOn);

  /* ------------------------------------------------ GRID switch */
  const swGrid = $('#sw-grid');
  if (swGrid) {
    swGrid.addEventListener('click', () => {
      const off = swGrid.getAttribute('aria-pressed') === 'true';
      swGrid.setAttribute('aria-pressed', String(!off));
      const root = $('#onscreen');
      if (root) root.classList.toggle('onscreen--grid-off', !off);
    });
  }

  /* ------------------------------------------------ contact form (mailto handoff) */
  const form = $('.s-contact__form');
  if (form) {
    form.addEventListener('submit', (e) => {
      e.preventDefault();
      const name = ($('#cf-name') || {}).value;
      const email = ($('#cf-email') || {}).value;
      const msg = ($('#cf-msg') || {}).value;
      const status = $('.s-contact__status');
      if (!name || !name.trim() || !email || !email.trim() || !msg || !msg.trim()) {
        if (status) { status.style.color = 'var(--amber)'; status.textContent = 'INCOMPLETE TRANSMISSION — NAME, EMAIL AND MESSAGE REQUIRED'; }
        return;
      }
      const mailLine = $('.s-contact__line[data-channel="mail"]');
      const to = mailLine ? mailLine.getAttribute('href').replace(/^mailto:/, '') : 'bramwel@bramwel.ai';
      const body = `From: ${name.trim()} <${email.trim()}>\n\n${msg.trim()}`;
      window.location.href = `mailto:${to}?subject=${encodeURIComponent('Contact via Jarvis control centre')}&body=${encodeURIComponent(body)}`;
      if (status) { status.style.color = 'var(--ok)'; status.textContent = 'OPENING MAIL CLIENT — TRANSMISSION HANDOFF COMPLETE'; }
    });
  }

  /* ------------------------------------------------ boot (skippable, < 2.5s) */
  const boot = document.getElementById('boot');
  function killBoot() { if (boot && boot.isConnected) boot.remove(); }
  if (RM) { killBoot(); }
  else if (boot) {
    const t = setTimeout(killBoot, 2000);
    boot.addEventListener('click', () => { clearTimeout(t); killBoot(); });
    window.addEventListener('keydown', () => { clearTimeout(t); killBoot(); }, { once: true });
  }

  /* ------------------------------------------------ initial state */
  setMobileActive('about');
  const firstBar = $('.proj-bar');
  if (firstBar) selectProject(firstBar.dataset.proj);
})();
