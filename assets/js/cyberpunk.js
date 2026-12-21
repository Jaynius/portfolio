/* ============================================================
   cyberpunk.js — NEON CYBERPUNK motion layer (BRA-76)
   Reference: design/jarvis/reference/REFERENCE-SPEC.md
   - Holographic cyan particle network (plexus) over the hero
     portrait: capped node count, additive blend, pauses
     offscreen via IntersectionObserver and when the tab hides.
   - Ghost headline echo parallax on scroll (rAF-throttled).
   - Pointer tilt on the portrait glass card (desktop hover).
   - One-shot scramble/decode of the hero headline after boot.
   Vanilla ES module, no dependencies, no network calls.
   prefers-reduced-motion: static plexus frame, no parallax,
   no tilt, no scramble (content stays fully visible).
   ============================================================ */

var doc = document;
var rmMQ = window.matchMedia("(prefers-reduced-motion: reduce)");
var hoverMQ = window.matchMedia("(hover: hover) and (pointer: fine)");

function reduced() { return rmMQ.matches; }

/* ---------------- holographic plexus over the portrait ----- */
function initPlexus() {
  var canvas = doc.getElementById("hero-plexus");
  if (!canvas || !canvas.getContext) return;
  var frame = canvas.closest(".portrait-holo__frame");
  if (!frame) return;
  var ctx = canvas.getContext("2d");
  var nodes = [];
  var dpr = Math.min(window.devicePixelRatio || 1, 2);
  var w = 0, h = 0;
  var visible = true;
  var rafId = 0;

  function count() { return window.innerWidth < 768 ? 20 : 42; }

  function seed() {
    nodes = [];
    var n = count();
    for (var i = 0; i < n; i++) {
      nodes.push({
        x: Math.random() * w,
        y: Math.random() * h,
        vx: (Math.random() - 0.5) * 0.22,
        vy: (Math.random() - 0.5) * 0.22,
        r: 1 + Math.random() * 1.6,
        p: Math.random() * Math.PI * 2 /* pulse phase */
      });
    }
  }

  function resize() {
    var r = frame.getBoundingClientRect();
    if (!r.width || !r.height) return;
    w = r.width; h = r.height;
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    seed();
    draw(0);
  }

  function draw(t) {
    ctx.clearRect(0, 0, w, h);
    ctx.globalCompositeOperation = "lighter";
    var linkDist = Math.min(w, h) * 0.34;
    /* links */
    for (var i = 0; i < nodes.length; i++) {
      var a = nodes[i];
      for (var j = i + 1; j < nodes.length; j++) {
        var b = nodes[j];
        var dx = a.x - b.x, dy = a.y - b.y;
        var d2 = dx * dx + dy * dy;
        if (d2 < linkDist * linkDist) {
          var alpha = (1 - Math.sqrt(d2) / linkDist) * 0.4;
          ctx.strokeStyle = "rgba(0,229,255," + alpha.toFixed(3) + ")";
          ctx.lineWidth = 0.7;
          ctx.beginPath();
          ctx.moveTo(a.x, a.y);
          ctx.lineTo(b.x, b.y);
          ctx.stroke();
        }
      }
    }
    /* nodes */
    for (var k = 0; k < nodes.length; k++) {
      var p = nodes[k];
      var pulse = 0.55 + 0.45 * Math.sin(t / 900 + p.p);
      ctx.fillStyle = "rgba(190,245,255," + (0.55 + 0.35 * pulse).toFixed(3) + ")";
      ctx.shadowColor = "rgba(0,229,255,0.9)";
      ctx.shadowBlur = 6 * pulse + 2;
      ctx.beginPath();
      ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
      ctx.fill();
      ctx.shadowBlur = 0;
    }
    ctx.globalCompositeOperation = "source-over";
  }

  function step(t) {
    rafId = 0;
    if (!visible || doc.hidden) return;
    for (var i = 0; i < nodes.length; i++) {
      var p = nodes[i];
      p.x += p.vx; p.y += p.vy;
      if (p.x < -4) p.x = w + 4; else if (p.x > w + 4) p.x = -4;
      if (p.y < -4) p.y = h + 4; else if (p.y > h + 4) p.y = -4;
    }
    draw(t);
    rafId = window.requestAnimationFrame(step);
  }

  function start() {
    if (rafId || reduced() || !visible) return;
    rafId = window.requestAnimationFrame(step);
  }
  function stop() {
    if (rafId) { window.cancelAnimationFrame(rafId); rafId = 0; }
  }

  resize();
  if (reduced()) return; /* static frame already drawn */

  if ("IntersectionObserver" in window) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        visible = en.isIntersecting;
        if (visible) start(); else stop();
      });
    }, { threshold: 0.05 });
    io.observe(frame);
  }
  doc.addEventListener("visibilitychange", function () {
    if (doc.hidden) stop(); else start();
  });
  var rt = null;
  window.addEventListener("resize", function () {
    window.clearTimeout(rt);
    rt = window.setTimeout(function () { resize(); start(); }, 180);
  });
  start();
}

