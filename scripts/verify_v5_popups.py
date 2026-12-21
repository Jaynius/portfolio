#!/usr/bin/env python3
"""BRA-84 v6 ANCHORED-POPUP verification — CDP against headless Chromium on 8095.

v6 contract (supersedes the v5 centered-modal checks):
- NO backdrop: .holo__bd must not exist; with a popup open, hit-tests outside
  the box return real cockpit elements (system stays visible + interactive).
- ANCHORED: popup box opens adjacent to the invoking control and stays fully
  inside the viewport at 1440x900 AND 375x667 (per-trigger clamp matrix).
- SINGLE-ACTIVE: dial-swap stress (12 swaps) leaves exactly one popup with the
  correct area + zero stale aria-expanded; same dial toggles closed; Esc and
  click-outside close; focus returns to the invoking dial (non-modal: Tab may
  leave the popup).
- Content: all 8 areas open the correct popup with byte-exact real content.
- Bottom clipping: tall popups (projects/companies) internally scroll with the
  neon scrollbar; the last record is reachable at 1440 and 375.
- Reduced motion: instant popup, zero running animations, box still fits.
- No-scroll holds with a popup open at 375/390/768/1440.
"""
import asyncio, json, os, subprocess, sys, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from verify_v3 import Tab, AREAS, BIN  # noqa: E402
PORT = 9334  # distinct from verify_v4's 9333 so both can run concurrently

OUT = "/root/.hermes/cache/scratch/v6-verify"
os.makedirs(OUT, exist_ok=True)
BASE = "http://127.0.0.1:8095/"

HOLO_TITLE = {
    "about": "OPERATOR PROFILE", "skills": "SKILL MATRIX", "experience": "EXPERIENCE LOG",
    "education": "EDUCATION + CERTS", "projects": "PROJECT REGISTER",
    "companies": "AUTONOMOUS COMPANIES", "github": "GITHUB ACTIVITY", "contact": "OPEN CHANNEL",
}
# a real-content string each popup MUST contain (byte-exact, from facts/github data)
HOLO_CONTENT = {
    "about": "Bramwel Juma",
    "skills": "TypeScript",
    "experience": "Engineer",
    "education": "University",
    "projects": "VendaPay",
    "companies": "Autonomous Social Media and Marketing Company",
    "github": "PUBLIC REPOS",
    "contact": "bramweljumab@gmail.com",
}

STATE = r"""
(() => {
  const holo = document.getElementById('holo');
  const box = document.getElementById('holo-box');
  const open = !!(holo && !holo.hidden && holo.classList.contains('is-open'));
  const live = box ? box.querySelector('.holo-panel.is-live') : null;
  const br = box && open ? box.getBoundingClientRect() : null;
  return {
    open,
    area: live ? live.dataset.area : null,
    title: (document.getElementById('holo-title')||{}).textContent || null,
    code: (document.getElementById('holo-code')||{}).textContent || null,
    liveLen: live ? live.innerText.length : 0,
    hiddenPanels: box ? [...box.querySelectorAll('.holo-panel')].filter(p => p.hidden).length : 0,
    focusIn: box ? box.contains(document.activeElement) : false,
    side: box ? box.dataset.side || null : null,
    bd: !!document.querySelector('.holo__bd'),
    ariaModal: box ? box.getAttribute('aria-modal') : null,
    box: br ? {l: Math.round(br.left), t: Math.round(br.top), r: Math.round(br.right), b: Math.round(br.bottom),
               w: Math.round(br.width), h: Math.round(br.height)} : null,
  };
})()
"""

FIT_CHECK = r"""
(() => {
  const box = document.getElementById('holo-box');
  const holo = document.getElementById('holo');
  const open = !!(holo && !holo.hidden && holo.classList.contains('is-open'));
  const br = box.getBoundingClientRect();
  const ok = open && br.left >= 0 && br.top >= 0 && br.right <= innerWidth && br.bottom <= innerHeight;
  return { ok, open, iw: innerWidth, ih: innerHeight,
           l: Math.round(br.left), t: Math.round(br.top), r: Math.round(br.right), b: Math.round(br.bottom) };
})()
"""

