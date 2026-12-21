/* ============================================================
   jarvis.js — JARVIS command-centre layer (BRA-76 founder directive)
   Vanilla ES module, zero dependencies, CSP-safe ('self' only).

   Modules: ambient background canvas (perspective grid, particle
   field, wireframe polyhedra, radar sweep, drifting glow, data
   streaks), boot sequence, decode/glitch headings, skills neural
   constellation, reactor heatmap sweep + stat charge gauges,
   targeting-ring cursor, magnetic hover, materialize flashes,
   HUD corner readouts, grain/noise overlays.

   Engineering constraints honoured:
   - ONE module-level master rAF loop shared by both init phases;
     it pauses entirely while the tab is hidden, and section
     canvases pause offscreen via IntersectionObserver.
   - Particle counts and DPR are capped; mobile gets a lighter scene.
   - prefers-reduced-motion: no boot, no cursor, no parallax; the
     background/constellation draw ONE static frame; content is
     immediately visible.
   - No-JS: this file never runs; jarvis.css is purely additive.
   - Security: all dynamic DOM via createElement/textContent (no
     innerHTML with data), no network calls, no secrets, no trackers.
   ============================================================ */

var doc = document;
var rmMQ = window.matchMedia("(prefers-reduced-motion: reduce)");
var fineMQ = window.matchMedia("(hover: hover) and (pointer: fine)");
var coarseMQ = window.matchMedia("(pointer: coarse)");
var DESKTOP_MIN = 901;

function qs(sel, root) { return (root || doc).querySelector(sel); }
function qsa(sel, root) { return Array.prototype.slice.call((root || doc).querySelectorAll(sel)); }
function el(tag, cls, txt) {
  var n = doc.createElement(tag);
  if (cls) n.className = cls;
  if (txt != null) n.textContent = txt;
  return n;
}
function mobile() { return window.innerWidth < 768; }
function tablet() { return window.innerWidth >= 768 && window.innerWidth < 1200; }
function clamp(v, a, b) { return v < a ? a : v > b ? b : v; }
function reduced() { return rmMQ.matches; }
/* Desktop-class pointer: real fine pointer, or a non-coarse environment
   (headless/desktop browsers that report pointer:none) on a wide window. */
function desktopLike() {
  return fineMQ.matches || (!coarseMQ.matches && window.innerWidth >= DESKTOP_MIN);
}

/* Debug/test hook — created once, never reset between phases. */
if (!window.__jarvis) {
  window.__jarvis = { version: "1.1.0", bootMs: null, reduced: reduced(), tasks: 0 };
}

function failSoft(e) {
  /* The portfolio must never be broken by its FX layer. */
  if (window.console && console.error) console.error("[jarvis] disabled:", e);
  var b = doc.getElementById("jv-boot");
  if (b) b.remove();
  doc.documentElement.classList.add("jv-booted", "jv-boot-skip");
}

/* ---------------- master frame loop (module singleton) ---------------- */
var tasks = [];
var rafId = 0;
var lastT = 0;
function addTask(fn) {
  var task = { fn: fn, active: true };
  tasks.push(task);
  window.__jarvis.tasks = tasks.length;
  ensureLoop();
  return task;
}
function ensureLoop() {
  if (!rafId && !doc.hidden) rafId = window.requestAnimationFrame(tick);
}
function tick(t) {
  rafId = 0;
  if (doc.hidden) return;
  var dt = lastT ? Math.min(50, t - lastT) : 16.7;
  lastT = t;
  for (var i = 0; i < tasks.length; i++) {
    var task = tasks[i];
    if (!task.active) continue;
    try { task.fn(t, dt); }
    catch (e) { task.active = false; failSoft(e); }
  }
  ensureLoop();
}
doc.addEventListener("visibilitychange", function () {
  if (!doc.hidden) { lastT = 0; ensureLoop(); }
});

/* ---------------- shared input state ---------------- */
var input = {
  mx: window.innerWidth / 2, my: window.innerHeight / 2,
  px: 0, py: 0,        /* normalized -1..1, smoothed */
  scrollY: window.scrollY || 0
};
window.addEventListener("scroll", function () {
  input.scrollY = window.scrollY || doc.documentElement.scrollTop || 0;
}, { passive: true });
if (!reduced() && !coarseMQ.matches) {
  window.addEventListener("pointermove", function (e) {
    input.mx = e.clientX; input.my = e.clientY;
  }, { passive: true });
}

/* ---------------- glow sprites (cheap canvas glow) ---------------- */
function glowSprite(rgb, size) {
  var c = doc.createElement("canvas");
  c.width = c.height = size;
  var g = c.getContext("2d");
  var grad = g.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
  grad.addColorStop(0, "rgba(" + rgb + ",0.9)");
  grad.addColorStop(0.35, "rgba(" + rgb + ",0.35)");
  grad.addColorStop(1, "rgba(" + rgb + ",0)");
  g.fillStyle = grad;
  g.fillRect(0, 0, size, size);
  return c;
}
var SPR_CYAN = glowSprite("0,229,255", 36);
var SPR_VIOLET = glowSprite("217,70,239", 36);
var SPR_ICE = glowSprite("190,245,255", 28);

/* ---------------- scramble/decode utility ---------------- */
var GLYPHS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789/\\<>[]{}=+*^?#_$";
function scrambleText(node, text, dur, onDone) {
  var chars = text.split("");
  var start = 0;
  function f(t) {
    if (!start) start = t;
    var p = Math.min(1, (t - start) / dur);
    var settled = chars.length * Math.min(1, p * 1.12);
    var out = "";
    for (var i = 0; i < chars.length; i++) {
      if (i < settled || chars[i] === " ") out += chars[i];
      else out += GLYPHS[(Math.random() * GLYPHS.length) | 0];
    }
    node.textContent = out;
    if (p < 1) window.requestAnimationFrame(f);
    else { node.textContent = text; if (onDone) onDone(); }
  }
  window.requestAnimationFrame(f);
}

/* ============================================================
   Ambient background scene
   ============================================================ */
