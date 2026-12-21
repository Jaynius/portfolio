#!/usr/bin/env python3
"""Quick CDP screenshot helper: shot.py W H [out.png] [js-expr-to-run-first]"""
import asyncio, json, os, subprocess, sys, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from verify_v3 import Tab, PORT, BIN, OUT  # noqa: E402

BASE = "http://127.0.0.1:8095/"


async def main():
    w = int(sys.argv[1]); h = int(sys.argv[2])
    out = sys.argv[3] if len(sys.argv) > 3 else f"{OUT}/quick-{w}.png"
    pre = sys.argv[4] if len(sys.argv) > 4 else None
    proc = subprocess.Popen([BIN, "--headless=new", "--no-sandbox", "--disable-gpu",
                             f"--remote-debugging-port={PORT}", "--remote-debugging-address=127.0.0.1",
                             f"--window-size={w},{h}", "about:blank"],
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
                    ws_url = page["webSocketDebuggerUrl"]; break
            except Exception:
                pass
        tab = Tab(ws_url); await tab.open()
        await tab.send("Emulation.setDeviceMetricsOverride", width=w, height=h,
                       deviceScaleFactor=1, mobile=w < 640)
        await tab.send("Page.navigate", url=BASE)
        await asyncio.sleep(3.4)
        if pre:
            await tab.ev(pre)
            await asyncio.sleep(0.6)
        await tab.shot(out)
        print("saved", out)
    finally:
        proc.terminate()
        try: proc.wait(timeout=5)
        except Exception: proc.kill()


if __name__ == "__main__":
    asyncio.run(main())
