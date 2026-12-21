#!/usr/bin/env python3
"""BRA-84 v3 verification — CDP against headless Chromium on 8095.
Evidence: overflow/no-scroll matrix per width+state, forced-scroll, offenders,
console errors, geometry, reduced-motion, keyboard, no-JS, screenshots."""
import asyncio, base64, json, os, re, subprocess, urllib.request

PORT = 9333
OUT = "/root/.hermes/cache/scratch/v3-verify"
os.makedirs(OUT, exist_ok=True)
BIN = "/root/.hermes/tools/chromium-1254/chrome-linux64/chrome"
if not os.path.exists(BIN):
    import glob
    cands = glob.glob("/root/.hermes/tools/chromium-1254/**/chrome", recursive=True)
    BIN = cands[0] if cands else None
print("chrome:", BIN)

import websockets

async def http_json(path):
    with urllib.request.urlopen(f"http://127.0.0.1:{PORT}{path}", timeout=10) as r:
        return json.loads(r.read())

class Tab:
    def __init__(self, ws_url):
        self.ws_url = ws_url
        self.console = []
        self.exceptions = []
        self.pending = {}
    async def open(self):
        self.ws = await websockets.connect(self.ws_url, max_size=2**25)
        self.pump = asyncio.create_task(self._pump())
        await self.send("Page.enable")
        await self.send("Runtime.enable")
        await self.send("Log.enable")
    async def _pump(self):
        try:
            while True:
                raw = await self.ws.recv()
                msg = json.loads(raw)
                mid = msg.get("id")
                if mid in self.pending:
                    self.pending.pop(mid).set_result(msg)
                else:
                    self._route(msg)
        except Exception:
            pass
    def _route(self, msg):
        m = msg.get("method", "")
        if m == "Runtime.consoleAPICalled":
            p = msg["params"]
            txt = " ".join(str(a.get("value", a.get("description", ""))) for a in p.get("args", []))
            self.console.append({"type": p.get("type"), "text": txt[:280]})
        elif m == "Runtime.exceptionThrown":
            d = msg.get("params", {}).get("exceptionDetails", {})
            self.exceptions.append(str(d.get("exception", {}).get("description", d.get("text", "")))[:280])
        elif m == "Log.entryAdded":
            e = msg.get("params", {}).get("entry", {})
            if e.get("level") == "error":
                self.console.append({"type": "log-error", "text": e.get("text", "")[:280]})
    async def send(self, method, **params):
        mid = len(self.pending) + 1
        fut = asyncio.get_running_loop().create_future()
        self.pending[mid] = fut
        await self.ws.send(json.dumps({"id": mid, "method": method, "params": params}))
        msg = await asyncio.wait_for(fut, timeout=30)
        if "error" in msg:
            raise RuntimeError(f"{method}: {msg['error']}")
        return msg.get("result", {})
    async def ev(self, expr):
        r = await self.send("Runtime.evaluate", expression=expr, returnByValue=True, awaitPromise=True)
        return r.get("result", {}).get("value")
    async def shot(self, path):
        r = await self.send("Page.captureScreenshot", format="png")
        open(path, "wb").write(base64.b64decode(r["data"]))
    async def key(self, k, code, vk, typ="rawKeyDown"):
        await self.send("Input.dispatchKeyEvent", type=typ, key=k, code=code, windowsVirtualKeyCode=vk)
        await self.send("Input.dispatchKeyEvent", type="keyUp", key=k, code=code, windowsVirtualKeyCode=vk)

MEASURE = r"""
(() => {
  const d = document.documentElement, b = document.body;
  const offenders = [];
  document.querySelectorAll('body *').forEach(el => {
    if (el.id === 'boot') return;
    const r = el.getBoundingClientRect();
    if (r.width === 0 && r.height === 0) return;
    if (r.right > innerWidth + 1 || r.left < -1 || r.bottom > innerHeight + 1 || r.top < -1) {
      const pos = getComputedStyle(el).position;
      const cn = (el.className && el.className.baseVal === undefined) ? String(el.className).split(' ')[0] : 'svg';
      offenders.push(el.tagName + '.' + cn + ' pos=' + pos + ' r=' + Math.round(r.right) + ' b=' + Math.round(r.bottom) + ' w=' + Math.round(r.width) + ' h=' + Math.round(r.height));
    }
  });
  return { iw: innerWidth, ih: innerHeight, docSW: d.scrollWidth, docSH: d.scrollHeight,
           sx: scrollX, sy: scrollY, offenders: offenders.slice(0, 10), offenderCount: offenders.length };
})()
"""

FORCED = r"""
(async () => {
  const d = document.documentElement, b = document.body;
  scrollTo(0, 9999); scrollTo(9999, 0); scrollTo(9999, 9999);
  window.dispatchEvent(new WheelEvent('wheel', {deltaY: 600, bubbles: true}));
  window.dispatchEvent(new KeyboardEvent('keydown', {key: 'PageDown', bubbles: true}));
  window.dispatchEvent(new KeyboardEvent('keydown', {key: 'ArrowDown', bubbles: true}));
  d.scrollTop = 500; d.scrollLeft = 500; b.scrollTop = 500; b.scrollLeft = 500;
  await new Promise(r => setTimeout(r, 150));
  return {after: [scrollX, scrollY]};
})()
"""