function initBackground() {
  var cv = el("canvas", "jv-bg");
  cv.setAttribute("aria-hidden", "true");
  var ctx = cv.getContext("2d");
  if (!ctx) return null;
  doc.body.insertBefore(cv, doc.body.firstChild);

  var W = 0, H = 0, DPR = 1;
  var particles = [];
  var streaks = [];
  var streakTimer = 2200;
  var shapes = [];

  /* wireframe geometry */
  var PHI = (1 + Math.sqrt(5)) / 2;
  function edgesFromVerts(verts, edgeLen) {
    var e = [];
    for (var i = 0; i < verts.length; i++) {
      for (var j = i + 1; j < verts.length; j++) {
        var dx = verts[i][0] - verts[j][0], dy = verts[i][1] - verts[j][1], dz = verts[i][2] - verts[j][2];
        var d = Math.sqrt(dx * dx + dy * dy + dz * dz);
        if (Math.abs(d - edgeLen) < 0.01) e.push([i, j]);
      }
    }
    return e;
  }
  var cubeV = [[-1,-1,-1],[1,-1,-1],[1,1,-1],[-1,1,-1],[-1,-1,1],[1,-1,1],[1,1,1],[-1,1,1]];
  var tetraV = [[1,1,1],[1,-1,-1],[-1,1,-1],[-1,-1,1]];
  var dodecaV = (function () {
    var v = cubeV.slice();
    var ip = 1 / PHI;
    [[0, ip, PHI], [0, ip, -PHI], [0, -ip, PHI], [0, -ip, -PHI],
     [ip, PHI, 0], [-ip, PHI, 0], [ip, -PHI, 0], [-ip, -PHI, 0],
     [PHI, 0, ip], [PHI, 0, -ip], [-PHI, 0, ip], [-PHI, 0, -ip]
    ].forEach(function (p) { v.push(p); });
    return v;
  })();
  var SHAPES = [
    { v: dodecaV, e: edgesFromVerts(dodecaV, 2 / PHI) },
    { v: tetraV, e: edgesFromVerts(tetraV, 2 * Math.sqrt(2)) },
    { v: cubeV, e: edgesFromVerts(cubeV, 2) }
  ];

  function shapeInstances() {
    var list;
    if (mobile()) {
      list = [
        { s: 0, xf: 0.84, yf: 0.16, size: 54, par: 0.5, rgb: "217,70,239", rot: [0.4, 0.9, 0.2] },
        { s: 1, xf: 0.12, yf: 0.78, size: 34, par: 1.0, rgb: "0,229,255", rot: [0.7, 0.4, 0.3] }
      ];
    } else {
      list = [
        { s: 0, xf: 0.85, yf: 0.26, size: tablet() ? 78 : 108, par: 0.5, rgb: "217,70,239", rot: [0.4, 0.9, 0.2] },
        { s: 1, xf: 0.07, yf: 0.64, size: tablet() ? 48 : 64, par: 0.9, rgb: "0,229,255", rot: [0.7, 0.4, 0.3] },
        { s: 2, xf: 0.72, yf: 0.88, size: tablet() ? 40 : 54, par: 1.4, rgb: "0,191,255", rot: [0.5, 0.6, 0.45] }
      ];
    }
    return list.map(function (it) {
      return {
        def: SHAPES[it.s], xf: it.xf, yf: it.yf, size: it.size, par: it.par, rgb: it.rgb,
        ax: Math.random() * 6.28, ay: Math.random() * 6.28, az: Math.random() * 6.28,
        sx: it.rot[0] * 0.00012, sy: it.rot[1] * 0.00012, sz: it.rot[2] * 0.00012
      };
    });
  }

  function particleCount() { return mobile() ? 34 : (tablet() ? 58 : 92); }

  function seedParticles() {
    particles = [];
    var n = particleCount();
    for (var i = 0; i < n; i++) {
      particles.push({
        x: Math.random() * W, y: Math.random() * (H + 60),
        z: 0.25 + Math.random() * 0.75,
        r: 0.7 + Math.random() * 1.7,
        vx: (Math.random() - 0.5) * 0.012,
        vy: -(0.004 + Math.random() * 0.016),
        ph: Math.random() * 6.28,
        violet: Math.random() < 0.3
      });
    }
  }

  function resize() {
    W = window.innerWidth; H = window.innerHeight;
    DPR = Math.min(window.devicePixelRatio || 1, mobile() ? 1.5 : 2);
    /* pixel budget cap so large desktop screens stay fast */
    var px = W * H * DPR * DPR;
    if (px > 3.6e6) DPR = Math.sqrt(3.6e6 / (W * H));
    cv.width = Math.round(W * DPR);
    cv.height = Math.round(H * DPR);
    ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
    seedParticles();
    shapes = shapeInstances();
  }
  resize();

  var rid = 0;
  window.addEventListener("resize", function () {
    window.clearTimeout(rid);
    rid = window.setTimeout(function () {
      resize();
      if (reduced()) drawStatic();
    }, 160);
  });

  function drawGrid(t) {
    var hz = H * 0.62 + input.py * 8;
    var vpX = W / 2 + input.px * 26;
    ctx.lineWidth = 1;
    /* horizontal floor lines scrolling toward the viewer */
    var rows = 15;
    var speed = t * 0.00005;
    for (var i = 0; i < rows; i++) {
      var f = ((i / rows) + speed) % 1;
      var fe = f * f;
      var y = hz + fe * (H - hz + 60);
      if (y > H + 2) continue;
      ctx.strokeStyle = "rgba(0,229,255," + (0.025 + 0.075 * fe).toFixed(3) + ")";
      ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W, y); ctx.stroke();
    }
    /* converging verticals */
    for (var k = -9; k <= 9; k++) {
      var a = 0.05 - Math.min(0.035, Math.abs(k) * 0.003);
      ctx.strokeStyle = "rgba(217,70,239," + a.toFixed(3) + ")";
      ctx.beginPath();
      ctx.moveTo(vpX + k * (W * 0.012), hz);
      ctx.lineTo(vpX + k * (W * 0.135), H + 20);
      ctx.stroke();
    }
    /* horizon glow line */
    ctx.strokeStyle = "rgba(0,229,255,0.10)";
    ctx.beginPath(); ctx.moveTo(0, hz); ctx.lineTo(W, hz); ctx.stroke();
  }

  function drawBlobs(t) {
    var blobs = [
      { cx: 0.5 + 0.32 * Math.sin(t * 0.00007), cy: 0.3 + 0.16 * Math.cos(t * 0.00009), r: 340, c: "rgba(217,70,239,0.05)" },
      { cx: 0.5 + 0.3 * Math.cos(t * 0.00006 + 2), cy: 0.7 + 0.14 * Math.sin(t * 0.00008 + 1), r: 300, c: "rgba(0,229,255,0.04)" }
    ];
    for (var i = 0; i < blobs.length; i++) {
      var b = blobs[i];
      var x = b.cx * W, y = b.cy * H;
      var g = ctx.createRadialGradient(x, y, 0, x, y, b.r);
      g.addColorStop(0, b.c);
      g.addColorStop(1, "rgba(0,0,0,0)");
      ctx.fillStyle = g;
      ctx.fillRect(x - b.r, y - b.r, b.r * 2, b.r * 2);
    }
  }

  function drawParticles(t) {
    var spanY = H + 60;
    for (var i = 0; i < particles.length; i++) {
      var p = particles[i];
      p.x += p.vx * 16; p.y += p.vy * 16;
      if (p.y < -30) { p.y = H + 30; p.x = Math.random() * W; }
      if (p.x < -30) p.x = W + 30; else if (p.x > W + 30) p.x = -30;
      var sy = ((p.y - input.scrollY * 0.05 * p.z) % spanY + spanY) % spanY - 30;
      var sx = p.x + input.px * 18 * p.z;
      var syy = sy + input.py * 12 * p.z;
      var tw = 0.55 + 0.45 * Math.sin(t * 0.0016 + p.ph);
      var size = p.r * 7 * p.z * (0.8 + 0.4 * tw);
      ctx.globalAlpha = clamp(0.5 * p.z * tw + 0.15, 0, 0.85);
      ctx.drawImage(p.violet ? SPR_VIOLET : SPR_CYAN, sx - size / 2, syy - size / 2, size, size);
    }
    ctx.globalAlpha = 1;
  }

  function drawShapes(t, dt) {
    for (var s = 0; s < shapes.length; s++) {
      var sh = shapes[s];
      sh.ax += sh.sx * dt; sh.ay += sh.sy * dt; sh.az += sh.sz * dt;
      var cx = sh.xf * W + input.px * 14 * sh.par;
      var span = H + 260;
      var cy = (((sh.yf * H - input.scrollY * 0.05 * sh.par) % span) + span) % span - 130
             + input.py * 10 * sh.par;
      var ca = Math.cos(sh.ax), sa = Math.sin(sh.ax);
      var cb = Math.cos(sh.ay), sb = Math.sin(sh.ay);
      var cc = Math.cos(sh.az), sc = Math.sin(sh.az);
      var verts = sh.def.v, edges = sh.def.e;
      var proj = [];
      for (var i = 0; i < verts.length; i++) {
        var x = verts[i][0], y = verts[i][1], z = verts[i][2];
        /* rotate X */
        var y1 = y * ca - z * sa, z1 = y * sa + z * ca;
        /* rotate Y */
        var x2 = x * cb + z1 * sb, z2 = -x * sb + z1 * cb;
        /* rotate Z */
        var x3 = x2 * cc - y1 * sc, y3 = x2 * sc + y1 * cc;
        var persp = 2.6 / (2.6 + z2 * 0.55);
        proj.push([cx + x3 * sh.size * persp, cy + y3 * sh.size * persp, z2]);
      }
      ctx.lineWidth = 1;
      for (var eI = 0; eI < edges.length; eI++) {
        var a = proj[edges[eI][0]], b = proj[edges[eI][1]];
        var depth = clamp(0.5 - (a[2] + b[2]) * 0.14, 0.12, 0.55);
        ctx.strokeStyle = "rgba(" + sh.rgb + "," + depth.toFixed(3) + ")";
        ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]); ctx.stroke();
      }
      /* vertex nodes */
      ctx.fillStyle = "rgba(" + sh.rgb + ",0.5)";
      for (var vI = 0; vI < proj.length; vI++) {
        ctx.beginPath(); ctx.arc(proj[vI][0], proj[vI][1], 1.4, 0, 6.2832); ctx.fill();
      }
    }
  }

  function drawRadar(t) {
    if (mobile()) return;
    var R = tablet() ? 105 : 140;
    var cx = W - R * 0.62, cy = H - R * 0.62;
    var ang = t * 0.0009;
    ctx.lineWidth = 1;
    for (var ring = 1; ring <= 3; ring++) {
      ctx.strokeStyle = "rgba(0,229,255,0.05)";
      ctx.beginPath(); ctx.arc(cx, cy, R * ring / 3, 0, 6.2832); ctx.stroke();
    }
    ctx.strokeStyle = "rgba(0,229,255,0.045)";
    ctx.beginPath(); ctx.moveTo(cx - R, cy); ctx.lineTo(cx + R, cy);
    ctx.moveTo(cx, cy - R); ctx.lineTo(cx, cy + R); ctx.stroke();
    /* sweep trail */
    for (var i = 0; i < 22; i++) {
      var a0 = ang - (i + 1) * 0.05, a1 = ang - i * 0.05;
      ctx.strokeStyle = "rgba(0,229,255," + ((1 - i / 22) * 0.14).toFixed(3) + ")";
      ctx.beginPath(); ctx.arc(cx, cy, R, a0, a1); ctx.stroke();
    }
    ctx.strokeStyle = "rgba(190,245,255,0.5)";
    ctx.beginPath(); ctx.moveTo(cx, cy);
    ctx.lineTo(cx + Math.cos(ang) * R, cy + Math.sin(ang) * R); ctx.stroke();
    /* blips light up as the sweep passes */
    var blips = [[0.35, 0.55], [-0.8, 0.3], [0.15, -0.75], [-0.45, -0.4]];
    for (var bI = 0; bI < blips.length; bI++) {
      var bx = cx + blips[bI][0] * R, by = cy + blips[bI][1] * R;
      var ba = Math.atan2(blips[bI][1], blips[bI][0]);
      var diff = ((ang - ba) % 6.2832 + 6.2832) % 6.2832;
      var glow = clamp(1 - diff / 1.6, 0, 1);
      if (glow > 0.02) {
        ctx.globalAlpha = glow * 0.9;
        ctx.drawImage(SPR_ICE, bx - 7, by - 7, 14, 14);
        ctx.globalAlpha = 1;
      }
    }
  }

  function drawStreaks(dt) {
    streakTimer -= dt;
    if (streakTimer <= 0 && streaks.length < 3) {
      streakTimer = 2400 + Math.random() * 4200;
      var len = 90 + Math.random() * 150;
      streaks.push({
        x: -len, y: Math.random() * H * 0.9,
        len: len, v: 0.45 + Math.random() * 0.75,
        c: Math.random() < 0.5 ? "0,229,255" : "217,70,239"
      });
    }
    for (var i = streaks.length - 1; i >= 0; i--) {
      var st = streaks[i];
      st.x += st.v * dt;
      if (st.x > W + st.len) { streaks.splice(i, 1); continue; }
      var g = ctx.createLinearGradient(st.x - st.len, st.y, st.x, st.y);
      g.addColorStop(0, "rgba(" + st.c + ",0)");
      g.addColorStop(1, "rgba(" + st.c + ",0.22)");
      ctx.strokeStyle = g;
      ctx.lineWidth = 1.2;
      ctx.beginPath(); ctx.moveTo(st.x - st.len, st.y); ctx.lineTo(st.x, st.y); ctx.stroke();
    }
  }

  function drawScene(t, dt) {
    /* smooth pointer parallax */
    var tx = (input.mx / Math.max(1, W)) * 2 - 1;
    var ty = (input.my / Math.max(1, H)) * 2 - 1;
    input.px += (tx - input.px) * 0.045;
    input.py += (ty - input.py) * 0.045;

    ctx.clearRect(0, 0, W, H);
    drawBlobs(t);
    drawGrid(t);
    drawShapes(t, dt);
    drawParticles(t);
    drawRadar(t);
    drawStreaks(dt);
  }

  function drawStatic() {
    input.px = 0; input.py = 0;
    ctx.clearRect(0, 0, W, H);
    drawBlobs(12000);
    drawGrid(12000);
    drawShapes(12000, 0);
    drawParticles(12000);
  }

  if (reduced()) {
    drawStatic();
  } else {
    addTask(drawScene);
  }
  return { count: particleCount() };
}

