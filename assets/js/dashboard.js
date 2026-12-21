/* ============================================================
   JARVIS dashboard band — live layer (BRA-76, dashboard spec
   2026-12-20). Static data-backed values are baked into the
   markup by scripts/render_dashboard.py; this module only adds
   the LIVE parts:
     - EAT clock (Kenya, UTC+3 fixed — no DST) + long date line
     - mini calendar for the current EAT month, today highlighted
     - reveal-triggered bar/dial fill animations
     - agent-log typing cadence + prompt caret (motion-gated)
     - offscreen / hidden-tab pausing of ambient motion
   Rules honored:
     - Never invents data; only animates what is in the DOM.
     - prefers-reduced-motion: no animations, no typing cadence;
       everything renders immediately at its final state.
     - All dynamic DOM built with createElement + textContent.
     - Fail-soft: every sub-init is guarded; a failure here must
       never break the rest of main.js boot.
   ============================================================ */

var doc = document;
var rmMQ = window.matchMedia("(prefers-reduced-motion: reduce)");

function qs(sel, root) { return (root || doc).querySelector(sel); }
function qsa(sel, root) {
  return Array.prototype.slice.call((root || doc).querySelectorAll(sel));
}
function reduced() { return rmMQ.matches; }
function pad2(n) { return (n < 10 ? "0" : "") + n; }

var DAYS_LONG = [
  "Sunday", "Monday", "Tuesday", "Wednesday",
  "Thursday", "Friday", "Saturday"
];
var MONTHS_LONG = [
  "January", "February", "March", "April", "May", "June", "July",
  "August", "September", "October", "November", "December"
];
var MONTHS_SHORT = [
  "JAN", "FEB", "MAR", "APR", "MAY", "JUN",
  "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"
];
var DOW = ["S", "M", "T", "W", "T", "F", "S"];

/* EAT is UTC+3 year-round (Kenya has no DST): shift the epoch and
   read the UTC getters. Deterministic, no ICU dependency. */
function eatParts(when) {
  var t = new Date((when || Date.now()) + 3 * 3600 * 1000);
  return {
    Y: t.getUTCFullYear(),
    M: t.getUTCMonth(),
    D: t.getUTCDate(),
    d: t.getUTCDay(),
    h: t.getUTCHours(),
    m: t.getUTCMinutes(),
    s: t.getUTCSeconds()
  };
}

/* ---------------- clock + date + calendar ---------------- */
function initClock() {
  var timeEl = qs("#dash-clock-time");
  var dateEl = qs("#dash-date");
  var calEl = qs("#dash-cal");
  var calFallback = qs("#dash-cal-fallback");
  var calMonth = qs("#dash-cal-month");
  if (!timeEl) return;

  var lastDay = null;

  function renderCalendar(p) {
    if (!calEl) return;
    while (calEl.firstChild) calEl.removeChild(calEl.firstChild);
    DOW.forEach(function (label) {
      var cell = doc.createElement("span");
      cell.className = "dash-cal__dow";
      cell.textContent = label;
      calEl.appendChild(cell);
    });
    var first = new Date(Date.UTC(p.Y, p.M, 1));
    var lead = first.getUTCDay();
    var daysInMonth = new Date(Date.UTC(p.Y, p.M + 1, 0)).getUTCDate();
    for (var i = 0; i < lead; i++) {
      var blank = doc.createElement("span");
      blank.className = "dash-cal__day dash-cal__day--lead";
      calEl.appendChild(blank);
    }
    for (var d = 1; d <= daysInMonth; d++) {
      var cell2 = doc.createElement("span");
      cell2.className = "dash-cal__day" + (d === p.D ? " dash-cal__day--today" : "");
      cell2.textContent = String(d);
      calEl.appendChild(cell2);
    }
    if (calMonth) calMonth.textContent = MONTHS_SHORT[p.M] + " " + p.Y;
    if (calFallback) calFallback.hidden = true;
    calEl.hidden = false;
  }

  function tick() {
    var p = eatParts();
    timeEl.textContent = pad2(p.h) + ":" + pad2(p.m) + ":" + pad2(p.s);
    if (dateEl) {
      dateEl.textContent =
        DAYS_LONG[p.d] + " · " + p.D + " " + MONTHS_LONG[p.M] + " " + p.Y + " · EAT";
    }
    if (lastDay === null || lastDay !== p.Y * 1000 + p.M * 40 + p.D) {
      lastDay = p.Y * 1000 + p.M * 40 + p.D;
      renderCalendar(p);
    }
  }

  tick();
  window.setInterval(tick, 1000);
}