AEXPAND = r"""
(() => {
  const out = {};
  document.querySelectorAll('.dial[data-area]').forEach(d => out[d.dataset.area] = d.getAttribute('aria-expanded'));
  return out;
})()
"""

# candidate outside points (fractions of viewport) for the click-outside test
OUTSIDE_PTS = r"""
(() => {
  const box = document.getElementById('holo-box').getBoundingClientRect();
  const cands = [[innerWidth*0.5, innerHeight*0.55], [innerWidth-30, 18], [innerWidth/2, 14], [30, innerHeight-24]];
  const TRIG = '.dial,.kpi,.panel__more,.ds__sys,.meter,.feed-row,.tl-row,.sk-gauge,.pj-card,.co-card';
  for (const [x, y] of cands) {
    const el = document.elementFromPoint(x, y);
    if (el && !document.getElementById('holo-box').contains(el) && !el.closest(TRIG)) return {x, y, el: el.tagName + '.' + String(el.className).split(' ')[0]};
  }
  return null;
})()
"""

CLK = lambda a: f'document.querySelector(\'.dial[data-area="{a}"]\').click()'


async def main():
    proc = subprocess.Popen([BIN, "--headless=new", "--no-sandbox", "--disable-gpu",
                             f"--remote-debugging-port={PORT}", "--remote-debugging-address=127.0.0.1",
                             "--window-size=1440,900", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        ws = None
        for _ in range(60):
            await asyncio.sleep(0.3)
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/list", timeout=2) as r:
                    tabs = json.loads(r.read())
                p = next((t for t in tabs if t["type"] == "page"), None)
                if p:
                    ws = p["webSocketDebuggerUrl"]; break
            except Exception:
                pass
        if not ws:
            raise RuntimeError("chrome did not start")
        tab = Tab(ws); await tab.open()
        await tab.send("Emulation.setDeviceMetricsOverride", width=1440, height=900,
                       deviceScaleFactor=1, mobile=False)
        await tab.send("Page.navigate", url=BASE)
        await asyncio.sleep(3.4)
        R = {"backdrop_free": {}, "areas": {}, "close_paths": {}, "focus": {},
             "swap_stress": {}, "clamp_matrix": {}, "tall_content": {}, "rm": {},
             "leaks": {}, "screens": {},
             "console": tab.console, "exceptions": tab.exceptions}

        # ---------- 0. backdrop-free + non-modal a11y ------------------------
        R["backdrop_free"]["no_bd_element"] = await tab.ev("!document.querySelector('.holo__bd')")
        R["backdrop_free"]["role_dialog_non_modal"] = await tab.ev(
            "(() => { const b = document.getElementById('holo-box'); return b.getAttribute('role') === 'dialog' && b.getAttribute('aria-modal') === null; })()")
        # hit-test with a popup open: points outside the box return cockpit elements
        await tab.ev(CLK("companies"))
        await asyncio.sleep(0.7)
        R["backdrop_free"]["hit_tests_outside"] = await tab.ev(r"""
          (() => {
            const box = document.getElementById('holo-box').getBoundingClientRect();
            const pts = [[8, 8], [innerWidth-8, 8], [8, innerHeight-8], [innerWidth-8, innerHeight-8], [innerWidth/2, 12], [innerWidth/2, innerHeight-12]];
            let n = 0, good = 0;
            for (const [x, y] of pts) {
              if (x > box.left && x < box.right && y > box.top && y < box.bottom) continue;  // over the box: expected
              const el = document.elementFromPoint(x, y);
              if (!el) continue;
              n++;
              if (!document.getElementById('holo').contains(el)) good++;
            }
            return {tested: n, cockpit: good};
          })()
        """)
        await tab.shot(f"{OUT}/anchored-1440-companies.png")
        R["screens"]["anchored_1440"] = f"{OUT}/anchored-1440-companies.png"
        await tab.key("Escape", "Escape", 27)
        await asyncio.sleep(0.5)

        # ---------- 1. all 8 areas: correct popup + real content (anchored) --
        for area in AREAS:
            # ensure a FRESH open (close any residue) so the focus contract
            # "focus moves into the popup on open" is what we test
            await tab.key("Escape", "Escape", 27)
            await asyncio.sleep(0.45)
            await tab.ev(CLK(area))
            await asyncio.sleep(0.7)
            s = await tab.ev(STATE)
            fit = await tab.ev(FIT_CHECK)
            R["areas"][area] = {
                "opened": s["open"],
                "correct_area": s["area"] == area,
                "correct_title": s["title"] == HOLO_TITLE[area],
                "content_present": (await tab.ev(
                    f"(document.querySelector('#holo-body .holo-panel.is-live')?.innerText||'').includes({json.dumps(HOLO_CONTENT[area])})")),
                "live_len": s["liveLen"],
                "hidden_others": s["hiddenPanels"] == len(AREAS) - 1,
                "focus_inside": s["focusIn"],
                "side": s["side"],
                "box_fits": fit["ok"],
            }
            R["areas"][area]["pass"] = (R["areas"][area]["opened"] and R["areas"][area]["correct_area"]
                                        and R["areas"][area]["correct_title"] and R["areas"][area]["content_present"]
                                        and R["areas"][area]["hidden_others"] and R["areas"][area]["focus_inside"]
                                        and R["areas"][area]["box_fits"])
        # one popup at a time: projects -> companies replaces
        await tab.ev(CLK("projects"))
        await asyncio.sleep(0.5)
        await tab.ev(CLK("companies"))
        await asyncio.sleep(0.6)
        s = await tab.ev(STATE)
        R["areas"]["one_at_a_time"] = s["area"] == "companies" and s["open"]
        await tab.shot(f"{OUT}/swap-1440-companies.png")
        R["screens"]["swap_1440"] = f"{OUT}/swap-1440-companies.png"

        # ---------- 2. close paths: close control / Esc / click-outside / toggle ---
        await tab.ev(CLK("projects"))
        await asyncio.sleep(0.6)
        await tab.ev("document.getElementById('holo-x').click()")
        await asyncio.sleep(0.5)
        s = await tab.ev(STATE)
        R["close_paths"]["close_button"] = (not s["open"])
        R["close_paths"]["close_button_focus"] = await tab.ev(
            "document.activeElement.dataset?.area === 'projects' && document.activeElement.classList.contains('dial')")

        await tab.ev(CLK("education"))
        await asyncio.sleep(0.6)
        await tab.key("Escape", "Escape", 27)
        await asyncio.sleep(0.5)
        s = await tab.ev(STATE)
        R["close_paths"]["esc"] = (not s["open"])
        R["close_paths"]["esc_focus"] = await tab.ev(
            "document.activeElement.dataset?.area === 'education' && document.activeElement.classList.contains('dial')")

        # click outside the anchored popup (a real cockpit point, not a trigger)
        await tab.ev(CLK("skills"))
        await asyncio.sleep(0.7)
        pt = await tab.ev(OUTSIDE_PTS)
        R["close_paths"]["outside_point"] = pt
        if pt:
            x, y = pt["x"], pt["y"]
            await tab.ev(f"""
              (() => {{
                const el = document.elementFromPoint({x}, {y});
                if (!el) return;
                const o = {{bubbles: true, clientX: {x}, clientY: {y}}};
                el.dispatchEvent(new PointerEvent('pointerdown', o));
                el.dispatchEvent(new MouseEvent('click', o));
              }})()
            """)
            await asyncio.sleep(0.6)
        s = await tab.ev(STATE)
        R["close_paths"]["outside_click"] = (not s["open"])
        R["close_paths"]["outside_click_focus"] = await tab.ev(
            "document.activeElement.dataset?.area === 'skills' && document.activeElement.classList.contains('dial')")

        # same dial toggles closed
        await tab.ev(CLK("about"))
        await asyncio.sleep(0.7)
        await tab.ev(CLK("about"))
        await asyncio.sleep(0.5)
        s = await tab.ev(STATE)
        R["close_paths"]["same_dial_toggle"] = (not s["open"])
        R["close_paths"]["toggle_focus"] = await tab.ev(
            "document.activeElement.dataset?.area === 'about' && document.activeElement.classList.contains('dial')")

        # ---------- 3. non-modal focus: Tab may leave; never lands hidden ----
        await tab.ev(CLK("about"))
        await asyncio.sleep(0.7)
        left = False; hidden_landed = False
        for _ in range(15):
            await tab.key("Tab", "Tab", 9)
            await asyncio.sleep(0.05)
            if not await tab.ev("document.getElementById('holo-box').contains(document.activeElement)"):
                left = True
                break
            if await tab.ev("(() => { const a = document.activeElement; return a !== document.body && a.offsetParent === null && !a.closest('#holo'); })()"):
                hidden_landed = True
        R["focus"]["tab_leaves_popup"] = left
        R["focus"]["no_hidden_focus"] = (not hidden_landed)
        await tab.key("Escape", "Escape", 27)
        await asyncio.sleep(0.5)

        # ---------- 4. single-active swap stress (12 rapid swaps) ------------
        seq = ["about", "experience", "projects", "github", "skills", "companies",
               "education", "contact", "about", "projects", "skills", "github"]
        steps = []
        for i, a in enumerate(seq):
            await tab.ev(CLK(a))
            await asyncio.sleep(0.45)
            s = await tab.ev(STATE)
            ae = await tab.ev(AEXPAND)
            fit = await tab.ev(FIT_CHECK)
            stale = [k for k, v in ae.items() if (v == "true") != (k == a) and v is not None and v not in ("true", "false")]
            exp_ok = all((ae.get(k) == "true") == (k == a) for k in AREAS)
            focus_ok = None if i == 0 else await tab.ev(
                f"document.activeElement.dataset?.area === {json.dumps(a)}")
            steps.append({
                "i": i, "area": a, "open": s["open"], "correct": s["area"] == a,
                "one_live": s["open"] and s["hiddenPanels"] == len(AREAS) - 1,
                "box_fits": fit["ok"], "side": s["side"],
                "aria_expanded_ok": exp_ok, "stale": stale,
                "focus_on_new_dial": focus_ok,
            })
        R["swap_stress"]["steps"] = steps
        R["swap_stress"]["all_ok"] = all(st["open"] and st["correct"] and st["one_live"] and st["box_fits"]
                                         and st["aria_expanded_ok"] and (st["focus_on_new_dial"] in (True, None))
                                         for st in steps)
        R["swap_stress"]["sides"] = {st["area"]: st["side"] for st in steps}
        await tab.key("Escape", "Escape", 27)
        await asyncio.sleep(0.4)

        # ---------- 5. per-trigger clamp matrix @1440 and @375 ----------------
        PJ = ["vendapay", "everyday-ai-hq", "online-matatu", "sweep-signal-pro", "streamly-share"]
        CO = ["bra", "pap", "htf", "social-media-marketing"]
        TRIGS = ([(f'.dial[data-area="{a}"]', a, "dial") for a in AREAS]
                 + [(f'.kpi[data-area="{k}"]', f"kpi:{k}", "kpi") for k in ("projects", "github", "companies")]
                 + [(f'.pj-card[data-proj="{p}"]:not([id^="pop-"])', f"pj:{p}", "pjcard") for p in PJ]
                 + [(f'.co-card[data-co="{c}"]:not([id^="pop-"])', f"co:{c}", "cocard") for c in CO])
        for (w, h) in [(1440, 900), (375, 667)]:
            await tab.send("Emulation.setDeviceMetricsOverride", width=w, height=h,
                           deviceScaleFactor=1, mobile=w < 640)
            await tab.send("Page.navigate", url=BASE)
            await asyncio.sleep(2.8)
            rows = []
            for sel, label, kind in TRIGS:
                if kind == "pjcard":
                    await tab.ev(CLK("projects")); await asyncio.sleep(0.45)
                    await tab.key("Escape", "Escape", 27); await asyncio.sleep(0.5)
                elif kind == "cocard":
                    await tab.ev(CLK("companies")); await asyncio.sleep(0.45)
                    await tab.key("Escape", "Escape", 27); await asyncio.sleep(0.5)
                ok = await tab.ev(f"(() => {{ const e = document.querySelector({json.dumps(sel)}); if (!e || e.offsetParent === null) return false; e.click(); return true; }})()")
                if not ok:
                    rows.append({"label": label, "error": "trigger-not-clickable"})
                    continue
                await asyncio.sleep(0.55)
                s = await tab.ev(STATE)
                fit = await tab.ev(FIT_CHECK)
                dr = await tab.ev(f"(() => {{ const e = document.querySelector({json.dumps(sel)}); const r = e.getBoundingClientRect(); return {{l: Math.round(r.left), t: Math.round(r.top), r: Math.round(r.right), b: Math.round(r.bottom)}}; }})()")
                side = (s["side"] or "").split(":")[0]
                clamped = ":" in (s["side"] or "")
                b = s["box"] or {}
                gap = None
                if b and dr:
                    gap = {"right": b["l"] - dr["r"], "left": dr["l"] - b["r"],
                           "below": b["t"] - dr["b"], "above": dr["t"] - b["b"]}.get(side)
                rows.append({"label": label, "side": s["side"], "clamped": clamped,
                             "fits": fit["ok"], "near": (gap is not None and 0 <= gap <= 45) if not clamped else None,
                             "gap": gap})
                if (w, h) == (375, 667) and label == "dial:companies":
                    await tab.shot(f"{OUT}/anchored-375-companies.png")
                    R["screens"]["anchored_375"] = f"{OUT}/anchored-375-companies.png"
                await tab.key("Escape", "Escape", 27)
                await asyncio.sleep(0.45)
            R["clamp_matrix"][f"{w}x{h}"] = rows
        await tab.send("Emulation.setDeviceMetricsOverride", width=1440, height=900,
                       deviceScaleFactor=1, mobile=False)
        await tab.send("Page.navigate", url=BASE)
        await asyncio.sleep(2.8)
        await tab.shot(f"{OUT}/idle-1440.png")
        R["screens"]["idle_1440"] = f"{OUT}/idle-1440.png"

        # ---------- 6. tall content: internal neon scroll, last record reachable ---
        for area, last_sel in [("projects", '#holo-box .pj-card[data-proj="streamly-share"]'),
                               ("companies", '#holo-box .co-card[data-co="social-media-marketing"]')]:
            for (w, h) in [(1440, 900), (375, 667)]:
                await tab.send("Emulation.setDeviceMetricsOverride", width=w, height=h,
                               deviceScaleFactor=1, mobile=w < 640)
                await tab.send("Page.navigate", url=BASE)
                await asyncio.sleep(2.6)
                await tab.ev(CLK(area))
                await asyncio.sleep(0.8)
                res = await tab.ev(rf"""
                  (() => {{
                    const body = document.getElementById('holo-box').querySelector('.holo__body') || document.querySelector('#holo-body');
                    const last = document.querySelector('{last_sel}');
                    if (!body || !last) return {{error: 'missing', body: !!body, last: !!last}};
                    const cs = getComputedStyle(body);
                    body.scrollTop = body.scrollHeight;
                    const br = body.getBoundingClientRect(), lr = last.getBoundingClientRect();
                    const inBody = lr.top >= br.top - 1 && lr.bottom <= br.bottom + 1 && lr.left >= br.left - 1 && lr.right <= br.right + 1;
                    return {{overflowY: cs.overflowY, overscroll: cs.overscrollBehavior,
                             scrollable: body.scrollHeight > body.clientHeight + 2,
                             lastVisible: inBody, lastH: Math.round(lr.height)}};
                  }})()
                """)
                await asyncio.sleep(0.3)
                R["tall_content"][f"{area}@{w}"] = res
                await tab.key("Escape", "Escape", 27)
                await asyncio.sleep(0.3)
        await tab.send("Emulation.setDeviceMetricsOverride", width=1440, height=900,
                       deviceScaleFactor=1, mobile=False)

        # ---------- 7. no-scroll with a popup open at all widths --------------
        for (w, h) in [(375, 667), (390, 844), (768, 1024), (1440, 900)]:
            await tab.send("Emulation.setDeviceMetricsOverride", width=w, height=h,
                           deviceScaleFactor=1, mobile=w < 640)
            await tab.send("Page.navigate", url=BASE)
            await asyncio.sleep(2.6)
            await tab.ev(CLK("companies"))
            await asyncio.sleep(0.8)
            await tab.ev("scrollBy(40,40);document.documentElement.scrollTop=20;document.documentElement.scrollLeft=20;")
            await asyncio.sleep(0.2)
            m = await tab.ev(r"""
              (() => {
                const d = document.documentElement, box = document.getElementById('holo-box');
                const br = box.getBoundingClientRect();
                return { iw: innerWidth, ih: innerHeight, sw: d.scrollWidth, sh: d.scrollHeight,
                         sx: scrollX, sy: scrollY,
                         box: {l: Math.round(br.left), t: Math.round(br.top), r: Math.round(br.right), b: Math.round(br.bottom)} };
              })()
            """)
            R["leaks"][f"noscroll_{w}x{h}"] = {
                "ok": m["sw"] <= m["iw"] and m["sh"] <= m["ih"] and m["sx"] == 0 and m["sy"] == 0,
                "sw": m["sw"], "iw": m["iw"], "sh": m["sh"], "ih": m["ih"],
                "box_fits": (m["box"]["l"] >= 0 and m["box"]["t"] >= 0
                             and m["box"]["r"] <= m["iw"] and m["box"]["b"] <= m["ih"]),
                "box": m["box"]}
        # closed popup leaks nothing into the a11y tree (close first!)
        await tab.key("Escape", "Escape", 27)
        await asyncio.sleep(0.6)
        s = await tab.ev(STATE)
        R["leaks"]["closed_display_none"] = await tab.ev(
            "(() => { const h = document.getElementById('holo'); return h.hidden && getComputedStyle(h).display === 'none'; })()")
        R["leaks"]["no_islive_after_close"] = await tab.ev("!document.querySelector('.holo-panel.is-live')")
        R["leaks"]["leaked_aria"] = await tab.ev(r"""
          (() => {
            let n = 0;
            document.querySelectorAll('body *').forEach(el => {
              const t = (el.childNodes.length === 1 && el.childNodes[0].nodeType === 3) ? el.textContent : '';
              if (/aria-label=|style="|holo__bd/.test(t)) n++;
            });
            return n;
          })()
        """)

        # ---------- 8. reduced motion: instant, static, still anchored --------
        await tab.send("Emulation.setDeviceMetricsOverride", width=1440, height=900,
                       deviceScaleFactor=1, mobile=False)
        await tab.send("Emulation.setEmulatedMedia", features=[{"name": "prefers-reduced-motion", "value": "reduce"}])
        await tab.send("Page.navigate", url=BASE)
        await asyncio.sleep(1.4)
        await tab.ev(CLK("companies"))
        await asyncio.sleep(0.1)  # near-instant: measure right away
        R["rm"]["instant_open"] = await tab.ev("document.getElementById('holo').classList.contains('is-open')")
        R["rm"]["running_anims"] = await tab.ev("document.getAnimations().filter(a=>a.playState==='running').length")
        R["rm"]["visible"] = await tab.ev("(() => { const b = document.getElementById('holo-box'); const cs = getComputedStyle(b); return parseFloat(cs.opacity) > 0.9 && (b.querySelector('.holo-panel.is-live')?.innerText||'').length > 50; })()")
        R["rm"]["box_fits"] = (await tab.ev(FIT_CHECK))["ok"]
        await tab.shot(f"{OUT}/rm-popup-1440.png")
        R["screens"]["rm_1440"] = f"{OUT}/rm-popup-1440.png"
        await tab.send("Emulation.setEmulatedMedia", features=[])
        R["console"] = tab.console
        R["exceptions"] = tab.exceptions
        json.dump(R, open(f"{OUT}/result.json", "w"), indent=1)

        # ---------- verdicts --------------------------------------------------
        fails = []
        for a in AREAS:
            if not R["areas"][a]["pass"]:
                fails.append(f"area/{a}:{R['areas'][a]}")
        if not R["areas"]["one_at_a_time"]:
            fails.append("one_at_a_time")
        if not R["backdrop_free"]["no_bd_element"]:
            fails.append("backdrop/bd_still_present")
        if not R["backdrop_free"]["role_dialog_non_modal"]:
            fails.append("backdrop/aria-modal_not_removed")
        ht = R["backdrop_free"]["hit_tests_outside"]
        if not (ht and ht["tested"] >= 3 and ht["cockpit"] == ht["tested"]):
            fails.append(f"backdrop/hit_tests:{ht}")
        for p in ("close_button", "esc", "outside_click", "same_dial_toggle"):
            if not R["close_paths"].get(p):
                fails.append(f"close/{p}")
        for p in ("close_button_focus", "esc_focus", "outside_click_focus", "toggle_focus"):
            if not R["close_paths"].get(p):
                fails.append(f"focus_return/{p}")
        if not R["focus"]["tab_leaves_popup"]:
            fails.append("focus/still_trapped")
        if not R["focus"]["no_hidden_focus"]:
            fails.append("focus/hidden_landed")
        if not R["swap_stress"]["all_ok"]:
            fails.append(f"swap_stress:{[st for st in R['swap_stress']['steps'] if not (st['open'] and st['correct'] and st['one_live'] and st['box_fits'] and st['aria_expanded_ok'])][:3]}")
        for key, rows in R["clamp_matrix"].items():
            for r in rows:
                if r.get("error") or not r.get("fits"):
                    fails.append(f"clamp/{key}/{r['label']}:{r}")
                elif r.get("near") is False:
                    fails.append(f"not_anchored/{key}/{r['label']}:gap={r['gap']} side={r['side']}")
        for key, r in R["tall_content"].items():
            if r.get("error") or r.get("overflowY") != "auto" or not r.get("lastVisible"):
                fails.append(f"tall/{key}:{r}")
        for k, v in R["leaks"].items():
            if k.startswith("noscroll_") and not (v.get("ok") and v.get("box_fits")):
                fails.append(f"noscroll/{k}:{v}")
        if not R["leaks"]["closed_display_none"]:
            fails.append("leak/closed_visible")
        if not R["leaks"]["no_islive_after_close"]:
            fails.append("leak/islive_after_close")
        if R["leaks"].get("leaked_aria", 0) != 0:
            fails.append(f"leak/aria_text:{R['leaks']['leaked_aria']}")
        if not R["rm"]["instant_open"]:
            fails.append("rm/not_instant")
        if R["rm"]["running_anims"] > 0:
            fails.append(f"rm/anims_running:{R['rm']['running_anims']}")
        if not R["rm"]["visible"] or not R["rm"]["box_fits"]:
            fails.append("rm/visible_fit")
        if R["exceptions"]:
            fails.append(f"exceptions:{R['exceptions'][:3]}")
        cerr = [c for c in R["console"] if c.get("type") in ("error", "log-error")]
        if cerr:
            fails.append(f"console_errors:{cerr[:3]}")
        print("FAILS:", json.dumps(fails, ensure_ascii=False) if fails else "none")
        print("AREAS:", json.dumps({a: R["areas"][a]["pass"] for a in AREAS}, ensure_ascii=False))
        print("BACKDROP_FREE:", json.dumps(R["backdrop_free"], ensure_ascii=False))
        print("CLOSE:", json.dumps(R["close_paths"], ensure_ascii=False))
        print("FOCUS:", json.dumps(R["focus"], ensure_ascii=False))
        print("SWAP_ALL_OK:", R["swap_stress"]["all_ok"], "sides:", json.dumps(R["swap_stress"]["sides"], ensure_ascii=False))
        for key, rows in R["clamp_matrix"].items():
            print(f"CLAMP {key}:", json.dumps(rows, ensure_ascii=False))
        print("TALL:", json.dumps(R["tall_content"], ensure_ascii=False))
        print("LEAKS:", json.dumps(R["leaks"], ensure_ascii=False))
        print("RM:", json.dumps(R["rm"], ensure_ascii=False))
        print("SCREENS:", json.dumps(R["screens"], ensure_ascii=False))
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()


if __name__ == "__main__":
    asyncio.run(main())