/* ============================================================
   Boot sequence
   ============================================================ */
function initBoot(sceneInfo) {
  var bootStart = (window.performance && performance.now) ? performance.now() : Date.now();
  if (reduced()) {
    doc.documentElement.classList.add("jv-booted", "jv-boot-skip");
    window.__jarvis.bootMs = 0;
    return;
  }

  var overlay = el("div", "jv-boot");
  overlay.id = "jv-boot";
  overlay.setAttribute("role", "dialog");
  overlay.setAttribute("aria-label", "System boot sequence");
  overlay.appendChild(el("div", "jv-boot__grid"));
  overlay.appendChild(el("div", "jv-boot__scan"));
  overlay.appendChild(el("div", "jv-boot__brackets"));

  var main = el("div", "jv-boot__main");
  main.appendChild(el("p", "jv-boot__kicker", "BRAMWEL // MISSION CONTROL"));
  var title = el("div", "jv-boot__title", "");
  title.setAttribute("aria-hidden", "true");
  main.appendChild(title);
  var log = el("div", "jv-boot__log");
  log.setAttribute("aria-hidden", "true");
  main.appendChild(log);
  var bar = el("div", "jv-boot__bar");
  var fill = el("div", "jv-boot__fill");
  bar.appendChild(fill);
  bar.setAttribute("aria-hidden", "true");
  main.appendChild(bar);
  var pct = el("div", "jv-boot__pct");
  var pctNum = el("span", "", "000%");
  var pctLabel = el("span", "", "CHARGING HUD");
  pct.appendChild(pctNum); pct.appendChild(pctLabel);
  pct.setAttribute("aria-hidden", "true");
  main.appendChild(pct);
  overlay.appendChild(main);

  var skip = doc.createElement("button");
  skip.type = "button";
  skip.className = "jv-boot__skip";
  skip.textContent = "SKIP >>";
  overlay.appendChild(skip);
  doc.body.appendChild(overlay);

  var lines = [
    ["core runtime", "ONLINE", true],
    ["render compositor", "ONLINE", true],
    ["particle field", (sceneInfo && sceneInfo.count ? sceneInfo.count : 0) + " NODES", false],
    ["neural constellation", "22 SKILLS", false],
    ["reactor grid", reactorWeeks() + " WEEKS", false],
    ["github snapshot", "VERIFIED", true],
    ["operator", "BRAMWEL JUMA BARASA", false]
  ];
  var timers = [];
  var finished = false;

  function reactorWeeks() {
    var cells = doc.querySelectorAll(".heatmap__cell").length;
    return cells ? Math.round(cells / 7) : 53;
  }

  function addLine(i) {
    var line = el("p", "jv-boot__line");
    var name = el("span", "", "> " + lines[i][0]);
    var val = el("b", lines[i][2] ? "jv-ok" : "", lines[i][1]);
    line.appendChild(name); line.appendChild(val);
    log.appendChild(line);
  }

  function pctFrame() {
    if (finished) return;
    var now = (window.performance && performance.now) ? performance.now() : Date.now();
    var p = clamp((now - bootStart) / 1900, 0, 1);
    fill.style.width = (p * 100).toFixed(1) + "%";
    pctNum.textContent = ("00" + Math.round(p * 100)).slice(-3) + "%";
    if (p < 1) window.requestAnimationFrame(pctFrame);
  }

  function finish(skipNow) {
    if (finished) return;
    finished = true;
    timers.forEach(window.clearTimeout);
    var now = (window.performance && performance.now) ? performance.now() : Date.now();
    window.__jarvis.bootMs = Math.round(now - bootStart);
    title.classList.add("jv-online");
    title.textContent = "SYSTEM ONLINE";
    pctNum.textContent = "100%";
    pctLabel.textContent = "HUD READY";
    fill.style.width = "100%";
    doc.documentElement.classList.add("jv-booted");
    overlay.classList.add("jv-boot--done");
    doc.removeEventListener("keydown", onKey);
    overlay.removeEventListener("pointerdown", onPointer);
    window.setTimeout(function () {
      if (overlay.parentNode) {
        var hadFocus = overlay.contains(doc.activeElement);
        overlay.remove();
        if (hadFocus) skip.blur();
      }
    }, skipNow ? 260 : 520);
  }

  function onKey(e) {
    if (e.key === "Escape" || e.key === " " || e.key === "Enter") { e.preventDefault(); finish(true); }
  }
  function onPointer() { finish(true); }

  skip.addEventListener("click", function (e) { e.stopPropagation(); finish(true); });
  overlay.addEventListener("pointerdown", onPointer);
  doc.addEventListener("keydown", onKey);

  /* timeline (content done <= 1.95s, fully gone <= 2.47s; watchdog 2.6s) */
  scrambleText(title, "SYSTEM INITIALIZING", 750);
  lines.forEach(function (_, i) {
    timers.push(window.setTimeout(function () { addLine(i); }, 240 + i * 170));
  });
  timers.push(window.setTimeout(function () { pctFrame(); }, 60));
  timers.push(window.setTimeout(function () { finish(false); }, 1950));
  timers.push(window.setTimeout(function () { finish(true); }, 2600)); /* watchdog */

  try { skip.focus({ preventScroll: true }); } catch (e) { skip.focus(); }
}