/* ---------------- reveal-triggered fills ---------------- */
function initDashAnim() {
  var dash = qs(".dash");
  if (!dash || reduced()) return;   /* static final state from markup */

  var barFills = qsa(".dash-bar__fill", dash);
  var dialFills = qsa(".dash-dial__fill", dash);
  if (!barFills.length && !dialFills.length) return;

  /* Start state: bars collapsed, dials empty (CSSOM only; the markup
     keeps the final values so no-JS / reduced-motion users see data). */
  barFills.forEach(function (f) { f.style.transform = "scaleX(0)"; });
  dialFills.forEach(function (c) {
    var arr = c.getAttribute("stroke-dasharray") || "0";
    c.setAttribute("data-final-offset", c.getAttribute("stroke-dashoffset") || "0");
    c.setAttribute("stroke-dashoffset", arr.split(" ")[0]);
  });

  function release(panel) {
    qsa(".dash-bar__fill", panel).forEach(function (f, i) {
      window.setTimeout(function () { f.style.transform = "scaleX(1)"; }, 80 + i * 120);
    });
    qsa(".dash-dial__fill", panel).forEach(function (c, i) {
      window.setTimeout(function () {
        c.setAttribute("stroke-dashoffset", c.getAttribute("data-final-offset") || "0");
      }, 150 + i * 200);
    });
  }

  var panels = qsa("[data-dash-panel]", dash);
  if (!("IntersectionObserver" in window)) {
    panels.forEach(release);
    return;
  }
  var io = new IntersectionObserver(function (entries) {
    entries.forEach(function (en) {
      if (en.isIntersecting) {
        release(en.target);
        io.unobserve(en.target);
      }
    });
  }, { threshold: 0.25 });
  panels.forEach(function (p) { io.observe(p); });
}

/* ---------------- agent-log typing cadence ---------------- */
function initTerm() {
  var dash = qs(".dash");
  var term = qs("#dash-term");
  if (!dash || !term) return;
  var items = qsa("li", term);
  if (!items.length || reduced()) return;   /* markup already visible */
  if (!("IntersectionObserver" in window)) return;

  var io = new IntersectionObserver(function (entries) {
    entries.forEach(function (en) {
      if (!en.isIntersecting) return;
      io.disconnect();
      dash.classList.add("dash-type");
      items.forEach(function (li, i) {
        window.setTimeout(function () { li.classList.add("is-typed"); }, 200 + i * 260);
      });
    });
  }, { threshold: 0.3 });
  io.observe(term);
}

/* ---------------- offscreen / hidden-tab pausing ---------------- */
function initDashPause() {
  var dash = qs(".dash");
  if (!dash || reduced()) return;
  function setHidden(on) { dash.classList.toggle("dash-off", on); }
  if ("IntersectionObserver" in window) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) { setHidden(!en.isIntersecting || doc.hidden); });
    }, { threshold: 0 });
    io.observe(dash);
  }
  doc.addEventListener("visibilitychange", function () {
    if (doc.hidden) setHidden(true);
    else if (dash.getBoundingClientRect().top < window.innerHeight) setHidden(false);
  });
}

/* ---------------- entry point ---------------- */
export function initDashboard() {
  var dash = qs(".dash");
  if (!dash) return;
  dash.classList.add("dash-live");
  try { initClock(); } catch (e1) { /* live clock is decorative-critical */ }
  try { initDashAnim(); } catch (e2) { /* fills stay at final state */ }
  try { initTerm(); } catch (e3) { /* log stays fully visible */ }
  try { initDashPause(); } catch (e4) { /* motion runs; acceptable */ }
}