/* ---------------- ghost echo parallax ---------------------- */
function initEchoParallax() {
  var echo = doc.querySelector(".title-echo");
  var hero = doc.querySelector(".hero");
  if (!echo || !hero || reduced()) return;
  var ticking = false;
  function frame() {
    ticking = false;
    var y = window.scrollY || window.pageYOffset || 0;
    var max = hero.offsetHeight || 1;
    if (y > max) { echo.style.transform = ""; return; }
    var k = y / max; /* 0..1 through the hero */
    echo.style.transform =
      "translate3d(" + (10 + k * 26).toFixed(1) + "px," +
      (-10 - k * 40).toFixed(1) + "px,0)";
    echo.style.opacity = (0.16 + k * 0.14).toFixed(3);
  }
  window.addEventListener("scroll", function () {
    if (!ticking) { ticking = true; window.requestAnimationFrame(frame); }
  }, { passive: true });
}

/* ---------------- portrait pointer tilt -------------------- */
function initPortraitTilt() {
  var frame = doc.querySelector(".portrait-holo__frame");
  if (!frame || reduced() || !hoverMQ.matches) return;
  var wrap = frame.closest(".hero__viz") || frame.parentElement;
  var raf = null;
  wrap.addEventListener("mousemove", function (e) {
    if (raf) return;
    raf = window.requestAnimationFrame(function () {
      raf = null;
      var r = wrap.getBoundingClientRect();
      var px = (e.clientX - r.left) / r.width - 0.5;
      var py = (e.clientY - r.top) / r.height - 0.5;
      frame.style.animation = "none";
      frame.style.transform =
        "rotateY(" + (-13 + px * 10).toFixed(2) + "deg) " +
        "rotateX(" + (4 - py * 8).toFixed(2) + "deg) rotate(1.6deg)";
    });
  });
  wrap.addEventListener("mouseleave", function () {
    frame.style.transform = "";
    frame.style.animation = "";
  });
}

/* ---------------- hero headline decode (one-shot) ---------- */
var GLYPHS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789/\\<>[]{}=+*^?#_$";
function scrambleOnce(node, dur) {
  var text = node.textContent;
  if (!text) return;
  var start = performance.now();
  var len = text.length;
  function tick(now) {
    var t = Math.min((now - start) / dur, 1);
    var settled = Math.floor(t * len);
    var out = text.slice(0, settled);
    for (var i = settled; i < len; i++) {
      var c = text[i];
      out += (c === " " || c === "\n") ? c : GLYPHS[(Math.random() * GLYPHS.length) | 0];
    }
    node.textContent = out;
    if (t < 1) window.requestAnimationFrame(tick);
    else node.textContent = text; /* exact restore */
  }
  window.requestAnimationFrame(tick);
}

function initHeadlineDecode() {
  var h1 = doc.querySelector(".hero__title");
  if (!h1 || reduced()) return;
  var fired = false;
  function fire() {
    if (fired) return;
    fired = true;
    scrambleOnce(h1, 900);
  }
  /* wait for the JARVIS boot overlay to finish (html gets .jv-booted) */
  if (doc.documentElement.classList.contains("jv-booted")) { fire(); return; }
  if ("MutationObserver" in window) {
    var mo = new MutationObserver(function () {
      if (doc.documentElement.classList.contains("jv-booted")) {
        mo.disconnect();
        window.setTimeout(fire, 120);
      }
    });
    mo.observe(doc.documentElement, { attributes: true, attributeFilter: ["class"] });
    /* hard fallback: never leave the headline scrambled */
    window.setTimeout(function () { mo.disconnect(); fire(); }, 4200);
  } else {
    window.setTimeout(fire, 2200);
  }
}

/* ---------------- entry point ------------------------------ */
export function initCyberpunk() {
  try { initPlexus(); } catch (e) { /* decorative */ }
  try { initEchoParallax(); } catch (e2) { /* decorative */ }
  try { initPortraitTilt(); } catch (e3) { /* decorative */ }
  try { initHeadlineDecode(); } catch (e4) { /* decorative */ }
}
