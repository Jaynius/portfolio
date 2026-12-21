/* ============================================================
   Bramwel portfolio — main.js
   Vanilla JS (ES module), no dependencies. Security notes:
   - All dynamic DOM built with createElement + textContent (no
     innerHTML with data) to prevent XSS.
   - GitHub data: static build-time snapshot loaded by
     data/github.js (see that file for the data contract).
     No tokens, no third-party runtime requests.
   - Respects prefers-reduced-motion everywhere.
   ============================================================ */
import { initGithubSection } from "../../data/github.js";
import { initJarvis, initJarvisData } from "./jarvis.js";
import { initCyberpunk } from "./cyberpunk.js";
import { initDashboard } from "./dashboard.js";

(function () {
  "use strict";

  var doc = document;
  var reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

  doc.documentElement.classList.add("js");

  function qs(sel, root) { return (root || doc).querySelector(sel); }
  function qsa(sel, root) { return Array.prototype.slice.call((root || doc).querySelectorAll(sel)); }

  /* ---------------- Nav: mobile toggle ---------------- */
  function initNav() {
    var toggle = qs(".nav__toggle");
    var links = qs("#nav-links");
    if (!toggle || !links) return;
    toggle.addEventListener("click", function () {
      var open = links.hasAttribute("hidden");
      if (open) {
        links.removeAttribute("hidden");
        toggle.setAttribute("aria-expanded", "true");
        var first = qs("a", links);
        if (first) first.focus();
      } else {
        links.setAttribute("hidden", "");
        toggle.setAttribute("aria-expanded", "false");
        toggle.focus();
      }
    });
    doc.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && !links.hasAttribute("hidden")) {
        links.setAttribute("hidden", "");
        toggle.setAttribute("aria-expanded", "false");
        toggle.focus();
      }
    });
    links.addEventListener("click", function (e) {
      if (e.target.closest("a")) {
        links.setAttribute("hidden", "");
        toggle.setAttribute("aria-expanded", "false");
      }
    });
  }

  /* ---------------- Scrollspy ---------------- */
  function initScrollspy() {
    var navLinks = qsa('.nav__link[href^="#"]');
    var map = {};
    navLinks.forEach(function (a) { map[a.getAttribute("href").slice(1)] = a; });
    var sections = Object.keys(map).map(function (id) { return doc.getElementById(id); }).filter(Boolean);
    if (!sections.length) return;

    var current = null;
    function setCurrent(id) {
      if (current === id) return;
      current = id;
      navLinks.forEach(function (a) { a.removeAttribute("aria-current"); });
      if (map[id]) map[id].setAttribute("aria-current", "true");
    }

    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (en.isIntersecting) setCurrent(en.target.id);
      });
    }, { rootMargin: "-35% 0px -55% 0px", threshold: 0 });
    sections.forEach(function (s) { io.observe(s); });
  }

  /* ---------------- Reveal on scroll ---------------- */
  function initReveal() {
    var items = qsa(".reveal");
    if (reducedMotion.matches) {
      items.forEach(function (el) { el.classList.add("is-visible"); });
      return;
    }
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (en.isIntersecting) {
          en.target.classList.add("is-visible");
          io.unobserve(en.target);
        }
      });
    }, { threshold: 0.12, rootMargin: "0px 0px -40px 0px" });
    items.forEach(function (el) { io.observe(el); });
  }

  /* ---------------- Progress bar + to-top + parallax ---------------- */
  function initScrollFx() {
    var bar = qs(".progress-bar");
    var toTop = qs(".to-top");
    var viz = qs(".hero__viz");
    var ticking = false;

    function frame() {
      ticking = false;
      var st = window.scrollY || doc.documentElement.scrollTop;
      var max = doc.documentElement.scrollHeight - window.innerHeight;
      if (bar) bar.style.transform = "scaleX(" + (max > 0 ? Math.min(1, st / max) : 0) + ")";
      if (toTop) toTop.setAttribute("data-show", st > 640 ? "1" : "0");
      if (viz && !reducedMotion.matches && st < window.innerHeight * 1.2) {
        viz.style.transform = "translateY(" + st * 0.12 + "px)";
      }
    }
    window.addEventListener("scroll", function () {
      if (!ticking) { ticking = true; window.requestAnimationFrame(frame); }
    }, { passive: true });
    frame();

    if (toTop) {
      toTop.addEventListener("click", function () {
        window.scrollTo({ top: 0, behavior: reducedMotion.matches ? "auto" : "smooth" });
      });
    }
  }

  /* ---------------- Animated counters ---------------- */
  function animateCount(el, target, suffix) {
    var dur = 1200;
    if (reducedMotion.matches) {
      el.textContent = String(target);
      return;
    }
    var start = null;
    function step(ts) {
      if (!start) start = ts;
      var p = Math.min(1, (ts - start) / dur);
      var eased = 1 - Math.pow(1 - p, 3);
      el.textContent = String(Math.round(target * eased));
      if (p < 1) window.requestAnimationFrame(step);
    }
    window.requestAnimationFrame(step);
  }

  function initCounters() {
    var counters = qsa("[data-count]");
    if (!counters.length) return;
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (!en.isIntersecting) return;
        var el = en.target;
        io.unobserve(el);
        animateCount(el, parseInt(el.getAttribute("data-count"), 10) || 0);
      });
    }, { threshold: 0.4 });
    counters.forEach(function (c) { io.observe(c); });
  }

  /* ---------------- Skills radial matrix ---------------- */
  function initSkillMatrix() {
    var matrix = qs(".matrix");
    if (!matrix) return;
    var chips = qsa(".matrix__chip", matrix);
    if (!chips.length) return;

    // Ring geometry: 6 daily drivers (inner), 8 build-with (middle),
    // 8 ai/quant/payments/exploring (outer). Radii/offsets are a searched
    // zero-collision configuration for the 720px matrix at 44px-tall chips
    // (fixes the overlapping labels flagged in the CEO review).
    var rings = { lang: { r: 24.01, offset: -84.75 }, fw: { r: 35.43, offset: -91.99 }, plat: { r: 46.26, offset: -68.33 } };

    // Size the decorative orbit rings from markup data attributes
    qsa(".matrix__ring", matrix).forEach(function (ring, i) {
      var order = ["lang", "fw", "plat"][i];
      var size = (rings[order] ? rings[order].r * 2 : 50) + "%";
      ring.style.width = size;
      ring.style.height = size;
    });

    var groups = { lang: [], fw: [], plat: [] };
    chips.forEach(function (chip) {
      var g = chip.getAttribute("data-ring") || "plat";
      (groups[g] || groups.plat).push(chip);
    });

    Object.keys(groups).forEach(function (key) {
      var list = groups[key];
      var cfg = rings[key];
      var n = list.length;
      list.forEach(function (chip, i) {
        var angle = (cfg.offset + (360 / n) * i) * (Math.PI / 180);
        var x = 50 + cfg.r * Math.cos(angle);
        var y = 50 + cfg.r * Math.sin(angle);
        chip.style.left = x + "%";
        chip.style.top = y + "%";
      });
    });

    var detailName = qs(".skill-detail__name");
    var detailLevel = qs(".skill-detail__level");
    var detailCtx = qs(".skill-detail__ctx");

    function show(chip) {
      chips.forEach(function (c) { c.setAttribute("aria-expanded", "false"); });
      chip.setAttribute("aria-expanded", "true");
      if (detailName) detailName.textContent = chip.getAttribute("data-name") || chip.textContent;
      if (detailLevel) detailLevel.textContent = chip.getAttribute("data-level") || "";
      if (detailCtx) detailCtx.textContent = chip.getAttribute("data-context") || "";
    }
    chips.forEach(function (chip) {
      chip.addEventListener("mouseenter", function () { show(chip); });
      chip.addEventListener("focus", function () { show(chip); });
      chip.addEventListener("click", function () { show(chip); });
    });
    var first = chips[0];
    if (first && detailName && !detailName.textContent.trim()) show(first);
  }

  /* ---------------- Project card tilt ---------------- */
  function initTilt() {
    if (reducedMotion.matches || !window.matchMedia("(hover: hover)").matches) return;
    qsa(".project-card").forEach(function (card) {
      var raf = null;
      card.addEventListener("mousemove", function (e) {
        if (raf) return;
        raf = window.requestAnimationFrame(function () {
          raf = null;
          var r = card.getBoundingClientRect();
          var px = (e.clientX - r.left) / r.width - 0.5;
          var py = (e.clientY - r.top) / r.height - 0.5;
          card.style.transform =
            "perspective(900px) rotateY(" + (px * 5).toFixed(2) + "deg) rotateX(" +
            (-py * 5).toFixed(2) + "deg) translateY(-4px)";
        });
      });
      card.addEventListener("mouseleave", function () {
        card.style.transform = "";
      });
    });
  }

  /* ---------------- GitHub section ----------------
     Implemented in data/github.js (see initGithubSection).
     main.js runs the animated counters once it resolves. */

  /* ---------------- Contact form → mailto ---------------- */
  function initContactForm() {
    var form = qs("#contact-form");
    if (!form) return;
    var status = qs("#form-status");
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      var name = (qs("#cf-name", form).value || "").trim();
      var email = (qs("#cf-email", form).value || "").trim();
      var msg = (qs("#cf-message", form).value || "").trim();
      if (!name || !email || !msg) {
        if (status) status.textContent = "Please fill in all fields.";
        return;
      }
      var subject = "Portfolio contact from " + name;
      var body = msg + "\n\n--\n" + name + " (" + email + ")";
      var href = "mailto:bramweljumab@gmail.com"
        + "?subject=" + encodeURIComponent(subject)
        + "&body=" + encodeURIComponent(body);
      window.location.href = href;
      if (status) status.textContent = "Opening your email app\u2026 if nothing happens, write to bramweljumab@gmail.com";
    });
  }

  /* ---------------- Boot ---------------- */
  function boot() {
    /* JARVIS command-centre layer first so the boot overlay lands on the
       very first frame; it fails soft and never blocks the site. */
    initJarvis();
    initCyberpunk();
    initDashboard();
    initNav();
    initScrollspy();
    initReveal();
    initScrollFx();
    initSkillMatrix();
    initTilt();
    initContactForm();
    /* Constellation + reactor need the positioned skill chips and the
       rendered GitHub snapshot, so they run in the data phase. */
    initGithubSection().then(function () {
      initCounters();
      initJarvisData();
    });
  }

  if (doc.readyState === "loading") {
    doc.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
