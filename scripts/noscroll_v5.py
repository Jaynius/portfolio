#!/usr/bin/env python3
"""No-scroll / overflow measurement for the v6 ANCHORED popup: idle + popups
open (incl. mid-animation worst frame) at four widths.
Checks document scrollWidth/scrollHeight vs innerWidth/innerHeight and
scrollX/scrollY, at 375x667, 390x844, 768x1024, 1440x900. Also verifies the
anchored box is fully inside the viewport (left/top >= 0, right/bottom <= vw/vh)
and that no backdrop (.holo__bd) exists."""
import asyncio, json, os, subprocess, sys, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from verify_v3 import Tab, PORT, BIN  # noqa: E402

BASE = "http://127.0.0.1:8095/"
SIZES = [(375, 667), (390, 844), (768, 1024), (1440, 900)]

METRIC = r"""
(() => {
  const de = document.documentElement;
  const holo = document.getElementById('holo');
  const open = holo && !holo.hidden;
  const box = document.getElementById('holo-box');
  const br = box ? box.getBoundingClientRect() : null;
  return {
    iw: innerWidth, ih: innerHeight,
    sw: de.scrollWidth, sh: de.scrollHeight,
    sx: scrollX, sy: scrollY,
    popup: open,
    bd: !!document.querySelector('.holo__bd'),
    boxW: br ? Math.round(br.width) : null,
    boxH: br ? Math.round(br.height) : null,
    boxLeft: br ? Math.round(br.left) : null,
    boxTop: br ? Math.round(br.top) : null,
    boxRight: br ? Math.round(br.right) : null,
    boxBottom: br ? Math.round(br.bottom) : null,
  };
})()
"""


async def one(w, h):
    proc = subprocess.Popen([BIN, "--headless=new", "--no-sandbox", "--disable-gpu",
                             f"--remote-debugging-port={PORT}", "--remote-debugging-address=127.0.0.1",
                             f"--window-size={w},{h}", "about:blank"],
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
        tab = Tab(ws); await tab.open()
        await tab.send("Emulation.setDeviceMetricsOverride", width=w, height=h,
                       deviceScaleFactor=1, mobile=w < 640)
        await tab.send("Page.navigate", url=BASE)
        await asyncio.sleep(3.2)

        def click_area(area):
            return f'document.querySelector(\'.dial[data-area="{area}"]\').click()'
        # force a scroll attempt to prove it cannot move
        await tab.send("Runtime.evaluate", expression="scrollBy(50,50);document.documentElement.scrollLeft=10;document.documentElement.scrollTop=10;", returnByValue=True)
        await asyncio.sleep(0.2)
        idle = await tab.ev(METRIC)
        # open projects; sample the MID-ANIMATION worst frame (~150ms) then settled
        await tab.ev(click_area("projects"))
        await asyncio.sleep(0.15)
        mid = await tab.ev(METRIC)
        await asyncio.sleep(0.7)
        pop = await tab.ev(METRIC)
        # swap to the tallest-content popup (experience) then companies
        await tab.ev(click_area("experience"))
        await asyncio.sleep(0.8)
        tall = await tab.ev(METRIC)
        await tab.ev(click_area("companies"))
        await asyncio.sleep(0.8)
        big = await tab.ev(METRIC)
        # Esc closes; document back to idle (no residue)
        await tab.send("Input.dispatchKeyEvent", type="rawKeyDown", key="Escape", code="Escape", windowsVirtualKeyCode=27)
        await tab.send("Input.dispatchKeyEvent", type="keyUp", key="Escape", code="Escape", windowsVirtualKeyCode=27)
        await asyncio.sleep(0.6)
        after = await tab.ev(METRIC)
        return {"size": f"{w}x{h}", "idle": idle, "pop_mid": mid, "pop_projects": pop,
                "pop_experience": tall, "pop_companies": big, "after_close": after}
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()


def verdict(d):
    out = []
    for k in ("idle", "pop_mid", "pop_projects", "pop_experience", "pop_companies", "after_close"):
        m = d[k]
        okh = m["sw"] <= m["iw"]
        okv = m["sh"] <= m["ih"]
        oks = m["sx"] == 0 and m["sy"] == 0
        fit = True
        if m["popup"] and m["boxW"] is not None:
            fit = (m["boxW"] <= m["iw"] and m["boxH"] <= m["ih"] and m["boxLeft"] >= 0
                   and m["boxTop"] >= 0 and m["boxRight"] <= m["iw"] and m["boxBottom"] <= m["ih"])
        okbd = not m["bd"]
        box = (f"BOX l={m['boxLeft']} t={m['boxTop']} r={m['boxRight']} b={m['boxBottom']} w={m['boxW']} h={m['boxH']}"
               if m["popup"] else "no-box")
        out.append(f"  {k:15s} sw={m['sw']}/{m['iw']} sh={m['sh']}/{m['ih']} sx={m['sx']} sy={m['sy']} {box} "
                   f"=> {'OK' if (okh and okv and oks and fit and okbd) else 'FAIL'}")
    return "\n".join(out)


async def main():
    results = []
    for w, h in SIZES:
        r = await one(w, h)
        results.append(r)
        print(f"\n=== {r['size']} ===")
        print(verdict(r))
    bad = [f"{r['size']}/{k}" for r in results
           for k in ("idle", "pop_mid", "pop_projects", "pop_experience", "pop_companies", "after_close")
           if not (lambda m: m["sw"] <= m["iw"] and m["sh"] <= m["ih"] and m["sx"] == 0 and m["sy"] == 0
                   and not m["bd"] and (not m["popup"] or (m["boxLeft"] >= 0 and m["boxTop"] >= 0
                                                            and m["boxRight"] <= m["iw"] and m["boxBottom"] <= m["ih"]))(r[k]))]
    print("\nNOSCROLL:", "PASS" if not bad else f"FAIL {bad}")
    print(json.dumps(results, indent=1))


if __name__ == "__main__":
    asyncio.run(main())
