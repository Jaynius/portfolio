/* ==========================================================================
   BRA-84 v4 — "vivify" engine. Ambient life + deep interactivity layered
   over the v3 cockpit. Rules:
   - Every displayed number stays REAL (v3-rendered facts/github snapshot).
   - Ambient motion is decorative. The only added counters are session-
     local and labeled as such (no fake system telemetry).
   - prefers-reduced-motion: nothing here starts (JS gate) and the CSS
     gate kills every v4 effect; the static page stays fully operable.
   - Looping animation is transform/opacity only; one-shot draw-ins finish
     deterministically at the real values.
   - The rAF loop fully cancels while the tab is hidden (visibilitychange).
   ========================================================================== */
(() => {
  "use strict";
  const RMQ = matchMedia("(prefers-reduced-motion: reduce)");
  const FINE = matchMedia("(pointer: fine)");
  let RM = RMQ.matches;
  if (RMQ.addEventListener) RMQ.addEventListener("change", () => { RM = RMQ.matches; });

  const $ = (s, r) => (r || document).querySelector(s);
  const $$ = (s, r) => Array.prototype.slice.call((r || document).querySelectorAll(s));
  const root = document.documentElement;
  const mk = (tag, cls, parent) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (parent) parent.appendChild(n);
    return n;
  };

  const stats = {
    rm: RM, booted: false, frames: 0, fps: 0,
    particles: 0, particleCap: 0, packets: 0, hidden: false, paletteOpen: false,
    layers: {}, startedAt: performance.now()
  };
  window.__vivify = stats;

  /* ------------------------------------------------------------------ *
   * decode (scramble -> real text, byte-exact final)
   * ------------------------------------------------------------------ */
  const GLYPHS = "▓▒░█<>/|=+*#01JRSV";
  function decodeInto(el, finalText, dur) {
    if (!el || finalText == null) return;
    if (RM) { el.textContent = finalText; return; }
    if (el.__vdec) cancelAnimationFrame(el.__vdec);
    const t0 = performance.now(), n = finalText.length, D = dur || 420;
    const frame = (t) => {
      const p = Math.min(1, (t - t0) / D);
      const solved = Math.floor(p * n);
      let out = finalText.slice(0, solved);
      for (let i = solved; i < n; i++)
        out += finalText[i] === " " ? " " : GLYPHS[(Math.random() * GLYPHS.length) | 0];
      el.textContent = out;
      if (p < 1) el.__vdec = requestAnimationFrame(frame);
      else { el.textContent = finalText; el.__vdec = 0; }
    };
    el.__vdec = requestAnimationFrame(frame);
  }

  /* ------------------------------------------------------------------ *
   * ambient field: particle canvas + drifting grid (behind cockpit)
   * ------------------------------------------------------------------ */
  let fx = null, canvas = null, ctx = null, CW = 0, CH = 0, DPR = 1;
  if (!RM) {
    fx = mk("div", null, document.body);
    fx.id = "v-fx";
    fx.setAttribute("aria-hidden", "true");
    canvas = mk("canvas", null, fx);
    const grid = mk("div", null, fx);
    grid.id = "v-grid";
    const scan = mk("div", null, document.body);
    scan.id = "v-scan";
    scan.setAttribute("aria-hidden", "true");
  }
  let parts = [];
  function newPart() {
    const r = Math.random();
    const hue = r < .62 ? "34,211,238" : r < .85 ? "59,130,246" : "217,70,239";
    return {
      x: Math.random() * CW, y: Math.random() * CH,
      r: .6 + Math.random() * 1.5, vy: -(4 + Math.random() * 10),
      ph: Math.random() * 6.28, sp: .2 + Math.random() * .6,
      a: .14 + Math.random() * .34, hue
    };
  }
  function sizeCanvas() {
    if (!canvas) return;
    DPR = Math.min(2, window.devicePixelRatio || 1);
    CW = innerWidth + 48; CH = innerHeight + 48;
    canvas.width = Math.round(CW * DPR);
    canvas.height = Math.round(CH * DPR);
    canvas.style.width = CW + "px";
    canvas.style.height = CH + "px";
    ctx = canvas.getContext("2d");
    ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
    const cap = innerWidth > 1024 ? 64 : innerWidth > 640 ? 40 : 24;
    stats.particleCap = cap;
    while (parts.length < cap) parts.push(newPart());
    if (parts.length > cap) parts = parts.slice(0, cap);
    stats.particles = parts.length;
  }

  /* ------------------------------------------------------------------ *
   * map extras: radar sweep, arc reactor (+flare), energy packets
   * ------------------------------------------------------------------ */
  const mapBody = $("#map-body");
  let flare = null, BW = 0, BH = 0;
  const pkts = [];
  if (!RM && mapBody) {
    const radarw = mk("div", "v-radarw", mapBody);
    mk("div", "v-radar", radarw);
    const reactorw = mk("div", "v-reactorw", mapBody);
    mk("div", "v-reactor", reactorw);
    mk("div", "v-reactor-glow", reactorw);
    flare = mk("div", "v-flare", reactorw);
    $$(".map__routes line", mapBody).forEach((ln, i) => {
      const s = mk("span", "v-pkt" + (ln.classList.contains("route--mag") ? " v-pkt--mag" : ""), mapBody);
      s.setAttribute("aria-hidden", "true");
      pkts.push({
        el: s,
        x1: +ln.getAttribute("x1"), y1: +ln.getAttribute("y1"),
        x2: +ln.getAttribute("x2"), y2: +ln.getAttribute("y2"),
        t: Math.random(), sp: .16 + Math.random() * .10,
        dir: i % 3 === 2 ? -1 : 1
      });
    });
    stats.packets = pkts.length;
  }
  function sizeMap() {
    if (!mapBody) return;
    const r = mapBody.getBoundingClientRect();
    BW = r.width; BH = r.height;
  }

  /* ------------------------------------------------------------------ *
   * v5: 3D wireframe hero hologram — slow turntable, additive cyan.
   * Desktop only (disabled under 1024px + reduced-motion). Drawn in the
   * main rAF loop so it pauses with the tab. No fabricated values.
   * ------------------------------------------------------------------ */
  let holo = null, hctx = null, HW = 0, HH = 0, hA = 0, hB = 0;
  const ICO = (() => {
    const t = (1 + Math.sqrt(5)) / 2;
    const raw = [[-1,t,0],[1,t,0],[-1,-t,0],[1,-t,0],[0,-1,t],[0,1,t],
      [0,-1,-t],[0,1,-t],[t,0,-1],[t,0,1],[-t,0,-1],[-t,0,1]];
    const v = raw.map(p => { const l = Math.hypot(p[0],p[1],p[2]); return [p[0]/l,p[1]/l,p[2]/l]; });
    let dd = 1e9;
    for (let i=0;i<12;i++) for (let j=i+1;j<12;j++) dd = Math.min(dd, Math.hypot(v[i][0]-v[j][0],v[i][1]-v[j][1],v[i][2]-v[j][2]));
    const e = [];
    for (let i=0;i<12;i++) for (let j=i+1;j<12;j++) if (Math.hypot(v[i][0]-v[j][0],v[i][1]-v[j][1],v[i][2]-v[j][2]) < dd*1.001) e.push([i,j]);
    return { v, e };
  })();
  const TOR = (() => {
    const NU = 20, NV = 8, pts = [], seg = [];
    for (let i=0;i<NU;i++) for (let j=0;j<NV;j++){
      const u = i/NU*6.283, v = j/NV*6.283, c = Math.cos(v)*0.52;
      pts.push([(1.5+c)*Math.cos(u), (1.5+c)*Math.sin(u), Math.sin(v)*0.52]);
    }
    for (let i=0;i<NU;i++) for (let j=0;j<NV;j++){
      const a=i*NV+j; seg.push([a, i*NV+(j+1)%NV], [a, ((i+1)%NU)*NV+j]);
    }
    return { pts, seg };
  })();
  function rot3(p, ax, ay) {
    let x=p[0], y=p[1], z=p[2];
    let c=Math.cos(ax), s=Math.sin(ax); const y1=y*c-z*s, z1=y*s+z*c;
    c=Math.cos(ay); s=Math.sin(ay); return [x*c+z1*s, y1, -x*s+z1*c];
  }
  function sizeHolo() {
    if (!holo) return;
    const on = innerWidth > 1024 && !RM;
    holo.style.display = on ? "" : "none";
    if (!on) return;
    const r = mapBody.getBoundingClientRect();
    const S = Math.max(140, Math.min(r.width, r.height) * 0.58);
    holo.style.width = S + "px"; holo.style.height = S + "px";
    holo.width = Math.round(S * DPR); holo.height = Math.round(S * DPR);
    hctx.setTransform(DPR,0,0,DPR,0,0); HW = S; HH = S;
  }
  function drawHolo() {
    if (!hctx || !HW) return;
    hA += 0.0032; hB -= 0.0058;
    const cx = HW/2, cy = HH/2, sc = HW*0.165, fov = 4;
    hctx.clearRect(0,0,HW,HH);
    hctx.globalCompositeOperation = "lighter";
    const pr = p => { const f = fov/(fov+p[2]); return [cx+p[0]*sc*f, cy+p[1]*sc*f, p[2]]; };
    const tp = TOR.pts.map(p => pr(rot3(p, 0.52, hA)));
    hctx.lineWidth = 1;
    for (const s of TOR.seg){
      const A=tp[s[0]], B=tp[s[1]], d=(A[2]+B[2])/2;
      hctx.strokeStyle = "rgba(34,211,238," + (0.05 + 0.20*Math.max(0,1-(d+1.5)/3)).toFixed(3) + ")";
      hctx.beginPath(); hctx.moveTo(A[0],A[1]); hctx.lineTo(B[0],B[1]); hctx.stroke();
    }
    const ip = ICO.v.map(p => pr(rot3([p[0]*0.6,p[1]*0.6,p[2]*0.6], -hB*0.7, hB)));
    hctx.lineWidth = 1.2;
    for (const s of ICO.e){
      const A=ip[s[0]], B=ip[s[1]], d=(A[2]+B[2])/2;
      hctx.strokeStyle = "rgba(150,245,255," + (0.10 + 0.40*Math.max(0,1-(d+0.6)/1.2)).toFixed(3) + ")";
      hctx.beginPath(); hctx.moveTo(A[0],A[1]); hctx.lineTo(B[0],B[1]); hctx.stroke();
    }
    hctx.globalCompositeOperation = "source-over";
  }
  if (!RM && mapBody && innerWidth > 1024) {
    holo = mk("canvas", "v-holo", mapBody);
    holo.setAttribute("aria-hidden", "true");
    hctx = holo.getContext("2d");
  }

  /* ------------------------------------------------------------------ *
   * live readouts: session uptime (labeled) + real feed ticker
   * ------------------------------------------------------------------ */
  const sysEl = $(".rail__sys");
  let upEl = null;
  const up0 = Date.now();
  if (sysEl) {
    upEl = mk("span", "rail__up", sysEl);
    upEl.id = "v-up";
    upEl.title = "Session-local uptime (this tab) — decorative, not system telemetry";
    upEl.textContent = "T+00:00:00";
    const fmtUp = () => {
      const s = Math.floor((Date.now() - up0) / 1000);
      const h = String(Math.floor(s / 3600)).padStart(2, "0");
      const m = String(Math.floor((s % 3600) / 60)).padStart(2, "0");
      const x = String(s % 60).padStart(2, "0");
      return "T+" + h + ":" + m + ":" + x;
    };
    setInterval(() => { upEl.textContent = fmtUp(); }, 1000);
  }
  let tickEl = null, tickTxt = null, tickIdx = 0;
  const tickItems = $$(".feed-row")
    .map(r => (r.getAttribute("aria-label") || "").replace(/\s+/g, " ").trim())
    .filter(Boolean).slice(0, 6);
  if (mapBody) {
    tickEl = mk("div", null, mapBody);
    tickEl.id = "v-ticker";
    tickEl.setAttribute("aria-hidden", "true");
    mk("span", "v-live", tickEl);
    tickTxt = mk("span", null, tickEl);
    if (tickItems.length) {
      tickTxt.textContent = "LIVE // " + tickItems[0].toUpperCase();
      if (!RM) setInterval(() => {
        if (document.hidden || RM) return;
        tickIdx = (tickIdx + 1) % tickItems.length;
        decodeInto(tickTxt, "LIVE // " + tickItems[tickIdx].toUpperCase(), 380);
      }, 4500);
    }
  }

  /* ------------------------------------------------------------------ *
   * boot power-on: panels ignite in sequence when the boot lifts
   * ------------------------------------------------------------------ */
  let booted = false;
  let drew = false; // must exist before ignite() can run synchronously (RM / no-boot path)
  function ignite() {
    if (booted) return;
    booted = true; stats.booted = true;
    $$(".panel").forEach((p, i) => p.style.setProperty("--v-i", String(Math.min(i, 12))));
    root.classList.add("v-on");
    setTimeout(() => root.classList.add("v-done"), 2400);
    runDrawIns();
  }
  const bootEl = $("#boot");
  if (RM || !bootEl) {
    ignite(); // v3 kills the boot itself under RM; panels are instantly visible
  } else {
    let gone = false;
    const ob = new MutationObserver(() => {
      if (bootEl.classList.contains("is-done") || !bootEl.isConnected) {
        if (!gone) { gone = true; ob.disconnect(); ignite(); }
      }
    });
    ob.observe(bootEl, { attributes: true, childList: true });
    setTimeout(() => { if (!booted) { ob.disconnect(); ignite(); } }, 2600); // safety
  }

  /* ------------------------------------------------------------------ *
   * one-shot draw-ins: KPI roll-ups, sparkline/area traces, ring + dial
   * arc draws, meter/bar growth, donut sweep, gauge fills, heatmap flash
   * (all land byte-exact on the real values)
   * ------------------------------------------------------------------ */
  function runDrawIns() {
    if (drew || RM) return;
    drew = true;
    // KPI numbers roll up to the real snapshot values
    $$(".kpi__num").forEach((n, i) => {
      const v = parseInt(n.textContent, 10);
      if (!isFinite(v) || v <= 0) return;
      const t0 = performance.now(), dur = 900, delay = i * 110;
      const frame = (t) => {
        const p = Math.max(0, Math.min(1, (t - t0 - delay) / dur));
        if (p === 0) n.textContent = "0";
        else {
          const e = 1 - Math.pow(1 - p, 3);
          n.textContent = String(Math.round(v * e));
        }
        if (p < 1) requestAnimationFrame(frame);
        else n.textContent = String(v);
      };
      requestAnimationFrame(frame);
    });
    const trace = (el, len, delay) => {
      el.style.strokeDasharray = len + " " + len;
      const a = el.animate(
        [{ strokeDashoffset: len }, { strokeDashoffset: 0 }],
        { duration: 1100, delay: delay, easing: "cubic-bezier(.3,.7,.3,1)", fill: "backwards" }
      );
      a.onfinish = () => { el.style.strokeDasharray = ""; el.style.strokeDashoffset = ""; };
    };
    $$(".kpi__spark polyline").forEach((pl, i) => {
      const pts = (pl.getAttribute("points") || "").trim().split(/\s+/)
        .map(p => p.split(",").map(Number));
      let L = 0;
      for (let k = 1; k < pts.length; k++)
        L += Math.hypot(pts[k][0] - pts[k - 1][0], pts[k][1] - pts[k - 1][1]);
      if (L > 0) trace(pl, L, i * 120);
    });
    const al = $(".area__line");
    if (al && al.getTotalLength) {
      try { trace(al, al.getTotalLength(), 250); } catch (e) { /* ignore */ }
    }
    const af = $(".area__fill");
    if (af) af.animate([{ opacity: 0 }, { opacity: 1 }],
      { duration: 1300, delay: 300, fill: "backwards" });
    const dashFrom = (el, r, delay, dur) => {
      const circ = 2 * Math.PI * r;
      const to = parseFloat(getComputedStyle(el).strokeDashoffset);
      if (!isFinite(to)) return;
      el.animate([{ strokeDashoffset: circ }, { strokeDashoffset: to }],
        { duration: dur, delay: delay, easing: "cubic-bezier(.3,.7,.3,1)", fill: "backwards" });
    };
    $$(".dial__arc-fg").forEach((c, i) => dashFrom(c, 8, i * 70, 900));
    const ring = $(".ring__fg");
    if (ring) dashFrom(ring, 30, 200, 1100);
    $$(".meter__fill, .bar-row__fill").forEach((f, i) => {
      f.animate([{ transform: "scaleX(0)" }, { transform: "scaleX(1)" }],
        { duration: 750, delay: 150 + i * 90, easing: "cubic-bezier(.3,.7,.3,1)", fill: "backwards" });
    });
    const donut = $(".chart__donut");
    if (donut) donut.animate(
      [{ opacity: 0, transform: "scale(.94)" }, { opacity: 1, transform: "scale(1)" }],
      { duration: 900, delay: 350, easing: "cubic-bezier(.3,.7,.3,1)", fill: "backwards" });
    // skill gauges: registered --p transitions from 0 to the real depth
    $$(".sk-gauge").forEach((g, i) => {
      g.style.setProperty("--p", "0%");
      void g.offsetWidth;
      setTimeout(() => g.style.removeProperty("--p"), 60 + i * 90);
    });
  }

  /* ------------------------------------------------------------------ *
   * dials: rotary spin + open-state glow; click pulse on all controls
   * ------------------------------------------------------------------ */
  const dialRot = new Map();
  function ping(el, mag) {
    if (RM) return;
    const p = mk("span", "v-ping" + (mag ? " v-ping--mag" : ""), el);
    requestAnimationFrame(() => p.classList.add("go"));
    setTimeout(() => p.remove(), 700);
  }
  $$(".dial").forEach(d => {
    d.addEventListener("click", () => {
      if (RM) return;
      const arc = $(".dial__arc", d);
      if (!arc) return;
      const r = (dialRot.get(d) || 0) + 150;
      dialRot.set(d, r);
      arc.style.transform = "rotate(" + r + "deg)";
    });
  });
  $$("button.dial, button.kpi, button.node, button.dock-n, button.meter, .pj-card, .co-card").forEach(el => {
    el.addEventListener("click", () =>
      ping(el, el.classList.contains("node--pj") || el.classList.contains("dock-n--pj")));
  });
  const dialEls = $$(".dial");
  const dio = new MutationObserver(() => {
    dialEls.forEach(d =>
      d.classList.toggle("is-on", d.getAttribute("aria-expanded") === "true"));
  });
  dialEls.forEach(d => dio.observe(d, { attributes: true, attributeFilter: ["aria-expanded"] }));

  /* ------------------------------------------------------------------ *
   * panel materialization: glitch flicker + scan sweep + heading decode
   * ------------------------------------------------------------------ */
  function onPanelOpen(p) {
    if (RM) return;
    const px = $(".v-px", p);
    if (px) { px.classList.remove("go"); void px.offsetWidth; px.classList.add("go"); }
    p.classList.remove("v-flash"); void p.offsetWidth; p.classList.add("v-flash");
    const h = $(".dp__name", p) || $("h3", p) || $(".panel__t", p);
    if (h && h.textContent) decodeInto(h, h.textContent, 460);
    if (p.dataset && p.dataset.area === "github") {
      const hm = $('svg[role="img"]', p);
      if (hm && hm.parentElement) {
        let hx = $(".v-heat", hm.parentElement);
        if (!hx) {
          hx = mk("div", "v-heat", hm.parentElement);
          hx.setAttribute("aria-hidden", "true");
          if (getComputedStyle(hm.parentElement).position === "static")
            hm.parentElement.style.position = "relative";
        }
        hx.classList.remove("go"); void hx.offsetWidth; hx.classList.add("go");
      }
    }
  }
  $$(".deck-panel").forEach(p => {
    const px = mk("div", "v-px", p);
    px.setAttribute("aria-hidden", "true");
    // guard: only react to the is-active TRANSITION — onPanelOpen itself
    // mutates classes (v-flash), which would otherwise re-trigger this
    // observer into an endless microtask loop
    p.__wasActive = p.classList.contains("is-active");
    const po = new MutationObserver(() => {
      const now = p.classList.contains("is-active");
      const was = p.__wasActive;
      p.__wasActive = now;
      if (now && !was) onPanelOpen(p);
    });
    po.observe(p, { attributes: true, attributeFilter: ["class"] });
  });

  /* ------------------------------------------------------------------ *
   * tooltip decode-in (resolves byte-exact to the real label)
   * ------------------------------------------------------------------ */
  const tip = $("#map-tip");
  if (tip) {
    const to = new MutationObserver(() => {
      if (tip.hidden || RM) return;
      const body = $("#map-tip-body");
      if (!body) return;
      const lines = Array.prototype.slice.call(body.children);
      lines.forEach((c, i) => c.style.setProperty("--v-i", String(i)));
      body.classList.remove("v-tip-in"); void body.offsetWidth;
      body.classList.add("v-tip-in", "go");
      const name = $(".map__tip-n", body);
      if (name && name.textContent) decodeInto(name, name.textContent, 420);
    });
    to.observe(tip, { attributes: true, attributeFilter: ["hidden"] });
  }

  /* ------------------------------------------------------------------ *
   * command palette (Ctrl/Cmd+K + visible button), fuzzy, keyboard nav
   * ------------------------------------------------------------------ */
  const veil = mk("div", null, document.body);
  veil.id = "v-pal-veil";
  veil.setAttribute("aria-hidden", "true");
  veil.hidden = true;
  const pal = mk("div", null, document.body);
  pal.id = "v-palette";
  pal.setAttribute("role", "dialog");
  pal.setAttribute("aria-label", "Command palette");
  pal.hidden = true;
  const phead = mk("div", null, pal);
  phead.id = "v-pal-head";
  mk("span", "v-pal-k", phead).textContent = "J.A.R.V.I.S. // COMMAND";
  const pin = mk("input", null, phead);
  pin.id = "v-pal-in";
  pin.type = "text";
  pin.placeholder = "Search sections, projects, companies, skills, repos…";
  pin.setAttribute("aria-label", "Command palette search");
  pin.autocomplete = "off";
  pin.spellcheck = false;
  const pempty = mk("div", null, pal);
  pempty.id = "v-pal-empty";
  pempty.hidden = true;
  pempty.textContent = "NO MATCH — TRY ANOTHER QUERY";
  const plist = mk("ul", null, pal);
  plist.id = "v-pal-list";
  plist.setAttribute("role", "listbox");

  const REG = [];
  const reg = (ic, label, hint, run) => REG.push({ ic: ic, label: label, hint: hint, run: run });
  [["about", "OPERATOR"], ["skills", "SKILLS"], ["experience", "EXPERIENCE"], ["education", "EDUCATION"],
   ["projects", "PROJECTS"], ["companies", "COMPANIES"], ["github", "GITHUB"], ["contact", "CONTACT"]
  ].forEach((a, i) => {
    const d = $('.dial[data-area="' + a[0] + '"]');
    if (d) reg("GO", "Go to " + a[1], String(i + 1), () => d.click());
  });
  $$(".pj-card").forEach(c => {
    const t = (c.querySelector(".pj-card__name") || {}).textContent || c.dataset.proj;
    reg("PJ", t.trim(), "PROJECT", () => c.click());
  });
  $$(".co-card").forEach(c => {
    const t = (c.querySelector(".co-card__name") || {}).textContent || c.dataset.co;
    reg("CO", t.trim(), "COMPANY", () => c.click());
  });
  $$(".tl-row").forEach(r => {
    const t = (r.getAttribute("aria-label") || "").replace(/\s+/g, " ").trim();
    if (!t) return;
    reg("TL", t, r.dataset.kind === "exp" ? "EXPERIENCE" : "EDUCATION", () => r.click());
  });
  $$(".gh-repo").forEach(r => {
    const t = (r.textContent || "").trim().slice(0, 48);
    if (!t) return;
    reg("REPO", t, "GITHUB", () => { const d = $('.dial[data-area="github"]'); if (d) d.click(); });
  });
  $$(".meter").forEach(m => {
    const t = m.dataset.skill || "skill";
    reg("SKILL", t, "PROFICIENCY", () => m.click());
  });
  $$(".sk-gauge").forEach(g => {
    const cat = g.closest(".sk-cat");
    const t = cat ? (cat.querySelector(".sk-cat__ttl b, b") || {}).textContent : null;
    if (t) reg("SKILL", "Cluster: " + t.trim(), "SKILLS", () => g.click());
  });
  $$(".kpi").forEach(k => {
    const t = (k.querySelector(".kpi__lbl") || {}).textContent;
    if (t) reg("KPI", t.trim(), "METRIC", () => k.click());
  });
  $$(".node").forEach(n => {
    const t = (n.getAttribute("aria-label") || "")
      .replace(", opens about panel", "").replace(", autonomous company", "")
      .replace(", project", "").toUpperCase().trim();
    if (t) reg("NODE", t, "MAP", () => n.click());
  });

  function fuzzy(q, text) {
    if (!q) return 1;
    q = q.toLowerCase();
    text = text.toLowerCase();
    if (text.indexOf(q) !== -1) return 1000 - text.indexOf(q);
    let qi = 0, score = 0, streak = 0;
    for (let i = 0; i < text.length && qi < q.length; i++) {
      if (text[i] === q[qi]) { qi++; streak++; score += 1 + streak * 2; }
      else streak = 0;
    }
    return qi === q.length ? score : -1;
  }
  let selIdx = -1, palOpen = false, invoker = null;
  function paintSel() {
    $$(".v-pal-item", plist).forEach((b, i) => b.classList.toggle("sel", i === selIdx));
    const s = $(".v-pal-item.sel", plist);
    if (s) s.scrollIntoView({ block: "nearest" });
  }
  function render() {
    const q = pin.value.trim();
    const items = REG
      .map((r, i) => [fuzzy(q, r.label + " " + r.hint), i])
      .filter(x => x[0] > 0)
      .sort((a, b) => b[0] - a[0])
      .slice(0, 12)
      .map(x => x[1]);
    plist.textContent = "";
    pempty.hidden = items.length > 0;
    selIdx = items.length ? 0 : -1;
    items.forEach(idx => {
      const r = REG[idx];
      const b = mk("button", "v-pal-item", mk("li", null, plist));
      b.type = "button";
      b.setAttribute("role", "option");
      mk("span", "v-pal-ic", b).textContent = r.ic;
      mk("span", null, b).textContent = r.label;
      mk("span", "v-pal-hint", b).textContent = r.hint;
      b.__run = r;
      b.addEventListener("click", () => choose(r));
    });
    paintSel();
  }
  function choose(r) {
    closePal();
    setTimeout(() => { try { r.run(); } catch (e) { /* ignore */ } }, 30);
  }
  function openPal() {
    if (palOpen) return;
    palOpen = true; stats.paletteOpen = true;
    invoker = document.activeElement;
    veil.hidden = false;
    pal.hidden = false;
    pin.value = "";
    render();
    // Focus on the frame AFTER the palette becomes visible: focusing an
    // element in the same frame it transitions display:none -> flex can be
    // dropped (first-paint quirk); the double-rAF lands on the next paint.
    requestAnimationFrame(() => {
      pal.classList.add("open");
      requestAnimationFrame(() => pin.focus({ preventScroll: true }));
    });
  }
  function closePal() {
    if (!palOpen) return;
    palOpen = false; stats.paletteOpen = false;
    pal.classList.remove("open");
    setTimeout(() => { veil.hidden = true; pal.hidden = true; }, RM ? 0 : 170);
    if (invoker && invoker.focus) invoker.focus({ preventScroll: true });
  }
  pin.addEventListener("input", render);
  pin.addEventListener("keydown", e => {
    const items = $$(".v-pal-item", plist);
    if (e.key === "ArrowDown") {
      e.preventDefault();
      if (items.length) { selIdx = (selIdx + 1) % items.length; paintSel(); }
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      if (items.length) { selIdx = (selIdx - 1 + items.length) % items.length; paintSel(); }
    } else if (e.key === "Enter") {
      e.preventDefault();
      const b = items[selIdx];
      if (b && b.__run) choose(b.__run);
    } else if (e.key === "Escape") {
      e.preventDefault();
      e.stopPropagation();
      closePal();
    }
  });
  veil.addEventListener("click", closePal);
  addEventListener("keydown", e => {
    if ((e.ctrlKey || e.metaKey) && (e.key === "k" || e.key === "K")) {
      e.preventDefault();
      if (palOpen) closePal(); else openPal();
    }
  });
  const tools = $(".topbar__tools");
  if (tools) {
    const btn = mk("button", null, tools);
    btn.id = "v-pal-btn";
    btn.type = "button";
    btn.setAttribute("aria-label", "Open command palette (Ctrl+K)");
    mk("kbd", null, btn).textContent = "⌘K";
    btn.addEventListener("click", () => { if (palOpen) closePal(); else openPal(); });
    tools.insertBefore(btn, tools.firstChild);
  }

  /* ------------------------------------------------------------------ *
   * global shortcuts: arrows rotate the dial ring (only when a console
   * control or the body has focus — never while typing or inside a
   * scrollable panel)
   * ------------------------------------------------------------------ */
  addEventListener("keydown", e => {
    if (palOpen || e.ctrlKey || e.metaKey || e.altKey) return;
    const a = document.activeElement;
    if (a && (a.tagName === "INPUT" || a.tagName === "TEXTAREA" || a.isContentEditable)) return;
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    const isControl = a === document.body ||
      (a.classList && (a.classList.contains("dial") || a.classList.contains("node") ||
        a.classList.contains("dock-n")));
    if (!isControl) return;
    e.preventDefault();
    const dials = $$(".dial");
    if (!dials.length) return;
    let cur = -1;
    for (let i = 0; i < dials.length; i++)
      if (dials[i].getAttribute("aria-expanded") === "true") { cur = i; break; }
    const next = cur < 0
      ? (e.key === "ArrowRight" ? 0 : dials.length - 1)
      : (cur + (e.key === "ArrowRight" ? 1 : -1) + dials.length) % dials.length;
    dials[next].click();
  }, true);

  /* ------------------------------------------------------------------ *
   * main rAF loop: particles + packets + parallax + fps (cancels hidden)
   * ------------------------------------------------------------------ */
  let tx = 0, ty = 0, cx = 0, cy = 0;
  if (FINE.matches && !RM) {
    addEventListener("pointermove", e => {
      tx = (e.clientX / innerWidth - .5) * 12;
      ty = (e.clientY / innerHeight - .5) * 9;
    }, { passive: true });
  }
  let rafId = null, last = 0, f1 = 0, f0 = 0, nextFlare = 0;
  function loop(t) {
    rafId = requestAnimationFrame(loop);
    if (!last) last = t;
    const dt = Math.min(.05, (t - last) / 1000);
    last = t;
    stats.frames++;
    f1++;
    if (t - f0 >= 1000) { stats.fps = f1; f1 = 0; f0 = t; }
    cx += (tx - cx) * .06;
    cy += (ty - cy) * .06;
    if (fx) fx.style.transform = "translate3d(" + (-cx * .5).toFixed(2) + "px," +
      (-cy * .5).toFixed(2) + "px,0)";
    if (ctx) {
      ctx.clearRect(0, 0, CW, CH);
      for (let i = 0; i < parts.length; i++) {
        const p = parts[i];
        p.y += p.vy * dt;
        p.x += Math.sin(t / 1000 * p.sp + p.ph) * 12 * dt;
        if (p.y < -4) { p.y = CH + 4; p.x = Math.random() * CW; }
        if (p.x < -4) p.x = CW + 4; else if (p.x > CW + 4) p.x = -4;
        ctx.beginPath();
        ctx.fillStyle = "rgba(" + p.hue + "," + p.a + ")";
        ctx.arc(p.x, p.y, p.r, 0, 6.283);
        ctx.fill();
      }
    }
    drawHolo();
    if (BW && BH) {
      for (let i = 0; i < pkts.length; i++) {
        const pk = pkts[i];
        pk.t += pk.sp * dt * pk.dir;
        if (pk.t > 1) pk.t -= 1; else if (pk.t < 0) pk.t += 1;
        const x = (pk.x1 + (pk.x2 - pk.x1) * pk.t) / 100 * BW;
        const y = (pk.y1 + (pk.y2 - pk.y1) * pk.t) / 100 * BH;
        pk.el.style.transform = "translate3d(" + x.toFixed(1) + "px," +
          y.toFixed(1) + "px,0) translate(-50%,-50%)";
      }
    }
    if (flare && t > nextFlare) {
      nextFlare = t + 6000 + Math.random() * 9000;
      flare.classList.remove("go");
      void flare.offsetWidth;
      flare.classList.add("go");
    }
  }
  if (!RM) {
    sizeCanvas();
    sizeMap();
    sizeHolo();
    nextFlare = performance.now() + 6000;
    rafId = requestAnimationFrame(loop);
    stats.layers = {
      particles: true, grid: true, scanline: true,
      radar: !!mapBody, reactor: !!mapBody, packets: pkts.length,
      wireframe: !!holo,
      ticker: !!tickEl, uptime: !!upEl, palette: true, parallax: FINE.matches
    };
  } else {
    stats.layers = {
      particles: false, grid: false, scanline: false,
      radar: false, reactor: false, packets: 0, wireframe: false,
      ticker: !!tickEl, uptime: !!upEl, palette: true, parallax: false
    };
  }

  /* pause the whole engine while the tab is hidden */
  document.addEventListener("visibilitychange", () => {
    const h = document.hidden;
    root.classList.toggle("v-paused", h);
    stats.hidden = h;
    if (RM) return;
    if (h && rafId != null) { cancelAnimationFrame(rafId); rafId = null; }
    else if (!h && rafId == null) {
      last = 0; f1 = 0; f0 = performance.now();
      rafId = requestAnimationFrame(loop);
    }
  });
  let rzT = 0;
  addEventListener("resize", () => {
    clearTimeout(rzT);
    rzT = setTimeout(() => { sizeCanvas(); sizeMap(); sizeHolo(); }, 150);
  });
})();