GEOM = r"""
(() => {
  const vis = s => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect();
    return {x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height),
            visible: r.width > 0 && r.height > 0 && r.bottom > 0 && r.right > 0 && r.top < innerHeight}; };
  return { dialArray: vis('.rail__nav'), map: vis('.map__body'), core: vis('.node--core'),
           header: vis('.topbar'), kpis: vis('.kpis'), deck: vis('.deck'),
           activeArea: document.querySelector('.deck-panel.is-active')?.dataset.area || null,
           tipOpen: !document.getElementById('map-tip').hidden };
})()
"""

AREAS = ["about", "skills", "experience", "education", "projects", "companies", "github", "contact"]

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
                tabs = await http_json("/json/list")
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
        result = {"widths": {}, "console": [], "exceptions": [], "screens": {}}

        for (w, h) in [(375, 667), (390, 844), (768, 1024), (1440, 900)]:
            await tab.send("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=1, mobile=w < 640)
            await tab.send("Page.navigate", url="http://127.0.0.1:8095/")
            await asyncio.sleep(2.7)
            entry = {"states": {}}
            idle = await tab.ev(MEASURE)
            forced = await tab.ev(FORCED)
            ok = idle["docSW"] <= idle["iw"] and idle["docSH"] <= idle["ih"] + 1 and forced["after"] == [0, 0]
            entry["states"]["idle"] = {"pass": ok, "docSW": idle["docSW"], "docSH": idle["docSH"],
                                       "iw": idle["iw"], "ih": idle["ih"], "forced": forced,
                                       "offenders": idle["offenderCount"]}
            if idle["offenders"]:
                entry["states"]["idle"]["offender_list"] = idle["offenders"]
            for area in AREAS:
                await tab.ev(f"document.querySelector('.dial[data-area=\\'{area}\\']').click()")
                await asyncio.sleep(0.5)
                m = await tab.ev(MEASURE)
                f = await tab.ev(FORCED)
                ok = m["docSW"] <= m["iw"] and m["docSH"] <= m["ih"] + 1 and f["after"] == [0, 0]
                st = {"pass": ok, "docSW": m["docSW"], "docSH": m["docSH"], "forced": f, "offenders": m["offenderCount"]}
                if m["offenders"]:
                    st["offender_list"] = m["offenders"]
                entry["states"][area] = st
            await tab.ev("document.querySelector('.node--co')?.click()")
            await asyncio.sleep(0.5)
            m = await tab.ev(MEASURE)
            f = await tab.ev(FORCED)
            g = await tab.ev(GEOM)
            ok = m["docSW"] <= m["iw"] and m["docSH"] <= m["ih"] + 1 and f["after"] == [0, 0]
            entry["states"]["tooltip"] = {"pass": ok, "docSW": m["docSW"], "docSH": m["docSH"],
                                          "forced": f, "offenders": m["offenderCount"], "geom": g}
            await tab.key("Escape", "Escape", 27)
            await tab.key("Escape", "Escape", 27)
            await asyncio.sleep(0.3)
            result["widths"][f"{w}x{h}"] = entry

        for w in [1440, 768, 390, 375]:
            h = {1440: 900, 768: 1024, 390: 844, 375: 667}[w]
            await tab.send("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=1, mobile=w < 640)
            await tab.send("Page.navigate", url="http://127.0.0.1:8095/")
            await asyncio.sleep(2.7)
            p = f"{OUT}/idle-{w}.png"
            await tab.shot(p)
            result["screens"][str(w)] = p

        # reduced motion @1440
        await tab.send("Emulation.setDeviceMetricsOverride", width=1440, height=900, deviceScaleFactor=1, mobile=False)
        await tab.send("Emulation.setEmulatedMedia", features=[{"name": "prefers-reduced-motion", "value": "reduce"}])
        await tab.send("Page.navigate", url="http://127.0.0.1:8095/")
        await asyncio.sleep(1.4)
        result["reduced_motion"] = await tab.ev("""(() => {
            const b = document.getElementById('boot');
            const okBoot = !b || b.classList.contains('is-done');
            document.querySelector('.dial[data-area=\\'companies\\']').click();
            const a1 = !!document.querySelector('#deck-companies.is-active');
            document.querySelector('.dial[data-area=\\'github\\']').click();
            const a2 = !!document.querySelector('#deck-github.is-active');
            return {bootHandled: okBoot, companiesOpen: a1, githubOpen: a2};
        })()""")

        # keyboard @1440 (real key events)
        await tab.send("Emulation.setEmulatedMedia", features=[])
        await tab.send("Page.navigate", url="http://127.0.0.1:8095/")
        await asyncio.sleep(2.7)
        await tab.key("Tab", "Tab", 9, typ="keyDown")
        focused = await tab.ev("document.activeElement.className + '|' + (document.activeElement.dataset?.area || '')")
        await tab.key("Enter", "Enter", 13, typ="keyDown")
        await asyncio.sleep(0.5)
        afterEnter = await tab.ev("document.querySelector('.deck-panel.is-active')?.dataset.area || null")
        await tab.key("Escape", "Escape", 27)
        await asyncio.sleep(0.4)
        afterEsc = await tab.ev("({panelOpen: !!document.querySelector('.deck-panel.is-active'), focusOnDial: document.activeElement.classList?.contains('dial') === true})")
        # hotkey while typing must be inert
        await tab.ev("document.querySelector('.dial[data-area=\\'contact\\']').click()")
        await asyncio.sleep(0.4)
        await tab.ev("document.getElementById('cf-name').focus()")
        await tab.key("2", "Digit2", 50)
        await asyncio.sleep(0.4)
        typingCheck = await tab.ev("({active: document.querySelector('.deck-panel.is-active')?.dataset.area || null, focus: document.activeElement.id})")
        result["keyboard"] = {"firstTabFocus": focused, "afterEnter": afterEnter, "afterEsc": afterEsc,
                              "hotkey2WhileTyping": typingCheck}

        # no-JS, part A: CSS no-JS guards (script stripped + noscript styles emulated,
        # JS still on so we can probe). Emulates a real JS-off browser: no module runs
        # and the <noscript> stylesheet applies.
        html = urllib.request.urlopen("http://127.0.0.1:8095/").read().decode()
        m_ns = re.search(r"<noscript>(.*?)</noscript>", html, re.S)
        noscript_css = ""
        if m_ns:
            m_s = re.search(r"<style>(.*?)</style>", m_ns.group(1), re.S)
            noscript_css = m_s.group(1) if m_s else ""
        nojs = html.replace('<script type="module" src="assets/js/cockpit.js"></script>',
                            "<style data-nojs-emulation>" + noscript_css + "</style>")
        # drop the CSP meta from the TEST copy so the injected emulation styles don't
        # log violations into the tab console (the real page is checked separately)
        nojs = re.sub(r'<meta http-equiv="Content-Security-Policy" content="[^"]*">', "", nojs)
        tmp = "/root/portfolio/site/.nojs-tmp.html"
        open(tmp, "w").write(nojs)
        result["nojs"] = {}
        try:
            await tab.send("Page.navigate", url="http://127.0.0.1:8095/.nojs-tmp.html")
            await asyncio.sleep(1.8)
            result["nojs"]["css_guards"] = await tab.ev("""(() => {
                const panels = [...document.querySelectorAll('.deck-panel')].map(p => getComputedStyle(p).display);
                const boot = document.getElementById('boot');
                const bootVisible = !!boot && getComputedStyle(boot).display !== 'none';
                const body = document.body.textContent || '';
                return {panelDisplays: panels, allPanelsVisible: panels.every(d => d !== 'none'),
                        bootStillVisible: bootVisible,
                        contentInDom: {vendapay: body.includes('VendaPay'),
                                       companies: body.includes('Autonomous Trade Signal Generator'),
                                       contact: body.includes('CONTACT')}};
            })()""")
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)
        # no-JS, part B: accessibility-tree reachability on the same emulated no-JS page
        try:
            tree = (await tab.send("Accessibility.getFullAXTree")).get("nodes", [])
            texts = []
            for n in tree:
                name = (n.get("name") or {}).get("value")
                if name:
                    texts.append(name)
            joined = " | ".join(texts)
            probes = ["VendaPay", "Bramwel", "OPERATOR", "SKILLS", "EXPERIENCE", "EDUCATION",
                      "PROJECTS", "COMPANIES", "GITHUB", "CONTACT", "Autonomous Trade Signal Generator"]
            found = {p: (p in joined) for p in probes}
            bootInTree = "BOOT SEQUENCE" in joined
            result["nojs"]["axtree"] = {
                "mode": "script-stripped + noscript-css-emulated",
                "nodes": len(tree),
                "probes": found,
                "allFound": all(found.values()),
                "bootVisible": bootInTree,
            }
        finally:
            pass
        # no-JS, part C: static guarantee in the served page itself
        ns_ok = bool(m_ns) and "#boot{display:none}" in (m_ns.group(1) if m_ns else "")
        result["nojs"]["noscript_block"] = {"present": bool(m_ns), "hides_boot": ns_ok}

        result["console"] = tab.console
        result["exceptions"] = tab.exceptions
        json.dump(result, open(f"{OUT}/result.json", "w"), indent=1)
        print("CONSOLE:", json.dumps(tab.console[:20]))
        print("EXC:", json.dumps(tab.exceptions[:10]))
        print("RM:", json.dumps(result["reduced_motion"]))
        print("KB:", json.dumps(result["keyboard"]))
        print("NOJS:", json.dumps(result["nojs"]))
        fails = [f"{wk}/{st}" for wk, e in result["widths"].items() for st, v in e["states"].items() if not v.get("pass")]
        csp_errs = [c for c in tab.console if "Content Security Policy" in c.get("text", "")]
        if csp_errs:
            fails.append("console/csp-violations:%d" % len(csp_errs))
        print("CSP VIOLATIONS:", len(csp_errs))
        print("FAILS:", fails if fails else "none")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()

if __name__ == "__main__":
    asyncio.run(main())