/* ============================================================
   Decode headings + hero glitch hooks
   ============================================================ */
function initDecode() {
  if (reduced()) return;
  var titles = qsa(".section-title");
  if (titles.length && "IntersectionObserver" in window) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (!en.isIntersecting) return;
        io.unobserve(en.target);
        var target = qs(".jv-decode", en.target);
        var text = target ? target.textContent : "";
        if (target && text) scrambleText(target, text, 700);
      });
    }, { threshold: 0.5 });
    titles.forEach(function (h) {
      var text = h.textContent.trim();
      if (!text) return;
      h.textContent = "";
      var sr = el("span", "sr-only", text);
      var dec = el("span", "jv-decode", text);
      dec.setAttribute("aria-hidden", "true");
      h.appendChild(sr);
      h.appendChild(dec);
      io.observe(h);
    });
  }
  var h1 = qs(".hero__title");
  if (h1) {
    h1.setAttribute("data-text", h1.textContent.trim());
    h1.classList.add("jv-glitch");
  }
}

/* ============================================================
   Grain + vignette + HUD corner readouts
   ============================================================ */
function initOverlays() {
  var grain = el("div", "jv-grain");
  grain.setAttribute("aria-hidden", "true");
  var noise = el("div", "jv-noise");
  try {
    var ncv = doc.createElement("canvas");
    ncv.width = ncv.height = 96;
    var g = ncv.getContext("2d");
    if (g) {
      var img = g.createImageData(96, 96);
      for (var i = 0; i < img.data.length; i += 4) {
        var v = (Math.random() * 255) | 0;
        img.data[i] = img.data[i + 1] = img.data[i + 2] = v;
        img.data[i + 3] = (Math.random() * 34) | 0;
      }
      g.putImageData(img, 0, 0);
      noise.style.backgroundImage = "url(" + ncv.toDataURL() + ")";
      grain.appendChild(noise);
    }
  } catch (e) { /* noise is decorative; ignore */ }
  var vignette = el("div", "jv-vignette");
  vignette.setAttribute("aria-hidden", "true");
  doc.body.appendChild(grain);
  doc.body.appendChild(vignette);

  /* viewport-corner HUD readouts: real clocks, no fake telemetry */
  if (!mobile()) {
    var tl = el("div", "jv-hud-corner jv-hud-tl");
    var tlDot = el("span", "jv-blink", "\u25CF");
    tl.appendChild(tlDot);
    tl.appendChild(doc.createTextNode(" SYS//ONLINE \u00B7 GRID//STABLE"));
    var tr = el("div", "jv-hud-corner jv-hud-tr");
    var bl = el("div", "jv-hud-corner jv-hud-bl");
    var br = el("div", "jv-hud-corner jv-hud-br");
    var t0 = Date.now();
    function pad(n) { return (n < 10 ? "0" : "") + n; }
    function updateCorners() {
      var up = Math.floor((Date.now() - t0) / 1000);
      tr.textContent = "UPTIME T+" + pad(Math.floor(up / 3600)) + ":" + pad(Math.floor(up / 60) % 60) + ":" + pad(up % 60);
      var eat = "";
      try {
        eat = new Date().toLocaleTimeString("en-GB", { timeZone: "Africa/Nairobi", hour12: false });
      } catch (e) { eat = "--:--:--"; }
      bl.textContent = "KE \u00B7 EAT " + eat;
      br.textContent = "PARTICLES " + (mobile() ? "ECO" : "FULL") + " \u00B7 MOTION " + (reduced() ? "STATIC" : "LIVE");
    }
    updateCorners();
    window.setInterval(function () {
      if (!doc.hidden) updateCorners();
    }, 1000);
    [tl, tr, bl, br].forEach(function (n) {
      n.setAttribute("aria-hidden", "true");
      doc.body.appendChild(n);
    });
  }
}

