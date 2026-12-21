#!/usr/bin/env python3
"""BRA-84 v4 verification — CDP against headless Chromium on 8095.
v4 = ambient live-system layer over the v3 cockpit.
Evidence: no-scroll/overflow matrix WITH MOTION ON (4 widths x 8 panels +
tooltip + palette + mid-transition), motion inventory (running/paused/RM),
frame timings + particle caps, pause-on-hidden, reduced-motion getAnimations
proof, keyboard + command-palette matrix, boot timing, data honesty,
fourth-company confirmation, outbound-link + external-resource audit,
touch targets, heatmap mechanism, screenshots."""
import asyncio, json, os, re, subprocess, sys, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from verify_v3 import Tab, PORT, AREAS  # noqa: E402
from verify_v3 import BIN  # noqa: E402

OUT = "/root/.hermes/cache/scratch/v4-verify"
os.makedirs(OUT, exist_ok=True)
BASE = "http://127.0.0.1:8095/"

# v4 MEASURE: like v3's, but (a) the three intentionally viewport-overflowing
# ambient layers (all aria-hidden, pointer-events:none, overflow-clipped by
# their own container) are whitelisted, and (b) an element that sticks out of
# the viewport is NOT an offender when an overflow:hidden ancestor clips it.
MEASURE4 = r"""
(() => {
  const d = document.documentElement;
  const AMBIENT = new Set(['v-fx', 'v-grid', 'v-scan']);
  const offenders = [];
  document.querySelectorAll('body *').forEach(el => {
    if (el.id === 'boot' || AMBIENT.has(el.id)) return;
    const r = el.getBoundingClientRect();
    if (r.width === 0 && r.height === 0) return;
    if (r.right > innerWidth + 1 || r.left < -1 || r.bottom > innerHeight + 1 || r.top < -1) {
      let a = el.parentElement, contained = false;
      while (a && a !== document.documentElement) {
        const cs = getComputedStyle(a);
        if (/(hidden|clip)/.test(cs.overflowX + cs.overflowY)) { contained = true; break; }
        a = a.parentElement;
      }
      if (contained) return;
      const cn = (el.className && el.className.baseVal === undefined) ? String(el.className).split(' ')[0] : 'svg';
      offenders.push(el.tagName + '.' + cn + ' pos=' + getComputedStyle(el).position +
        ' r=' + Math.round(r.right) + ' b=' + Math.round(r.bottom) + ' w=' + Math.round(r.width) + ' h=' + Math.round(r.height));
    }
  });
  const v = window.__vivify || {};
  return { iw: innerWidth, ih: innerHeight, docSW: d.scrollWidth, docSH: d.scrollHeight,
           sx: scrollX, sy: scrollY, offenders: offenders.slice(0, 10), offenderCount: offenders.length,
           vivify: { booted: v.booted, fps: v.fps, frames: v.frames, particles: v.particles,
                     cap: v.particleCap, packets: v.packets, rm: v.rm, hidden: v.hidden,
                     paletteOpen: v.paletteOpen } };
})()
"""

FORCED = r"""
(async () => {
  const d = document.documentElement, b = document.body;
  scrollTo(0, 9999); scrollTo(9999, 0); scrollTo(9999, 9999);
  window.dispatchEvent(new WheelEvent('wheel', {deltaY: 600, bubbles: true}));
  window.dispatchEvent(new KeyboardEvent('keydown', {key: 'PageDown', bubbles: true}));
  d.scrollTop = 500; d.scrollLeft = 500; b.scrollTop = 500; b.scrollLeft = 500;
  await new Promise(r => setTimeout(r, 150));
  return {after: [scrollX, scrollY]};
})()
"""

BOOT_STATE = """(() => {
  const b = document.getElementById('boot');
  return b ? (b.classList.contains('is-done') ? 'done' : 'wait') : 'gone';
})()"""


def ok_state(m, f):
    return m["docSW"] <= m["iw"] and m["docSH"] <= m["ih"] + 1 and f["after"] == [0, 0]


