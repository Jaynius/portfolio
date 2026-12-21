/* ==========================================================================
   BRA-84 v3 — Jarvis cockpit interaction
   Dials ARE navigation: in-place deck panels, no modals, no page changes.
   Map nodes open a floating glass tooltip IN PLACE. Zero external calls.
   ========================================================================== */
(() => {
  "use strict";
  document.documentElement.classList.add("js");

  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const RM = matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ---------- boot -------------------------------------------------------- */
  const boot = $("#boot");
  const killBoot = () => {
    if (!boot || boot.dataset.done) return;
    boot.dataset.done = "1";
    boot.classList.add("is-done");
    setTimeout(() => boot.remove(), 500);
  };
  if (RM) killBoot();
  else {
    addEventListener("keydown", killBoot, { once: true });
    addEventListener("pointerdown", killBoot, { once: true });
    setTimeout(killBoot, 1400);
  }

  /* ---------- EAT clock ------------------------------------------------------ */
  const tEl = $("#clock-time");
  const dEl = $("#clock-date");
  let tFmt, dFmt;
  try {
    tFmt = new Intl.DateTimeFormat("en-GB", { timeZone: "Africa/Nairobi", hour12: false, hour: "2-digit", minute: "2-digit", second: "2-digit" });
    dFmt = new Intl.DateTimeFormat("en-GB", { timeZone: "Africa/Nairobi", weekday: "short", day: "2-digit", month: "short", year: "numeric" });
  } catch { tFmt = null; }
  const tickClock = () => {
    const now = new Date();
    if (tEl && tFmt) tEl.textContent = tFmt.format(now);
    if (dEl && dFmt) dEl.textContent = dFmt.format(now).toUpperCase() + " \u00b7 EAT";
  };
  tickClock();
  setInterval(tickClock, 1000);

  /* ---------- deck (in-place panels) ---------------------------------------- */
  const AREAS = ["about", "skills", "experience", "education", "projects", "companies", "github", "contact"];
  const deckPanels = $$(".deck-panel");
  const dials = $$(".dial");
  const deckTitle = $("#deck-title");
  const deckIdx = $("#deck-idx");
  const deckState = $("#deck-state");
const deckStandby = $("#deck-standby");
const showStandby = on => { if (deckStandby) deckStandby.classList.toggle("is-on", on); };
  let openArea = null;

  const NAMES = { about: "OPERATOR", skills: "SKILLS", experience: "EXPERIENCE", education: "EDUCATION", projects: "PROJECTS", companies: "COMPANIES", github: "GITHUB", contact: "CONTACT" };

  function dialOf(area) { return dials.find(d => d.dataset.area === area); }
  function panelOf(area) { return deckPanels.find(p => p.dataset.area === area); }

  function closeTip(restoreFocus = true) {
    const tip = $("#map-tip");
    if (tip && !tip.hidden) {
      tip.hidden = true;
      const active = $(".node.is-active");
      if (active) active.setAttribute("aria-expanded", "false");
      if (restoreFocus && active) active.focus({ preventScroll: true });
    }
  }

  function closeDeck(focusDial) {
    deckPanels.forEach(p => p.classList.remove("is-active"));
    dials.forEach(d => d.setAttribute("aria-expanded", "false"));
    openArea = null;
    if (deckTitle) deckTitle.textContent = "CONSOLE";
    if (deckIdx) deckIdx.textContent = "--";
    if (deckState) { deckState.textContent = "STANDBY"; deckState.style.color = ""; }
    showStandby(true);
    if (focusDial && focusDial.focus) focusDial.focus({ preventScroll: true });
  }

  function setArea(area, opts = {}) {
    const { select = null, toggle = true } = opts;
    const dial = dialOf(area);
    const panel = panelOf(area);
    if (!dial || !panel) return;
    /* v6 single-active: the same dial toggles only while ITS popup is open
       (and not mid-close). If the popup was already closed (Esc / click-outside)
       but the deck is still lit — or is still closing — pressing the control
       again RE-OPENS the popup near it. */
    if (toggle && popupOpen && !holo.classList.contains("is-closing") && popupArea === area) { closePopup(); closeDeck(dial); return; }
    closeTip(false);
    deckPanels.forEach(p => p.classList.remove("is-active"));
    dials.forEach(d => d.setAttribute("aria-expanded", "false"));
    panel.classList.add("is-active");
    dial.setAttribute("aria-expanded", "true");
    openArea = area;
    showStandby(false);
    const i = AREAS.indexOf(area) + 1;
    if (deckTitle) deckTitle.textContent = NAMES[area];
    if (deckIdx) deckIdx.textContent = String(i).padStart(2, "0");
    if (deckState) { deckState.textContent = "ACTIVE"; }
    panel.scrollTo({ top: 0, behavior: RM ? "auto" : "smooth" });
    if (select) {
      $$(".is-focus").forEach(x => x.classList.remove("is-focus"));
      const el = document.getElementById(select);
      if (el) el.classList.add("is-focus");
    } else {
      $$(".is-focus").forEach(x => x.classList.remove("is-focus"));
    }
    const opened = openPopup(area, (opts && opts.invoker) || dial, select);
    if (!opened && opts.focus !== false) {
      // popup unavailable (edge case): fall back to focusing the deck panel
      panel.setAttribute("tabindex", "-1");
      panel.focus({ preventScroll: true });
    }
  }

  dials.forEach(d => d.addEventListener("click", () => setArea(d.dataset.area)));
  const deckClose = $$(".deck__close")[0];
  if (deckClose) deckClose.addEventListener("click", () => closeDeck(dialOf(openArea)));
  $$(".panel__more[data-area]").forEach(b => b.addEventListener("click", () => setArea(b.dataset.area, { invoker: b })));
  $$(".kpi[data-area]").forEach(b => b.addEventListener("click", () => setArea(b.dataset.area, { invoker: b })));
  // deck standby system list: each row opens its area in place
  $$("#deck-standby .ds__sys").forEach(b => b.addEventListener("click", () => setArea(b.dataset.area, { invoker: b })));
  // standby session clock mirrors the live session-local uptime (no second source)
  const dsUp = $("#ds-up");
  if (dsUp) {
    const tickDsUp = () => {
      const src = $("#v-up");
      if (src) dsUp.textContent = src.textContent;
    };
    tickDsUp();
    setInterval(tickDsUp, 1000);
  }
  $$(".meter").forEach(b => b.addEventListener("click", () => setArea("skills", { invoker: b })));
  $$(".feed-row").forEach(b => b.addEventListener("click", () => setArea("github", { invoker: b })));
  $$(".tl-row").forEach(b => b.addEventListener("click", () => {
    const kind = b.dataset.kind;
    const idx = b.dataset.idx;
    setArea(kind, { select: kind === "exp" ? `ex-${idx}` : `edu-${idx}`, invoker: b });
  }));
  $$(".sk-gauge").forEach(b => b.addEventListener("click", () => setArea("skills", { invoker: b })));
  $$(".pj-card").forEach(b => b.addEventListener("click", () => setArea("projects", { select: `pj-${b.dataset.proj}`, focus: false, invoker: b })));
  $$(".co-card").forEach(b => b.addEventListener("click", () => setArea("companies", { select: `co-${b.dataset.co}`, focus: false, invoker: b })));

  /* ---------- timeline full record ------------------------------------------- */
  const tlToggle = $("#tl-full-toggle");
  const tlFull = $("#tl-full");
  if (tlToggle && tlFull) {
    tlToggle.addEventListener("click", () => {
      const open = tlToggle.getAttribute("aria-expanded") === "true";
      tlToggle.setAttribute("aria-expanded", String(!open));
      tlFull.hidden = open;
      tlToggle.textContent = open ? "FULL RECORD \u2195" : "COLLAPSE \u2195";
    });
  }

  /* ---------- map tooltip (in place) ------------------------------------------- */
  const mapEl = $(".map");
  const mapBody = $("#map-body");
  const tip = $("#map-tip");
  const tipBody = $("#map-tip-body");
  const tipX = $("#map-tip-x");
  let tipNode = null;

  function el(tag, cls, text) {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }

  function tipContent(node) {
    const n = node.dataset.node;
    const tip2 = tipBody;
    tip2.textContent = "";
    if (n === "core") {
      const about = panelOf("about");
      tip2.append(el("span", "map__tip-k", "OPERATOR CORE"));
      tip2.append(el("span", "map__tip-n", about ? $(".dp__name", about)?.textContent || "Bramwel Juma Barasa" : "Bramwel Juma Barasa"));
      const role = about ? $(".dp__role", about)?.textContent : "";
      if (role) tip2.append(el("span", "map__tip-l", role));
      const tag = about ? $(".dp__tag", about)?.textContent : "";
      if (tag) tip2.append(el("span", "map__tip-l", tag));
      addRecordBtn(tip2, "about", "OPEN RECORD");
    } else {
      const coCard = document.getElementById(`co-${n}`);
      const pjCard = document.getElementById(`pj-${n}`);
      if (coCard) {
        tip2.append(el("span", "map__tip-k", "AUTONOMOUS COMPANY"));
        tip2.append(el("span", "map__tip-n", $(".co-card__name", coCard)?.textContent || ""));
        const badges = $$(".co-card__badges .chip", coCard).map(c => c.textContent).join(" \u00b7 ");
        if (badges) tip2.append(el("span", "map__tip-l", badges));
        const line = $(".co-card__line", coCard)?.textContent;
        if (line) tip2.append(el("span", "map__tip-l", line));
        const stack = $$(".co-card__stack .chip", coCard);
        if (stack.length) {
          const wrap = el("span", "chips map__tip-chips");
          stack.slice(0, 5).forEach(s => wrap.append(el("span", "chip", s.textContent)));
          tip2.append(wrap);
        }
        const agents = $(".co-card__agents", coCard)?.textContent;
        if (agents) tip2.append(el("span", "map__tip-l", agents));
        addRecordBtn(tip2, "companies", `co-${n}`, "OPEN RECORD");
      } else if (pjCard) {
        tip2.append(el("span", "map__tip-k", "PROJECT \u00b7 " + ($(".pj-card__no", pjCard)?.textContent || "")));
        tip2.append(el("span", "map__tip-n", $(".pj-card__name", pjCard)?.textContent || ""));
        const badges = $$(".pj-card__head .chip--badge", pjCard).map(c => c.textContent).join(" \u00b7 ");
        if (badges) tip2.append(el("span", "map__tip-l", badges));
        const line = $(".pj-card__line", pjCard)?.textContent;
        if (line) tip2.append(el("span", "map__tip-l", line));
        const chips = $$(".pj-card .chips .chip", pjCard);
        if (chips.length) {
          const wrap = el("span", "chips map__tip-chips");
          chips.slice(0, 5).forEach(s => wrap.append(el("span", "chip", s.textContent)));
          tip2.append(wrap);
        }
        const links = $$(".pj-card__links a", pjCard).map(a => a.textContent.replace(/\s*\u2197\s*$/, ""));
        if (links.length) tip2.append(el("span", "map__tip-l", links.join(" \u00b7 ")));
        addRecordBtn(tip2, "projects", `pj-${n}`, "OPEN RECORD");
      }
    }
  }

  function addRecordBtn(tip2, area, select, label = "OPEN RECORD \u2192") {
    const b = el("button", "map__tip-btn", label);
    b.type = "button";
    b.addEventListener("click", () => {
      const node = tipNode;
      closeTip(false);
      setArea(area, select ? { select } : {});
      if (node) node.focus({ preventScroll: true });
    });
    tip2.append(b);
  }

  function showTip(node) {
    if (!mapBody || !tip || !tipBody) return;
    tipNode = node;
    tipContent(node);
    $$(".node").forEach(x => x.classList.toggle("is-active", x === node));
    $$(".dock-n").forEach(x => x.classList.toggle("is-active", x.dataset.node === node.dataset.node));
    node.setAttribute("aria-expanded", "true");
    tip.hidden = false;
    const br = mapBody.getBoundingClientRect();
    const nr = node.getBoundingClientRect();
    const nx = nr.left + nr.width / 2 - br.left;
    const ny = nr.top + nr.height / 2 - br.top;
    const tw = tip.offsetWidth;
    const th = tip.offsetHeight;
    let x = nx + 36;
    let y = ny - th / 2;
    if (x + tw > br.width - 8) x = nx - 36 - tw;
    x = Math.max(8, Math.min(x, br.width - tw - 8));
    y = Math.max(8, Math.min(y, br.height - th - 8));
    tip.style.left = x + "px";
    tip.style.top = y + "px";
    if (tipX) tipX.focus({ preventScroll: true });
  }

  function selectNode(node) {
    if (!node) return;
    if (tipNode === node && tip && !tip.hidden) { closeTip(); return; }
    showTip(node);
  }

  $$(".node").forEach(n => n.addEventListener("click", () => selectNode(n)));
  $$(".dock-n").forEach(n => n.addEventListener("click", () => selectNode($(`.node[data-node="${n.dataset.node}"]`))));
  if (tipX) tipX.addEventListener("click", () => closeTip());
  mapBody?.addEventListener("click", e => { if (e.target === mapBody || e.target === $(".map__routes")) closeTip(); });
  addEventListener("resize", () => closeTip(false));

  /* ---------- map utility toggles ------------------------------------------------- */
  [["#mp-labels", "is-labels-off"], ["#mp-routes", "is-routes-off"], ["#mp-pulse", "is-pulse-off"]].forEach(([id, cls]) => {
    const b = $(id);
    if (!b || !mapEl) return;
    b.addEventListener("click", () => {
      const wasOn = b.getAttribute("aria-pressed") === "true";
      b.setAttribute("aria-pressed", String(!wasOn));
      mapEl.classList.toggle(cls, wasOn);
    });
  });

  /* ---------- command search (functional in-place filter) -------------------------- */
  const cmd = $("#cmd");
  const cmdCount = $("#cmd-count");
  const FILTER_SEL = ".node,.tl-row,.pj-card,.co-card,.ex-entry,.edu-cred,.sk-cat,.gh-repo,.feed-row,.meter,.kpi";
  function applyFilter() {
    if (!cmd) return;
    const q = cmd.value.trim().toLowerCase();
    let hits = 0;
    for (const t of $$(FILTER_SEL)) {
      const hay = (t.textContent + " " + (t.getAttribute("aria-label") || "")).toLowerCase();
      const hit = !q || hay.includes(q);
      t.classList.toggle("is-dim", !hit);
      if (hit) hits++;
    }
    if (cmdCount) {
      cmdCount.textContent = q ? hits + " HITS" : "";
      cmdCount.classList.toggle("is-on", !!q);
    }
  }
  cmd?.addEventListener("input", applyFilter);
  cmd?.addEventListener("keydown", e => {
    if (e.key === "Escape") {
      e.stopPropagation();
      cmd.value = "";
      applyFilter();
    }
  });

  /* ---------- contact form (mailto handoff, self-contained) ----------------------- */
  const form = $(".ct__form");
  const status = $(".ct__status");
  form?.addEventListener("submit", e => {
    e.preventDefault();
    const name = ($("#cf-name")?.value || "").trim();
    const email = ($("#cf-email")?.value || "").trim();
    const msg = ($("#cf-msg")?.value || "").trim();
    if (!name || !email || !msg) { if (status) status.textContent = "ALL FIELDS REQUIRED"; return; }
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) { if (status) status.textContent = "VALIDATE EMAIL ADDRESS"; return; }
    const to = "bramweljumab@gmail.com";
    const href = `mailto:${to}?subject=${encodeURIComponent("Portfolio contact: " + name)}&body=${encodeURIComponent(msg + "\n\nReply to: " + email)}`;
    location.href = href;
    if (status) status.textContent = "DRAFT QUEUED VIA MAIL CLIENT \u00b7 " + name.toUpperCase();
  });

  /* ---------- v5 holographic popup (centered modal — primary reveal) -------------- */
  const holo = $("#holo"), holoBox = $("#holo-box"), holoTag = $("#holo-tag"),
    holoTitle = $("#holo-title"), holoCode = $("#holo-code"), holoX = $("#holo-x"),
    holoBody = $("#holo-body");
  const HOLO_TTL = { about: "OPERATOR PROFILE", skills: "SKILL MATRIX", experience: "EXPERIENCE LOG", education: "EDUCATION + CERTS", projects: "PROJECT REGISTER", companies: "AUTONOMOUS COMPANIES", github: "GITHUB ACTIVITY", contact: "OPEN CHANNEL" };
  const HOLO_TAG = { about: "IDENT", skills: "MATRIX", experience: "LOG", education: "EDU", projects: "REG", companies: "ORG", github: "GIT", contact: "LINK" };
  const HOLO_CODE = { about: "SYS.01", skills: "SYS.02", experience: "SYS.03", education: "SYS.04", projects: "SYS.05", companies: "SYS.06", github: "SYS.07", contact: "SYS.08" };
  let popupOpen = false, popupArea = null, popupInvoker = null, popupBusy = false;

  function holoFocusables() {
    if (!holoBox) return [];
    return [...holoBox.querySelectorAll('a[href],button:not([disabled]),input,select,textarea,[tabindex]:not([tabindex="-1"])')]
      .filter(x => !x.hidden && (x.offsetParent !== null || x === document.activeElement));
  }

  function scrambleTo(node, finalText) {
    if (!node) return;
    if (RM) { node.textContent = finalText; return; }
    const CH = "ABCDEFGHKMNPQRSTVWXYZ0123456789#/<>+=*";
    const t0 = performance.now(), dur = 280;
    function frame(now) {
      const p = Math.min(1, (now - t0) / dur);
      const reveal = Math.floor(p * finalText.length);
      let out = "";
      for (let i = 0; i < finalText.length; i++) {
        out += (i < reveal || finalText[i] === " ") ? finalText[i] : CH[(Math.random() * CH.length) | 0];
      }
      node.textContent = out;
      if (p < 1) requestAnimationFrame(frame); else node.textContent = finalText;
    }
    requestAnimationFrame(frame);
  }

  function openPopup(area, invoker, select) {
    if (!holo || !holoBox || !holoBody) return false;
    const wasSwap = popupOpen || holo.classList.contains("is-closing");
    if (wasSwap) closePopup({ instant: true, restore: false });   // v6 single-active: swap
    if (popupBusy) return true;
    popupArea = area;
    popupInvoker = invoker || document.activeElement;
    holoTag.textContent = HOLO_TAG[area] || "SYSTEM";
    holoCode.textContent = HOLO_CODE[area] || "";
    scrambleTo(holoTitle, HOLO_TTL[area] || area.toUpperCase());
    for (const p of holoBody.querySelectorAll(".holo-panel")) {
      const on = p.dataset.area === area;
      p.hidden = !on;
      p.classList.remove("is-live");
    }
    const live = holoBody.querySelector('.holo-panel[data-area="' + area + '"]');
    if (live) { void live.offsetWidth; live.classList.add("is-live"); }
    holo.hidden = false;
    /* --- v6 ANCHORED placement: the box opens adjacent to the invoking
          control (dial, KPI tile, card, …). Right/left/below/above is chosen
          by available space, then clamped/flipped so the box is always fully
          inside the viewport at 1440 AND 375 (edge-clamp fallback when the
          layout is too dense for a clear side). */
    const iw = innerWidth, ih = innerHeight, M = 8, GAP = 10;
    let ar = null;
    try { ar = invoker && invoker.getBoundingClientRect ? invoker.getBoundingClientRect() : null; } catch (_) {}
    if (!ar || (!ar.width && !ar.height)) ar = { left: iw / 2 - 40, top: ih / 2 - 20, width: 80, height: 40, right: iw / 2 + 40, bottom: ih / 2 + 20 };
    holoBox.style.width = Math.max(240, Math.min(760, iw - 24)) + "px";
    holoBox.style.maxHeight = Math.min(Math.round(ih * 0.84), ih - 2 * M) + "px";
    void holoBox.offsetWidth;
    const bw = holoBox.offsetWidth, bh = holoBox.offsetHeight;
    const xC = v => Math.max(M, Math.min(v, iw - bw - M));
    const yC = v => Math.max(M, Math.min(v, ih - bh - M));
    const cy = yC(ar.top + ar.height / 2 - bh / 2);
    const cx = xC(ar.left + ar.width / 2 - bw / 2);
    const order = ar.right <= iw / 2
      ? [["right", ar.right + GAP, cy], ["left", ar.left - GAP - bw, cy], ["below", cx, ar.bottom + GAP], ["above", cx, ar.top - GAP - bh]]
      : [["left", ar.left - GAP - bw, cy], ["right", ar.right + GAP, cy], ["below", cx, ar.bottom + GAP], ["above", cx, ar.top - GAP - bh]];
    let side = "below", bx = cx, by = yC(ar.bottom + GAP), fitted = false;
    for (const [s, x, y] of order) {
      if (x >= M && x + bw <= iw - M && y >= M && y + bh <= ih - M) { side = s; bx = x; by = y; fitted = true; break; }
    }
    if (!fitted) { side = "below"; bx = cx; by = yC(ar.bottom + GAP); }   // edge-clamp fallback (dense mobile)
    holoBox.style.left = Math.round(bx) + "px";
    holoBox.style.top = Math.round(by) + "px";
    holoBox.dataset.side = fitted ? side : side + ":clamped";
    holoBox.style.transformOrigin = { right: "left center", left: "right center", below: "center top", above: "center bottom" }[side];
    void holo.offsetWidth;
    holo.classList.remove("is-closing");
    holo.classList.add("is-open");
    popupOpen = true;
    if (select && live) {
      const t = live.querySelector("#pop-" + CSS.escape(select));
      if (t) {
        t.classList.add("is-focus");
        setTimeout(() => t.scrollIntoView({ block: "nearest", behavior: RM ? "auto" : "smooth" }), 60);
      }
    }
    const focusCtl = () => {
      if (!popupOpen) return;
      if (wasSwap && invoker && invoker.isConnected) invoker.focus({ preventScroll: true });
      else holoX.focus({ preventScroll: true });
    };
    if (RM) focusCtl();
    else requestAnimationFrame(() => requestAnimationFrame(focusCtl));
    return true;
  }

  let closeToken = 0;   // invalidates pending close timers when a close is superseded (swap/re-open)
  function closePopup(opts = {}) {
    if (!popupOpen && !holo.classList.contains("is-closing")) return;
    const { instant = false, restore = true } = opts;
    const focusEl = (restore && !instant) ? popupInvoker : null;
    const token = ++closeToken;
    let timer = null;
    const done = () => {
      if (token !== closeToken) return;   // superseded by a newer close/open
      if (timer) { clearTimeout(timer); timer = null; }
      holo.classList.remove("is-open", "is-closing");
      holo.hidden = true;
      popupOpen = false; popupBusy = false; popupArea = null;
      holoBody.querySelectorAll(".holo-panel").forEach(p => p.classList.remove("is-live"));
      if (focusEl && document.contains(focusEl)) { try { focusEl.focus({ preventScroll: true }); } catch (_) {} }
      popupInvoker = null;
      $$(".is-focus").forEach(x => x.classList.remove("is-focus"));
    };
    if (instant || RM) { done(); return; }
    popupBusy = true;
    holo.classList.remove("is-open");   // drop immediately so swaps/state checks see the close
    holo.classList.add("is-closing");
    holoBox.addEventListener("animationend", function h(e) {
      if (e.animationName === "holo-out") { holoBox.removeEventListener("animationend", h); done(); }
    });
    timer = setTimeout(done, 360);
  }

  holoX?.addEventListener("click", () => closePopup());
  $$("[data-holo-close]").forEach(b => b.addEventListener("click", () => closePopup()));

  /* v6: click OUTSIDE the anchored popup closes it (the cockpit around it
     stays visible + interactive). The invoking control and any other popup
     trigger are let through: their own click handler then either toggles the
     same dial closed or swaps the popup to the new dial (single-active). */
  document.addEventListener("pointerdown", e => {
    if (!popupOpen || !e.target || !e.target.closest) return;
    if (holoBox.contains(e.target)) return;   // inside the popup (form, scrollbar, …)
    if (popupInvoker && (popupInvoker === e.target || popupInvoker.contains(e.target))) return;   // same control: its click toggles
    if (e.target.closest(".dial,.kpi,.panel__more,.ds__sys,.meter,.feed-row,.tl-row,.sk-gauge,.pj-card,.co-card")) return;   // another trigger: its click swaps
    closePopup();
  }, true);

  // contact form inside the popup (ids are pop-prefixed; distinct from the deck copy)
  const popForm = holoBody ? holoBody.querySelector("form.ct__form") : null;
  const popStatus = popForm ? popForm.querySelector(".ct__status") : null;
  popForm?.addEventListener("submit", e => {
    e.preventDefault();
    const name = (popForm.querySelector("[name=name]")?.value || "").trim();
    const email = (popForm.querySelector("[name=email]")?.value || "").trim();
    const msg = (popForm.querySelector("[name=message]")?.value || "").trim();
    if (!name || !email || !msg) { if (popStatus) popStatus.textContent = "ALL FIELDS REQUIRED"; return; }
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) { if (popStatus) popStatus.textContent = "VALIDATE EMAIL ADDRESS"; return; }
    const href = `mailto:bramweljumab@gmail.com?subject=${encodeURIComponent("Portfolio contact: " + name)}&body=${encodeURIComponent(msg + "\n\nReply to: " + email)}`;
    location.href = href;
    if (popStatus) popStatus.textContent = "DRAFT QUEUED VIA MAIL CLIENT \u00b7 " + name.toUpperCase();
  });

  /* ---------- keyboard: Esc + focus trap + hotkeys ------------------------------- */
  const typing = () => {
    const a = document.activeElement;
    return a && (a.tagName === "INPUT" || a.tagName === "TEXTAREA" || a.tagName === "SELECT" || a.isContentEditable);
  };
  addEventListener("keydown", e => {
    if (e.key === "Escape") {
      if (popupOpen) { closePopup(); return; }
      if (document.activeElement === cmd && cmd.value) return; // handled above
      if (tip && !tip.hidden) { closeTip(); return; }
      if (openArea) { const d = dialOf(openArea); closeDeck(d); return; }
      return;
    }
    /* v6: the anchored popup is NON-MODAL (lead ruling, supersedes the v5
       focus-trap clause): Tab may leave the popup into the cockpit. Esc
       still closes it and returns focus to the invoking dial. */
    if (typing() || e.metaKey || e.ctrlKey || e.altKey) return;
    const i = parseInt(e.key, 10);
    if (i >= 1 && i <= AREAS.length) setArea(AREAS[i - 1]);
  });

  /* ---------- keyboard activation: Enter/Space on every control ------------------ */
  // Native <button> Enter activation does not fire for synthetic key events in some
  // headless engines, and role="button" divs (pj-card/co-card) have no native
  // activation at all. Bind explicitly; preventDefault keeps activation exactly once
  // (native keydown default is suppressed where it would double-fire).
  $$("button, [role='button']").forEach(el => {
    if (el.dataset.keybound) return;
    el.dataset.keybound = "1";
    if (el.tagName === "BUTTON") {
      el.addEventListener("keydown", e => {
        if (e.target === el && e.key === "Enter" && !e.repeat) { e.preventDefault(); el.click(); }
      });
    } else {
      el.addEventListener("keydown", e => {
        if (e.target !== el || e.repeat) return;
        if (e.key === "Enter") { e.preventDefault(); el.click(); }
        else if (e.key === " ") e.preventDefault(); // stop page scroll on Space
      });
      el.addEventListener("keyup", e => {
        if (e.target === el && e.key === " " && !e.repeat) { e.preventDefault(); el.click(); }
      });
    }
  });

  /* ---------- default state ---------------------------------------------------------------- */
  if (deckTitle) deckTitle.textContent = "CONSOLE";
  if (deckIdx) deckIdx.textContent = "--";
  if (deckState) deckState.textContent = "STANDBY";
})();