/* ============================================================
   Targeting-ring cursor (desktop only)
   ============================================================ */
function initCursor() {
  if (reduced() || !desktopLike()) return;
  var cv = el("canvas", "jv-cursor");
  cv.setAttribute("aria-hidden", "true");
  var ctx = cv.getContext("2d");
  if (!ctx) return;
  doc.body.appendChild(cv);
  var W = 0, H = 0, DPR = 1;
  function resize() {
    W = window.innerWidth; H = window.innerHeight;
    DPR = Math.min(window.devicePixelRatio || 1, 2);
    if (W * H * DPR * DPR > 3.6e6) DPR = Math.sqrt(3.6e6 / (W * H));
    cv.width = Math.round(W * DPR); cv.height = Math.round(H * DPR);
    ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
  }
  resize();
  window.addEventListener("resize", resize);

  var cx = W / 2, cy = H / 2;
  var scale = 1, scaleT = 1;
  var trail = [];
  var pulses = [];
  var lastMove = 0;
  var inside = false;

  window.addEventListener("pointermove", function (e) {
    if (e.pointerType !== "mouse") return;
    input.mx = e.clientX; input.my = e.clientY;
    inside = true;
    lastMove = performance.now();
    var last = trail[trail.length - 1];
    if (!last || Math.abs(last.x - e.clientX) + Math.abs(last.y - e.clientY) > 3) {
      trail.push({ x: e.clientX, y: e.clientY, a: 0.5 });
      if (trail.length > 16) trail.shift();
    }
    var t = e.target;
    scaleT = (t && t.closest && t.closest("a,button,input,textarea,.matrix__chip")) ? 1.5 : 1;
  }, { passive: true });
  doc.addEventListener("pointerleave", function () { inside = false; });
  doc.addEventListener("pointerenter", function () { inside = true; });
  window.addEventListener("pointerdown", function (e) {
    if (e.pointerType !== "mouse") return;
    pulses.push({ x: e.clientX, y: e.clientY, r: 9, a: 0.55 });
    scaleT = 0.72;
    window.setTimeout(function () { scaleT = 1; }, 130);
  }, { passive: true });

  function draw(t, dt) {
    ctx.clearRect(0, 0, W, H);
    if (!inside && !trail.length && !pulses.length) return;
    var idle = clamp((performance.now() - lastMove - 2200) / 700, 0, 1);
    var master = (inside ? 1 : 0) * (1 - idle);

    /* glow trail */
    for (var i = trail.length - 1; i >= 0; i--) {
      var p = trail[i];
      p.a *= 0.90;
      if (p.a < 0.02) { trail.splice(i, 1); continue; }
      ctx.globalAlpha = p.a;
      var s = 10 + p.a * 14;
      ctx.drawImage(SPR_VIOLET, p.x - s / 2, p.y - s / 2, s, s);
    }
    ctx.globalAlpha = 1;

    /* click pulses */
    for (var j = pulses.length - 1; j >= 0; j--) {
      var pu = pulses[j];
      pu.r += dt * 0.11;
      pu.a -= dt * 0.0016;
      if (pu.a <= 0) { pulses.splice(j, 1); continue; }
      ctx.strokeStyle = "rgba(190,245,255," + pu.a.toFixed(3) + ")";
      ctx.lineWidth = 1.4;
      ctx.beginPath(); ctx.arc(pu.x, pu.y, pu.r, 0, 6.2832); ctx.stroke();
    }

    /* targeting ring (lerped) */
    cx += (input.mx - cx) * 0.22;
    cy += (input.my - cy) * 0.22;
    scale += (scaleT - scale) * 0.18;
    if (master <= 0.01) return;
    ctx.globalAlpha = master;
    var r = 14 * scale;
    ctx.strokeStyle = "rgba(0,229,255,0.85)";
    ctx.lineWidth = 1.2;
    ctx.beginPath(); ctx.arc(cx, cy, r, 0, 6.2832); ctx.stroke();
    /* rotating ticks */
    var rot = t * 0.0011;
    ctx.strokeStyle = "rgba(190,245,255,0.9)";
    for (var k = 0; k < 4; k++) {
      var a = rot + k * Math.PI / 2;
      ctx.beginPath();
      ctx.moveTo(cx + Math.cos(a) * (r + 4), cy + Math.sin(a) * (r + 4));
      ctx.lineTo(cx + Math.cos(a) * (r + 9), cy + Math.sin(a) * (r + 9));
      ctx.stroke();
    }
    /* hover: dashed counter-rotating outer ring */
    if (scale > 1.12) {
      ctx.save();
      ctx.setLineDash([3, 6]);
      ctx.strokeStyle = "rgba(217,70,239,0.85)";
      ctx.beginPath(); ctx.arc(cx, cy, r + 9, -rot * 1.4, -rot * 1.4 + 6.2832); ctx.stroke();
      ctx.restore();
    }
    /* center dot */
    ctx.fillStyle = "rgba(190,245,255,0.95)";
    ctx.beginPath(); ctx.arc(cx, cy, 1.4, 0, 6.2832); ctx.fill();
    ctx.globalAlpha = 1;
  }
  addTask(draw);
}