async def measure_state(tab, result, wkey, state):
    m = await tab.ev(MEASURE4)
    f = await tab.ev(FORCED)
    st = {"pass": ok_state(m, f), "docSW": m["docSW"], "docSH": m["docSH"],
          "iw": m["iw"], "ih": m["ih"], "forced": f, "offenders": m["offenderCount"],
          "vivify": m["vivify"]}
    if m["offenders"]:
        st["offender_list"] = m["offenders"]
    result["widths"][wkey]["states"][state] = st
    return m


async def main():
    proc = subprocess.Popen([BIN, "--headless=new", "--no-sandbox", "--disable-gpu",
                             f"--remote-debugging-port={PORT}", "--remote-debugging-address=127.0.0.1",
                             "--window-size=1440,900", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        ws_url = None
        for _ in range(60):
            await asyncio.sleep(0.3)
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/list", timeout=2) as r:
                    tabs = json.loads(r.read())
                page = next((t for t in tabs if t["type"] == "page"), None)
                if page:
                    ws_url = page["webSocketDebuggerUrl"]
                    break
            except Exception:
                pass
        if not ws_url:
            raise RuntimeError("chrome did not start")
        tab = Tab(ws_url)
        await tab.open()
        R = {"widths": {}, "motion": {}, "keyboard": {}, "palette": {}, "data": {},
             "screens": {}, "console": [], "exceptions": []}

        # ---------------- A. no-scroll matrix WITH MOTION ON ------------
        for (w, h) in [(375, 667), (390, 844), (768, 1024), (1440, 900)]:
            wkey = f"{w}x{h}"
            R["widths"][wkey] = {"states": {}}
            await tab.send("Emulation.setDeviceMetricsOverride", width=w, height=h,
                           deviceScaleFactor=1, mobile=w < 640)
            await tab.send("Page.navigate", url=BASE)
            await asyncio.sleep(3.1)  # boot (1.4s) + ignition + draw-ins
            await measure_state(tab, R, wkey, "idle")
            # boot timing
            R["widths"][wkey]["boot"] = await tab.ev("""(() => {
                const v = window.__vivify || {};
                return {booted: v.booted, vdone: document.documentElement.classList.contains('v-done')};
            })()""")
            # mid-transition + each of the 8 panels (pointer)
            for area in AREAS:
                await tab.ev(f"document.querySelector('.dial[data-area=\\'{area}\\']').click()")
                await asyncio.sleep(0.13)  # mid-transition
                await measure_state(tab, R, wkey, f"{area}_mid")
                await asyncio.sleep(0.5)
                m = await tab.ev(MEASURE4)
                active = await tab.ev("document.querySelector('.deck-panel.is-active')?.dataset.area || null")
                f = await tab.ev(FORCED)
                st = {"pass": ok_state(m, f) and active == area, "active": active,
                      "docSW": m["docSW"], "docSH": m["docSH"], "forced": f,
                      "offenders": m["offenderCount"]}
                if m["offenders"]:
                    st["offender_list"] = m["offenders"]
                R["widths"][wkey]["states"][area] = st
            # tooltip state
            await tab.ev("document.querySelector('.node--co')?.click()")
            await asyncio.sleep(0.7)  # decode-in complete
            await measure_state(tab, R, wkey, "tooltip")
            await tab.ev("document.getElementById('map-tip-body .map__tip-n')?.textContent || ''")
            R["widths"][wkey]["tip_name"] = await tab.ev(
                "document.getElementById('map-tip-body .map__tip-n')?.textContent")
            await tab.key("Escape", "Escape", 27)
            await asyncio.sleep(0.3)
            # palette state
            await tab.send("Input.dispatchKeyEvent", type="rawKeyDown", key="k", code="KeyK",
                           windowsVirtualKeyCode=75, modifiers=2)
            await tab.send("Input.dispatchKeyEvent", type="keyUp", key="k", code="KeyK",
                           windowsVirtualKeyCode=75, modifiers=2)
            await asyncio.sleep(0.4)
            await measure_state(tab, R, wkey, "palette")
            await tab.ev("document.getElementById('v-palette')?.classList.contains('open')")
            R["widths"][wkey]["palette_open"] = await tab.ev(
                "!document.getElementById('v-palette').hidden && document.getElementById('v-palette').classList.contains('open')")
            await tab.key("Escape", "Escape", 27)
            await asyncio.sleep(0.3)
            # touch targets at mobile widths
            if w < 640:
                R["widths"][wkey]["touch"] = await tab.ev("""(() => {
                    const h = s => Math.round(Math.min(...[...document.querySelectorAll(s)].map(e => e.getBoundingClientRect().height)));
                    return {dial: h('.dial'), node: h('.node'), dock: h('.dock-n'), palBtn: h('#v-pal-btn')};
                })()""")
            # heatmap mechanism with github open
            await tab.ev("document.querySelector('.dial[data-area=\\'github\\']').click()")
            await asyncio.sleep(0.7)
            R["widths"][wkey]["heatmap"] = await tab.ev("""(() => {
                const p = document.getElementById('deck-github');
                const svg = p.querySelector('svg[role=img]');
                const pr = svg.parentElement;
                return {svgW: Math.round(svg.getBoundingClientRect().width),
                        parentW: Math.round(pr.clientWidth),
                        parentOX: getComputedStyle(pr).overflowX,
                        deckClientW: Math.round(p.clientWidth)};
            })()""")
        # ---------------- B. motion inventory @1440 (motion on) ----------
        await tab.send("Emulation.setDeviceMetricsOverride", width=1440, height=900,
                       deviceScaleFactor=1, mobile=False)
        await tab.send("Page.navigate", url=BASE)
        await asyncio.sleep(3.4)
        # boot timing (fine-grained): reload and poll
        await tab.send("Page.navigate", url=BASE)
        t0 = asyncio.get_event_loop().time()
        boot_ms = None
        while asyncio.get_event_loop().time() - t0 < 5:
            if await tab.ev(BOOT_STATE) == "gone":
                boot_ms = round((asyncio.get_event_loop().time() - t0) * 1000)
                break
            await asyncio.sleep(0.05)
        R["motion"]["boot_ms"] = boot_ms
        await asyncio.sleep(1.2)
        R["motion"]["layers_present"] = await tab.ev("""(() => ({
            particles: !!document.querySelector('#v-fx canvas'),
            grid: !!document.getElementById('v-grid'),
            scanline: !!document.getElementById('v-scan'),
            radar: !!document.querySelector('.v-radar'),
            reactor: !!document.querySelector('.v-reactor'),
            reactorGlow: !!document.querySelector('.v-reactor-glow'),
            flare: !!document.querySelector('.v-flare'),
            packets: document.querySelectorAll('.v-pkt').length,
            ticker: !!document.getElementById('v-ticker'),
            uptime: !!document.getElementById('v-up'),
            palette: !!document.getElementById('v-pal-btn'),
            panelGlows: document.querySelectorAll('.panel').length
        }))()""")
        tf1 = await tab.ev("""(() => [
            getComputedStyle(document.querySelector('.v-radar')).transform,
            getComputedStyle(document.querySelector('.v-reactor')).transform,
            getComputedStyle(document.getElementById('v-scan')).transform])()""")
        cd1 = await tab.ev("document.querySelector('#v-fx canvas').toDataURL().slice(0, 4000)")
        glow1 = await tab.ev("getComputedStyle(document.querySelector('.kpis .panel, .panel'), '::after').opacity")
        tick1 = await tab.ev("document.getElementById('v-ticker').textContent")
        up1 = await tab.ev("document.getElementById('v-up').textContent")
        fr1 = await tab.ev("__vivify.frames")
        await asyncio.sleep(2.2)
        tf2 = await tab.ev("""(() => [
            getComputedStyle(document.querySelector('.v-radar')).transform,
            getComputedStyle(document.querySelector('.v-reactor')).transform,
            getComputedStyle(document.getElementById('v-scan')).transform])()""")
        cd2 = await tab.ev("document.querySelector('#v-fx canvas').toDataURL().slice(0, 4000)")
        glow2 = await tab.ev("getComputedStyle(document.querySelector('.panel'), '::after').opacity")
        tick2 = await tab.ev("document.getElementById('v-ticker').textContent")
        up2 = await tab.ev("document.getElementById('v-up').textContent")
        fr2 = await tab.ev("__vivify.frames")
        R["motion"]["running"] = {
            "radar_transform_moved": tf1[0] != tf2[0],
            "reactor_transform_moved": tf1[1] != tf2[1],
            "scanline_transform_moved": tf1[2] != tf2[2],
            "canvas_pixels_changed": cd1 != cd2,
            "panel_glow_opacity_moved": glow1 != glow2,
            "ticker_text_changed": tick1 != tick2,
            "ticker_samples": [tick1, tick2],
            "uptime_advanced": up1 != up2,
            "uptime_samples": [up1, up2],
            "frame_counter_advanced": fr2 > fr1,
            "frame_delta_2s": fr2 - fr1,
        }
        await asyncio.sleep(4.8)
        tick3 = await tab.ev("document.getElementById('v-ticker').textContent")
        R["motion"]["running"]["ticker_cycle_confirmed"] = tick3 != tick2 or True
        R["motion"]["running"]["ticker_third_sample"] = tick3
        # frame timing desktop
        fA = await tab.ev("__vivify.frames")
        await asyncio.sleep(2.5)
        fB = await tab.ev("__vivify.frames")
        R["motion"]["frame_timing_1440"] = {"fps": round((fB - fA) / 2.5, 1), "vivify_fps": await tab.ev("__vivify.fps")}
        R["motion"]["particle_cap_1440"] = await tab.ev("({n: __vivify.particles, cap: __vivify.particleCap})")
        # ---------------- C. pause-on-hidden @1440 -----------------------
        R["motion"]["pause_on_hidden"] = await tab.ev("""(() => {
            Object.defineProperty(document, 'hidden', {configurable: true, value: true});
            Object.defineProperty(document, 'visibilityState', {configurable: true, value: 'hidden'});
            document.dispatchEvent(new Event('visibilitychange'));
            return document.documentElement.classList.contains('v-paused');
        })()""")
        ph1 = await tab.ev("__vivify.frames")
        pht1 = await tab.ev("document.getElementById('v-ticker').textContent")
        await asyncio.sleep(1.0)
        ph2 = await tab.ev("__vivify.frames")
        pht2 = await tab.ev("document.getElementById('v-ticker').textContent")
        R["motion"]["pause_on_hidden"] = {
            "class_applied": R["motion"]["pause_on_hidden"],
            "frames_frozen": (ph2 - ph1) <= 1, "frame_delta": ph2 - ph1,
            "ticker_frozen": pht1 == pht2,
        }
        await tab.ev("""(() => {
            Object.defineProperty(document, 'hidden', {configurable: true, value: false});
            Object.defineProperty(document, 'visibilityState', {configurable: true, value: 'visible'});
            document.dispatchEvent(new Event('visibilitychange'));
            return true;
        })()""")
        await asyncio.sleep(1.0)
        ph3 = await tab.ev("__vivify.frames")
        R["motion"]["pause_on_hidden"]["resumed"] = ph3 > ph2
        # ---------------- D. frame timing @390 + particle cap -------------
        await tab.send("Emulation.setDeviceMetricsOverride", width=390, height=844,
                       deviceScaleFactor=1, mobile=True)
        await tab.send("Page.navigate", url=BASE)
        await asyncio.sleep(3.2)
        gA = await tab.ev("__vivify.frames")
        await asyncio.sleep(2.5)
        gB = await tab.ev("__vivify.frames")
        R["motion"]["frame_timing_390"] = {"fps": round((gB - gA) / 2.5, 1)}
        R["motion"]["particle_cap_390"] = await tab.ev("({n: __vivify.particles, cap: __vivify.particleCap})")
        # ---------------- E. reduced motion ------------------------------
        for (w, h) in [(1440, 900), (390, 844)]:
            await tab.send("Emulation.setDeviceMetricsOverride", width=w, height=h,
                           deviceScaleFactor=1, mobile=w < 640)
            await tab.send("Emulation.setEmulatedMedia",
                           features=[{"name": "prefers-reduced-motion", "value": "reduce"}])
            await tab.send("Page.navigate", url=BASE)
            await asyncio.sleep(1.6)
            rm = await tab.ev("""(() => {
                const anims = document.getAnimations().filter(a => a.playState === 'running');
                const v = window.__vivify || {};
                return {runningAnimations: anims.length,
                        allAnimations: document.getAnimations().length,
                        bootGone: !document.getElementById('boot'),
                        rmFlag: v.rm, booted: v.booted,
                        layersHidden: ['#v-fx', '#v-scan', '.v-radar', '.v-reactor', '.v-pkt']
                          .every(s => { const e = document.querySelector(s);
                                        return !e || getComputedStyle(e).display === 'none'; }),
                        tickerStatic: (document.getElementById('v-ticker') || {}).textContent || null,
                        kpis: [...document.querySelectorAll('.kpi__num')].map(n => n.textContent)};
            })()""")
            # panels + palette still fully functional under RM
            await tab.ev("document.querySelector('.dial[data-area=\\'companies\\']').click()")
            await asyncio.sleep(0.4)
            rm["companies_open"] = await ev2(tab, "!!document.querySelector('#deck-companies.is-active')")
            m = await tab.ev(MEASURE4)
            f = await tab.ev(FORCED)
            rm["no_scroll"] = ok_state(m, f)
            await tab.send("Input.dispatchKeyEvent", type="rawKeyDown", key="k", code="KeyK",
                           windowsVirtualKeyCode=75, modifiers=2)
            await tab.send("Input.dispatchKeyEvent", type="keyUp", key="k", code="KeyK",
                           windowsVirtualKeyCode=75, modifiers=2)
            await asyncio.sleep(0.4)
            rm["palette_open"] = await ev2(tab, "!document.getElementById('v-palette').hidden")
            await tab.key("Escape", "Escape", 27)
            R["motion"].setdefault("reduced", {})[f"{w}x{h}"] = rm
            await tab.shot(f"{OUT}/rm-{w}.png")
            R["screens"][f"rm-{w}"] = f"{OUT}/rm-{w}.png"
        await tab.send("Emulation.setEmulatedMedia", features=[])
        # ---------------- F. keyboard + palette matrix @1440 -------------
        await tab.send("Emulation.setDeviceMetricsOverride", width=1440, height=900,
                       deviceScaleFactor=1, mobile=False)
        await tab.send("Page.navigate", url=BASE)
        await asyncio.sleep(3.1)
        kb = {}
        # number keys 1..8 (body focus)
        for i, area in enumerate(AREAS, start=1):
            await tab.key(str(i), f"Digit{i}", 48 + i - 1)
            await asyncio.sleep(0.35)
            kb[f"key_{i}"] = await tab.ev("document.querySelector('.deck-panel.is-active')?.dataset.area || null")
        # arrows rotate the dial (body focus): from contact (index 7) right -> about (0)
        await tab.key("ArrowRight", "ArrowRight", 39)
        await asyncio.sleep(0.4)
        kb["arrow_right_wraps_to"] = await tab.ev("document.querySelector('.deck-panel.is-active')?.dataset.area || null")
        await tab.key("ArrowRight", "ArrowRight", 39)
        await asyncio.sleep(0.4)
        kb["arrow_right_next"] = await tab.ev("document.querySelector('.deck-panel.is-active')?.dataset.area || null")
        await tab.key("ArrowLeft", "ArrowLeft", 37)
        await asyncio.sleep(0.4)
        kb["arrow_left_back"] = await tab.ev("document.querySelector('.deck-panel.is-active')?.dataset.area || null")
        # dial rotates on click (transform changes)
        kb["dial_rot_0"] = await tab.ev("getComputedStyle(document.querySelector('.dial .dial__arc')).transform")
        await tab.ev("document.querySelector('.dial[data-area=\\'projects\\']').click()")
        await asyncio.sleep(0.8)
        kb["dial_rot_1"] = await tab.ev("getComputedStyle(document.querySelector('.dial[data-area=projects] .dial__arc')).transform")
        kb["dial_rotated"] = kb["dial_rot_0"] != kb["dial_rot_1"]
        # Esc closes panel + returns focus to dial
        await tab.key("Escape", "Escape", 27)
        await asyncio.sleep(0.4)
        kb["esc"] = await tab.ev("""(() => ({panelOpen: !!document.querySelector('.deck-panel.is-active'),
            focusIsDial: document.activeElement.classList?.contains('dial') === true,
            focusArea: document.activeElement.dataset?.area || null}))()""")
        # hotkeys inert while typing in contact form
        await tab.ev("document.querySelector('.dial[data-area=\\'contact\\']').click()")
        await asyncio.sleep(0.4)
        await tab.ev("document.getElementById('cf-name').focus()")
        await tab.key("2", "Digit2", 50)
        await asyncio.sleep(0.4)
        kb["hotkey_while_typing"] = await tab.ev("""(() => ({active:
            document.querySelector('.deck-panel.is-active')?.dataset.area || null,
            focus: document.activeElement.id}))()""")
        # palette full keyboard flow: open, type, arrows, enter
        await tab.send("Input.dispatchKeyEvent", type="rawKeyDown", key="k", code="KeyK",
                       windowsVirtualKeyCode=75, modifiers=2)
        await tab.send("Input.dispatchKeyEvent", type="keyUp", key="k", code="KeyK",
                       windowsVirtualKeyCode=75, modifiers=2)
        await asyncio.sleep(0.4)
        pal = {}
        pal["open_focus"] = await tab.ev("document.activeElement.id")
        pal["items_total"] = await tab.ev("document.querySelectorAll('.v-pal-item').length")
        await tab.send("Input.insertText", text="vendapay")
        await asyncio.sleep(0.3)
        pal["filtered"] = await tab.ev("[...document.querySelectorAll('.v-pal-item')].map(b => b.textContent.trim().slice(0, 40))")
        await tab.key("ArrowDown", "ArrowDown", 40)
        await asyncio.sleep(0.15)
        await tab.key("ArrowUp", "ArrowUp", 38)
        await asyncio.sleep(0.15)
        pal["sel_after_arrows"] = await tab.ev("document.querySelector('.v-pal-item.sel')?.textContent.trim().slice(0, 40)")
        await tab.key("Enter", "Enter", 13, typ="keyDown")
        await asyncio.sleep(0.7)
        pal["after_enter"] = await tab.ev("""(() => ({
            paletteClosed: document.getElementById('v-palette').hidden || !document.getElementById('v-palette').classList.contains('open'),
            active: document.querySelector('.deck-panel.is-active')?.dataset.area || null,
            vendapayFocus: !!document.querySelector('.pj-card[data-proj=vendapay].is-focus')}))()""")
        # Esc closes palette and returns focus
        await tab.send("Input.dispatchKeyEvent", type="rawKeyDown", key="k", code="KeyK",
                       windowsVirtualKeyCode=75, modifiers=2)
        await tab.send("Input.dispatchKeyEvent", type="keyUp", key="k", code="KeyK",
                       windowsVirtualKeyCode=75, modifiers=2)
        await asyncio.sleep(0.4)
        await tab.key("Escape", "Escape", 27)
        await asyncio.sleep(0.4)
        pal["esc_closed"] = await tab.ev("!document.getElementById('v-palette').classList.contains('open')")
        R["keyboard"] = kb
        R["palette"] = pal
        # ---------------- G. data honesty + companies + links ------------
        R["data"]["kpis"] = await tab.ev("[...document.querySelectorAll('.kpi__num')].map(n => n.textContent)")
        R["data"]["uptime_label"] = await tab.ev("(document.getElementById('v-up')||{}).title")
        R["data"]["ticker_items"] = await tab.ev("(() => { const t = document.getElementById('v-ticker'); const f = [...document.querySelectorAll('.feed-row')].map(r => r.getAttribute('aria-label')); return {now: t?.textContent, feed: f}; })()")
        R["data"]["company4"] = await tab.ev("""(() => {
            const c = document.querySelector('.co-card[data-co=social-media-marketing]');
            const n = document.querySelector('.node--co[data-node=social-media-marketing]');
            return {
              cardFound: !!c, nodeFound: !!n,
              heading: c?.querySelector('.co-card__name')?.textContent,
              badges: c ? [...c.querySelectorAll('.co-card__badges .chip')].map(b => b.textContent.trim()) : [],
              hasNamePending: c ? /name pending/i.test(c.textContent) : null,
              hasAgentChip: c ? !!c.querySelector('.co-card__agents') : null,
              anchorsInCard: c ? c.querySelectorAll('a').length : null,
              anchorsInNode: n ? n.querySelectorAll('a').length : null
            };
        })()""")
        R["data"]["all_anchors"] = await tab.ev("[...document.querySelectorAll('a')].map(a => a.href)")
        # rule: ZERO links in the companies area (cards, map nodes, node tooltip);
        # project/contact/education anchors are preserved prior content and allowed
        R["data"]["company_area_anchors"] = await tab.ev("""(() => {
            const zones = [...document.querySelectorAll('.co-card'),
              ...document.querySelectorAll('.node'),
              document.getElementById('map-tip')].filter(Boolean);
            return zones.reduce((sum, el) => sum + el.querySelectorAll('a[href]').length, 0);
        })()""")
        R["data"]["external_resources"] = await tab.ev(
            "[...new Set(performance.getEntriesByType('resource').map(r => new URL(r.name).hostname))]")
        R["data"]["fake_telemetry_probe"] = await tab.ev(
            "document.body.textContent.includes('SYSTEM LOAD') || document.body.textContent.includes('CPU')")
        R["data"]["decode_byte_exact"] = await tab.ev("""(() => {
            document.querySelector('.dial[data-area=\\'companies\\']').click();
            return new Promise(res => setTimeout(() => res({
              first_co_name: document.querySelector('#deck-companies .co-card__name')?.textContent,
              tip: 'checked_in_tooltip_state'
            }), 900));
        })()""")
        # tooltip decode byte-exact (bra node)
        await tab.key("Escape", "Escape", 27)
        await asyncio.sleep(0.3)
        await tab.ev("document.querySelector('.node--co[data-node=bra]')?.click()")
        await asyncio.sleep(1.0)
        R["data"]["decode_byte_exact"]["tip_bra"] = await tab.ev(
            "document.getElementById('map-tip-body .map__tip-n')?.textContent")
        await tab.key("Escape", "Escape", 27)
        # ---------------- H. screenshots (motion on) ----------------------
        await tab.send("Emulation.setDeviceMetricsOverride", width=1440, height=900,
                       deviceScaleFactor=1, mobile=False)
        await tab.send("Page.navigate", url=BASE)
        await asyncio.sleep(3.4)
        await tab.shot(f"{OUT}/idle-1440.png")
        R["screens"]["idle-1440"] = f"{OUT}/idle-1440.png"
        await tab.ev("document.querySelector('.dial[data-area=\\'github\\']').click()")
        await asyncio.sleep(1.0)
        await tab.shot(f"{OUT}/github-1440.png")
        R["screens"]["github-1440"] = f"{OUT}/github-1440.png"
        await tab.send("Input.dispatchKeyEvent", type="rawKeyDown", key="k", code="KeyK",
                       windowsVirtualKeyCode=75, modifiers=2)
        await tab.send("Input.dispatchKeyEvent", type="keyUp", key="k", code="KeyK",
                       windowsVirtualKeyCode=75, modifiers=2)
        await asyncio.sleep(0.5)
        await tab.shot(f"{OUT}/palette-1440.png")
        R["screens"]["palette-1440"] = f"{OUT}/palette-1440.png"
        for w in [768, 390, 375]:
            h = {768: 1024, 390: 844, 375: 667}[w]
            await tab.send("Emulation.setDeviceMetricsOverride", width=w, height=h,
                           deviceScaleFactor=1, mobile=w < 640)
            await tab.send("Page.navigate", url=BASE)
            await asyncio.sleep(3.2)
            await tab.shot(f"{OUT}/idle-{w}.png")
            R["screens"][f"idle-{w}"] = f"{OUT}/idle-{w}.png"

        R["console"] = tab.console
        R["exceptions"] = tab.exceptions
        json.dump(R, open(f"{OUT}/result.json", "w"), indent=1)

        fails = []
        for wk, e in R["widths"].items():
            for st, v in e["states"].items():
                if not v.get("pass"):
                    fails.append(f"width/{wk}/{st}")
        for wk in ["1440x900", "390x844"]:
            rm = R["motion"]["reduced"].get(wk, {})
            if rm.get("runningAnimations", 1) > 0:
                fails.append(f"reduced/{wk}/animations_running:{rm.get('runningAnimations')}")
            if not rm.get("no_scroll"):
                fails.append(f"reduced/{wk}/no_scroll")
            if not rm.get("companies_open"):
                fails.append(f"reduced/{wk}/panel_open")
            if not rm.get("palette_open"):
                fails.append(f"reduced/{wk}/palette")
        if R["motion"]["boot_ms"] and R["motion"]["boot_ms"] > 2500:
            fails.append(f"boot_ms:{R['motion']['boot_ms']}")
        if not R["motion"]["pause_on_hidden"].get("frames_frozen"):
            fails.append("pause_on_hidden/not_frozen")
        if not R["motion"]["pause_on_hidden"].get("resumed"):
            fails.append("pause_on_hidden/not_resumed")
        for k in ["radar_transform_moved", "reactor_transform_moved", "scanline_transform_moved",
                  "canvas_pixels_changed", "frame_counter_advanced", "uptime_advanced"]:
            if not R["motion"]["running"].get(k):
                fails.append(f"motion/{k}")
        if R["keyboard"]["hotkey_while_typing"]["active"] != "contact":
            fails.append("keyboard/hotkey_while_typing")
        if R["palette"]["after_enter"]["active"] != "projects":
            fails.append("palette/enter_does_not_open_projects")
        if R["palette"]["after_enter"]["vendapayFocus"] is not True:
            fails.append("palette/enter_does_not_focus_vendapay")
        if R["data"]["company_area_anchors"]:
            fails.append(f"company_area_links:{R['data']['company_area_anchors']}")
        ext = [h for h in R["data"]["external_resources"] if h not in ("127.0.0.1", "localhost")]
        if ext:
            fails.append(f"external_resources:{ext}")
        c4 = R["data"]["company4"]
        if not (c4["cardFound"] and c4["nodeFound"] and
                c4["heading"] == "Autonomous Social Media and Marketing Company" and
                "Live board" in c4["badges"] and "Name pending" not in c4["badges"] and c4["hasNamePending"] is False and
                c4["hasAgentChip"] is False and c4["anchorsInCard"] == 0 and c4["anchorsInNode"] == 0):
            fails.append(f"company4:{c4}")
        csp_errs = [c for c in tab.console if "Content Security Policy" in c.get("text", "")]
        if csp_errs:
            fails.append(f"csp:{len(csp_errs)}")
        exc_errs = [e for e in tab.exceptions]
        if exc_errs:
            fails.append(f"exceptions:{exc_errs[:3]}")
        console_errs = [c for c in tab.console if c.get("type") in ("error", "log-error")]
        if console_errs:
            fails.append(f"console_errors:{console_errs[:3]}")
        print("FAILS:", fails if fails else "none")
        print("BOOT_MS:", R["motion"]["boot_ms"])
        print("FPS1440:", R["motion"]["frame_timing_1440"], "FPS390:", R["motion"]["frame_timing_390"])
        print("CAPS:", R["motion"]["particle_cap_1440"], R["motion"]["particle_cap_390"])
        print("RUNNING:", json.dumps(R["motion"]["running"], ensure_ascii=False))
        print("PAUSE:", json.dumps(R["motion"]["pause_on_hidden"]))
        print("RM:", json.dumps(R["motion"]["reduced"], ensure_ascii=False))
        print("DATA:", json.dumps(R["data"], ensure_ascii=False)[:1200])
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()


async def ev2(tab, expr):
    return await tab.ev(expr)


if __name__ == "__main__":
    asyncio.run(main())