/* ============================================================
   Magnetic hover
   ============================================================ */
function initMagnetic() {
  if (reduced() || !desktopLike()) return;
  var targets = qsa(".btn, .plink, .nav__brand, .nav__toggle, .edu-card__link");
  targets.forEach(function (t) {
    t.classList.add("jv-magnet");
    var raf = 0;
    t.addEventListener("pointermove", function (e) {
      if (e.pointerType !== "mouse") return;
      if (raf) return;
      raf = window.requestAnimationFrame(function () {
        raf = 0;
        var r = t.getBoundingClientRect();
        var dx = e.clientX - (r.left + r.width / 2);
        var dy = e.clientY - (r.top + r.height / 2);
        t.style.setProperty("--mx", clamp(dx * 0.28, -7, 7).toFixed(2) + "px");
        t.style.setProperty("--my", clamp(dy * 0.28, -7, 7).toFixed(2) + "px");
      });
    });
    t.addEventListener("pointerleave", function () {
      t.style.setProperty("--mx", "0px");
      t.style.setProperty("--my", "0px");
    });
  });
}

/* ============================================================
   Materialize flash on reveal
   ============================================================ */
function initFlash() {
  if (reduced() || !("IntersectionObserver" in window)) return;
  var cards = qsa(".panel, .project-card, .stat, .edu-card, .facts, .contact-card, .timeline__card, .form, .skill-detail, .foundation, .skills__group");
  if (!cards.length) return;
  var io = new IntersectionObserver(function (entries) {
    entries.forEach(function (en) {
      if (!en.isIntersecting) return;
      var node = en.target;
      io.unobserve(node);
      node.classList.add("jv-flash");
      node.addEventListener("animationend", function h(ev) {
        if (ev.animationName === "jvFlash") node.classList.remove("jv-flash");
      });
    });
  }, { threshold: 0.15 });
  cards.forEach(function (c) { io.observe(c); });
}

/* ============================================================
   Data phase: constellation + reactor + gauges
   (runs after the skills matrix is positioned and the GitHub
   snapshot has rendered)
   ============================================================ */
function initConstellation() {
  var matrix = qs(".matrix");
  if (!matrix) return;
  var cv = el("canvas", "jv-constellation");
  cv.setAttribute("aria-hidden", "true");
  var ctx = cv.getContext("2d");
  if (!ctx) return;
  matrix.insertBefore(cv, matrix.firstChild);

  var chips = qsa(".matrix__chip", matrix);
  if (!chips.length) return;
  var nodes = chips.map(function (c) {
    return {
      xp: parseFloat(c.style.left) || 50,
      yp: parseFloat(c.style.top) || 50,
      ring: c.getAttribute("data-ring") || "plat",
      ph: Math.random() * 6.28
    };
  });
  var ringColor = { lang: "0,229,255", fw: "217,70,239", plat: "156,163,175" };
  var ringOrder = ["lang", "fw", "plat"];

  /* group indices by ring, in DOM order */
  var groups = { lang: [], fw: [], plat: [] };
  nodes.forEach(function (n, i) { (groups[n.ring] || groups.plat).push(i); });

  /* edges: ring polygons + deterministic cross-ring bridges */
  var polyEdges = { lang: [], fw: [], plat: [] };
  ringOrder.forEach(function (rk) {
    var g = groups[rk], n = g.length;
    for (var i = 0; i < n; i++) polyEdges[rk].push([g[i], g[(i + 1) % n]]);
  });
  var bridges = [];
  groups.lang.forEach(function (li, i) {
    if (groups.fw.length) bridges.push([li, groups.fw[(i * 3 + 1) % groups.fw.length]]);
  });
  groups.fw.forEach(function (fi, j) {
    if (j % 2 === 0 && groups.plat.length) bridges.push([fi, groups.plat[(j * 5 + 2) % groups.plat.length]]);
  });

  var W = 0, H = 0, DPR = 1;
  function resize() {
    W = matrix.clientWidth; H = matrix.clientHeight;
    if (!W || !H) return false;
    DPR = Math.min(window.devicePixelRatio || 1, 2);
    cv.width = Math.round(W * DPR); cv.height = Math.round(H * DPR);
    ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
    return true;
  }

  var hi = -1;
  chips.forEach(function (c, i) {
    function on() { hi = i; }
    function off() { if (hi === i) hi = -1; }
    c.addEventListener("mouseenter", on);
    c.addEventListener("focus", on);
    c.addEventListener("mouseleave", off);
    c.addEventListener("blur", off);
  });

  /* energy packets travelling core->chip */
  var packets = [];
  var packetTimer = 0;

  function pos(i) {
    return { x: (nodes[i].xp / 100) * W, y: (nodes[i].yp / 100) * H };
  }

  function drawLinks(t, animated) {
    var core = { x: W / 2, y: H / 2 };
    ctx.lineWidth = 1;
    /* faint core spokes */
    for (var i = 0; i < nodes.length; i++) {
      var p = pos(i);
      var hot = i === hi;
      ctx.strokeStyle = "rgba(" + ringColor[nodes[i].ring] + "," + (hot ? 0.4 : 0.07) + ")";
      ctx.beginPath(); ctx.moveTo(core.x, core.y); ctx.lineTo(p.x, p.y); ctx.stroke();
    }
    /* ring polygons */
    ringOrder.forEach(function (rk) {
      var n = polyEdges[rk].length;
      polyEdges[rk].forEach(function (edge, ei) {
        var a = pos(edge[0]), b = pos(edge[1]);
        var hot = edge[0] === hi || edge[1] === hi;
        ctx.strokeStyle = "rgba(" + ringColor[rk] + "," + (hot ? 0.65 : 0.2) + ")";
        ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke();
        if (!animated) return;
        /* travelling pulse: two per ring */
        for (var k = 0; k < 2; k++) {
          var prog = ((t * (rk === "lang" ? 0.00016 : rk === "fw" ? 0.00012 : 0.00009) + k * 0.5) % 1) * n;
          if (Math.floor(prog) === ei) {
            var f = prog - ei;
            var px = a.x + (b.x - a.x) * f, py = a.y + (b.y - a.y) * f;
            ctx.globalAlpha = 0.85;
            ctx.drawImage(SPR_ICE, px - 7, py - 7, 14, 14);
            ctx.globalAlpha = 1;
          }
        }
      });
    });
    /* bridges */
    bridges.forEach(function (edge) {
      var a = pos(edge[0]), b = pos(edge[1]);
      var hot = edge[0] === hi || edge[1] === hi;
      ctx.strokeStyle = "rgba(190,245,255," + (hot ? 0.4 : 0.08) + ")";
      ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke();
    });
  }

  function drawNodes(t) {
    for (var i = 0; i < nodes.length; i++) {
      var n = nodes[i], p = pos(i);
      var breathe = 1 + 0.16 * Math.sin(t * 0.002 + n.ph);
      var s = (i === hi ? 34 : 24) * breathe;
      ctx.globalAlpha = i === hi ? 0.95 : 0.5;
      ctx.drawImage(n.ring === "fw" ? SPR_VIOLET : SPR_CYAN, p.x - s / 2, p.y - s / 2, s, s);
    }
    ctx.globalAlpha = 1;
  }

  function drawPackets(t, dt) {
    packetTimer -= dt;
    if (packetTimer <= 0) {
      packetTimer = 800 + Math.random() * 1400;
      packets.push({ i: (Math.random() * nodes.length) | 0, p: 0 });
      if (packets.length > 4) packets.shift();
    }
    var core = { x: W / 2, y: H / 2 };
    for (var j = packets.length - 1; j >= 0; j--) {
      var pk = packets[j];
      pk.p += dt / 750;
      if (pk.p >= 1) { packets.splice(j, 1); continue; }
      var p = pos(pk.i);
      var x = core.x + (p.x - core.x) * pk.p;
      var y = core.y + (p.y - core.y) * pk.p;
      ctx.globalAlpha = 0.9 * (1 - pk.p * 0.4);
      ctx.drawImage(SPR_ICE, x - 8, y - 8, 16, 16);
      ctx.globalAlpha = 1;
    }
  }

  function draw(t, dt) {
    if (!W || !H) { if (!resize()) return; }
    ctx.clearRect(0, 0, W, H);
    drawLinks(t, true);
    drawPackets(t, dt);
    drawNodes(t);
  }

  function drawStatic() {
    if (!resize()) return;
    ctx.clearRect(0, 0, W, H);
    drawLinks(0, false);
    drawNodes(0);
  }

  var task = null;
  if (!reduced()) task = addTask(draw);

  /* pause offscreen */
  if ("IntersectionObserver" in window) {
    var wrap = qs(".matrix-wrap") || matrix;
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (task) task.active = en.isIntersecting;
        if (en.isIntersecting && reduced()) drawStatic();
      });
    }, { threshold: 0.05 });
    io.observe(wrap);
  }

  if (reduced()) drawStatic();
  var rsid = 0;
  window.addEventListener("resize", function () {
    window.clearTimeout(rsid);
    rsid = window.setTimeout(function () {
      if (resize() && reduced()) drawStatic();
    }, 160);
  });
}

function initReactor() {
  var heat = qs("#heatmap");
  var wrap = qs("#heatmap-wrap");
  if (heat && wrap) {
    /* radar-style sweep across the reactor grid, paused offscreen */
    var sweep = el("div", "jv-reactor-sweep");
    sweep.setAttribute("aria-hidden", "true");
    wrap.appendChild(sweep);
    var visible = false;
    if ("IntersectionObserver" in window) {
      var io = new IntersectionObserver(function (entries) {
        entries.forEach(function (en) {
          visible = en.isIntersecting;
          if (visible && !reduced()) sweep.classList.add("jv-live");
          else sweep.classList.remove("jv-live");
        });
      }, { threshold: 0.15 });
      io.observe(wrap);
    }
    /* random reactor zaps on hot cells */
    if (!reduced()) {
      var cells = qsa('.heatmap__cell[data-level="3"], .heatmap__cell[data-level="4"]', heat);
      (function zapLoop() {
        window.setTimeout(function () {
          if (visible && !doc.hidden && cells.length) {
            var c = cells[(Math.random() * cells.length) | 0];
            c.classList.remove("jv-zap");
            void c.offsetWidth; /* restart animation */
            c.classList.add("jv-zap");
            window.setTimeout(function () { c.classList.remove("jv-zap"); }, 700);
          }
          zapLoop();
        }, 1200 + Math.random() * 2600);
      })();
    }
  }

  /* charge gauges around stat icons */
  var icons = qsa(".stat__icon");
  if (icons.length) {
    var NS = "http://www.w3.org/2000/svg";
    icons.forEach(function (icon) {
      var svg = doc.createElementNS(NS, "svg");
      svg.setAttribute("viewBox", "0 0 100 100");
      svg.setAttribute("aria-hidden", "true");
      svg.setAttribute("class", "jv-ring");
      var track = doc.createElementNS(NS, "circle");
      track.setAttribute("cx", "50"); track.setAttribute("cy", "50"); track.setAttribute("r", "46");
      track.setAttribute("pathLength", "100");
      track.setAttribute("class", "jv-ring__track");
      var prog = doc.createElementNS(NS, "circle");
      prog.setAttribute("cx", "50"); prog.setAttribute("cy", "50"); prog.setAttribute("r", "46");
      prog.setAttribute("pathLength", "100");
      prog.setAttribute("class", "jv-ring__prog");
      svg.appendChild(track); svg.appendChild(prog);
      icon.appendChild(svg);

      function charge() {
        if (reduced()) { prog.style.strokeDashoffset = "6"; return; }
        var start = 0;
        function f(t) {
          if (!start) start = t;
          var p = Math.min(1, (t - start) / 1100);
          var eased = 1 - Math.pow(1 - p, 3);
          prog.style.strokeDashoffset = String(100 - 94 * eased);
          if (p < 1) window.requestAnimationFrame(f);
        }
        window.requestAnimationFrame(f);
      }
      if ("IntersectionObserver" in window) {
        var sio = new IntersectionObserver(function (entries) {
          entries.forEach(function (en) {
            if (en.isIntersecting) { sio.unobserve(en.target); charge(); }
          });
        }, { threshold: 0.5 });
        sio.observe(icon);
      } else {
        charge();
      }
    });
  }
}

/* ============================================================
   Phase entry points
   ============================================================ */
var phase1Done = false;
var phase2Done = false;

export function initJarvis() {
  if (phase1Done) return;
  phase1Done = true;
  doc.documentElement.classList.add("jv-on");
  var sceneInfo = null;
  try { sceneInfo = initBackground(); } catch (e) { failSoft(e); }
  try { initOverlays(); } catch (e2) { /* decorative */ }
  try { initBoot(sceneInfo); } catch (e3) { failSoft(e3); }
  try { initDecode(); } catch (e4) { /* decorative */ }
  try { initCursor(); } catch (e5) { /* decorative */ }
  try { initMagnetic(); } catch (e6) { /* decorative */ }
  try { initFlash(); } catch (e7) { /* decorative */ }
}

export function initJarvisData() {
  if (phase2Done) return;
  phase2Done = true;
  try { initConstellation(); } catch (e8) { /* decorative */ }
  try { initReactor(); } catch (e9) { /* decorative */ }
}
