#!/usr/bin/env python3
"""render_dashboard.py - generate the JARVIS dashboard band inside the hero
of index.html from data/github-data.json (BRA-76 founder directive,
JARVIS-DASHBOARD-SPEC.md, 2026-12-20 08:23 UTC).

Why this exists: every NUMBER in the dashboard (bars, dials, sparkline,
log lines, strip chips) must come from the build-time GitHub snapshot,
never hand-typed. Re-run after refreshing the snapshot:

    python3 site/scripts/fetch_github_data.py
    python3 site/scripts/render_dashboard.py

Static-vs-live split:
  * This script emits the static, data-backed layer (works with JS off):
    bar meters, ring dials, sparkline polyline, reactor gauge, log lines.
  * assets/js/dashboard.js drives the live layer: EAT clock, mini
    calendar, reveal-triggered fill animations, log cadence, offscreen
    pausing. It never invents data; it only animates what is in the DOM.

Design source: /root/portfolio/design/jarvis/JARVIS-DASHBOARD-SPEC.md
Weather widget is a labeled static SIM feed (spec: no runtime API calls).

Splices between sentinels in site/index.html:
    <!-- dashboard:begin -->  ...  <!-- dashboard:end -->
Idempotent: re-running with unchanged data produces identical output.
"""
import html
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent          # site/scripts
SITE = HERE.parent                              # site/
INDEX = SITE / "index.html"
DATA = SITE / "data" / "github-data.json"

BEGIN = "<!-- dashboard:begin -->"
END = "<!-- dashboard:end -->"

# Octocat path (24x24 box), same one the rest of the site already uses.
GITHUB_PATH = (
    "M12 .297c-6.63 0-12 5.373-12 12 0 5.303 3.438 9.8 8.205 11.385.6.113.82-.258.82-.577 "
    "0-.285-.01-1.04-.015-2.04-3.338.724-4.042-1.61-4.042-1.61C4.422 18.07 3.633 17.7 "
    "3.633 17.7c-1.087-.744.084-.729.084-.729 1.205.084 1.838 1.236 1.838 1.236 1.07 1.835 "
    "2.809 1.305 3.495.998.108-.776.417-1.305.76-1.605-2.665-.3-5.466-1.332-5.466-5.93 "
    "0-1.31.465-2.38 1.235-3.22-.135-.303-.54-1.523.105-3.176 0 0 1.005-.322 3.3 1.23.96-.267 "
    "1.98-.399 3-.405 1.02.006 2.04.138 3 .405 2.28-1.552 3.285-1.23 3.285-1.23.645 1.653.24 "
    "2.873.12 3.176.765.84 1.23 1.91 1.23 3.22 0 4.61-2.805 5.625-5.475 5.92.42.36.81 1.096.81 "
    "2.22 0 1.606-.015 2.896-.015 3.286 0 .315.21.69.825.57C20.565 22.092 24 17.592 24 "
    "12.297c0-6.627-5.373-12-12-12"
)


def e(value):
    return html.escape(str(value), quote=True)


def fail(msg):
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(1)


def compute():
    if not DATA.exists():
        fail(f"missing {DATA}")
    data = json.loads(DATA.read_text(encoding="utf-8"))
    user = data.get("user") or {}
    act = data.get("activity") or {}
    weeks = act.get("weeks") or []
    if not weeks:
        fail("activity.weeks is empty")
    totals = [sum(int(d.get("count") or 0) for d in w) for w in weeks]
    breakdown = act.get("breakdown") or {}
    created = str(user.get("createdAt") or "")[:4]
    return {
        "login": user.get("login") or "jaynius",
        "repos": int(user.get("publicRepos") or 0),
        "followers": int(user.get("followers") or 0),
        "total": int(act.get("totalContributions") or 0),
        "commits": int(breakdown.get("commits") or 0),
        "active_days": sum(1 for w in weeks for d in w if int(d.get("count") or 0) > 0),
        "active_weeks": sum(1 for t in totals if t > 0),
        "n_weeks": len(weeks),
        "peak": max(totals),
        "totals": totals,
        "generated": str(data.get("generatedAt") or "")[:10],
        "since": created,
    }


def spark_points(totals, w=264, h=64, base=60, top=4):
    n = len(totals)
    peak = max(totals) if max(totals) > 0 else 1
    pts = []
    for i, v in enumerate(totals):
        x = i * w / (n - 1) if n > 1 else 0
        y = base - (v / peak) * (base - top)
        pts.append(f"{x:.1f},{y:.1f}")
    line = " ".join(pts)
    area = f"0,{h} " + line + f" {w},{h}"
    return line, area


def dial_geom(frac, r=42):
    circ = 2 * math.pi * r
    offset = circ * (1 - min(max(frac, 0), 1))
    return round(circ), round(offset)


def bar_width(value, scale, w=200):
    frac = min(max(value / scale, 0), 1) if scale else 0
    return max(4, round(w * frac))


def accent_arc(cx=200, cy=200, r=156, a1=115, a2=200):
    x1 = cx + r * math.cos(math.radians(a1))
    y1 = cy + r * math.sin(math.radians(a1))
    x2 = cx + r * math.cos(math.radians(a2))
    y2 = cy + r * math.sin(math.radians(a2))
    large = 1 if (a2 - a1) > 180 else 0
    return f"M{x1:.1f} {y1:.1f} A{r} {r} 0 {large} 1 {x2:.1f} {y2:.1f}"


# ---------------------------------------------------------------- pieces
WX_SUN = (
    '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4.4" '
    'fill="none" stroke="#FFB020" stroke-width="1.8"/><g stroke="#FFB020" '
    'stroke-width="1.8" stroke-linecap="round"><path d="M12 2.6v2.2M12 19.2v2.2'
    'M2.6 12h2.2M19.2 12h2.2M5.4 5.4l1.6 1.6M17 17l1.6 1.6M18.6 5.4 17 7M7 17l-1.6 1.6"/></g></svg>'
)
WX_CLOUD = (
    '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7.2 18h9.4a3.7 3.7 0 0 0 .3-7.4'
    ' 5.8 5.8 0 0 0-11.2-1A3.8 3.8 0 0 0 7.2 18z" fill="none" stroke="#7DD3FC" '
    'stroke-width="1.7" stroke-linejoin="round"/></svg>'
)
WX_RAIN = (
    '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7.2 15h9.4a3.7 3.7 0 0 0 .3-7.4'
    ' 5.8 5.8 0 0 0-11.2-1A3.8 3.8 0 0 0 7.2 15z" fill="none" stroke="#7DD3FC" '
    'stroke-width="1.7" stroke-linejoin="round"/><g stroke="#00E5FF" stroke-width="1.7" '
    'stroke-linecap="round"><path d="M9 18l-1 2.6M13 18l-1 2.6M17 18l-1 2.6"/></g></svg>'
)
WX_MAIN = (
    '<svg class="dash-wx__icon" viewBox="0 0 48 48" role="img" aria-label="Partly cloudy">'
    '<circle cx="18" cy="18" r="7" fill="none" stroke="#FFB020" stroke-width="2.4"/>'
    '<g stroke="#FFB020" stroke-width="2.4" stroke-linecap="round">'
    '<path d="M18 5.5v3.2M8.2 8.2l2.3 2.3M5.5 18h3.2"/></g>'
    '<path d="M19 38h16a6 6 0 0 0 .5-12 9.4 9.4 0 0 0-18.2-1.6A6.1 6.1 0 0 0 19 38z" '
    'fill="#041018" stroke="#7DD3FC" stroke-width="2.4" stroke-linejoin="round"/></svg>'
)

DOCK_ICONS = {
    "github": (
        f'<svg viewBox="0 0 48 48" aria-hidden="true"><rect width="48" height="48" rx="12" '
        f'fill="#18171D"/><g transform="translate(12 12)" fill="#FFFFFF"><path d="{GITHUB_PATH}"/></g></svg>'
    ),
    "react": (
        '<svg viewBox="0 0 48 48" aria-hidden="true"><rect width="48" height="48" rx="12" fill="#101820"/>'
        '<g stroke="#61DAFB" stroke-width="2" fill="none">'
        '<ellipse cx="24" cy="24" rx="17" ry="6.6"/>'
        '<ellipse cx="24" cy="24" rx="17" ry="6.6" transform="rotate(60 24 24)"/>'
        '<ellipse cx="24" cy="24" rx="17" ry="6.6" transform="rotate(120 24 24)"/>'
        '<circle cx="24" cy="24" r="3.4" fill="#61DAFB" stroke="none"/></g></svg>'
    ),
    "typescript": (
        '<svg viewBox="0 0 48 48" aria-hidden="true"><rect width="48" height="48" rx="12" fill="#3178C6"/>'
        '<text x="24" y="31" text-anchor="middle" font-family="Inter, sans-serif" '
        'font-size="17" font-weight="700" fill="#FFFFFF">TS</text></svg>'
    ),
    "spring": (
        '<svg viewBox="0 0 48 48" aria-hidden="true"><rect width="48" height="48" rx="12" fill="#6DB33F"/>'
        '<path d="M35 12c-13 0-23 8.5-23 21h5c8.5 0 18-6.5 18-21z" fill="#FFFFFF"/>'
        '<path d="M14 36c3 0 7-1.2 10-4" fill="none" stroke="#FFFFFF" stroke-width="2.6" '
        'stroke-linecap="round"/></svg>'
    ),
    "docker": (
        '<svg viewBox="0 0 48 48" aria-hidden="true"><rect width="48" height="48" rx="12" fill="#2496ED"/>'
        '<g fill="#FFFFFF"><rect x="9" y="23" width="6" height="6" rx="1.2"/>'
        '<rect x="16.6" y="23" width="6" height="6" rx="1.2"/><rect x="24.2" y="23" width="6" height="6" rx="1.2"/>'
        '<rect x="31.8" y="23" width="6" height="6" rx="1.2"/><rect x="16.6" y="15.8" width="6" height="6" rx="1.2"/>'
        '<rect x="24.2" y="15.8" width="6" height="6" rx="1.2"/><rect x="24.2" y="8.6" width="6" height="6" rx="1.2"/></g>'
        '<path d="M8 33c3 4.5 9 6.5 16 6.5s13-2 16-6.5" fill="none" stroke="#FFFFFF" '
        'stroke-width="2.4" stroke-linecap="round"/></svg>'
    ),
    "python": (
        '<svg viewBox="0 0 48 48" aria-hidden="true"><rect width="48" height="48" rx="12" fill="#3776AB"/>'
        '<text x="24" y="31" text-anchor="middle" font-family="Inter, sans-serif" '
        'font-size="17" font-weight="700" fill="#FFD43B">Py</text></svg>'
    ),
    "mysql": (
        '<svg viewBox="0 0 48 48" aria-hidden="true"><rect width="48" height="48" rx="12" fill="#4479A1"/>'
        '<ellipse cx="24" cy="15" rx="11" ry="4.4" fill="#FFFFFF"/>'
        '<path d="M13 15v14c0 2.4 4.9 4.4 11 4.4s11-2 11-4.4V15" fill="none" stroke="#FFFFFF" '
        'stroke-width="3"/></svg>'
    ),
    "linux": (
        '<svg viewBox="0 0 48 48" aria-hidden="true"><rect width="48" height="48" rx="12" fill="#ECEFF1"/>'
        '<ellipse cx="24" cy="26" rx="11" ry="13" fill="#14181D"/>'
        '<ellipse cx="24" cy="29" rx="7" ry="8.6" fill="#FFFFFF"/>'
        '<circle cx="20.4" cy="20.4" r="1.7" fill="#FFFFFF"/><circle cx="27.6" cy="20.4" r="1.7" fill="#FFFFFF"/>'
        '<path d="M21.4 23.6h5.2L24 27z" fill="#FF9900"/>'
        '<rect x="16.5" y="38" width="6" height="3.4" rx="1.7" fill="#FF9900"/>'
        '<rect x="25.5" y="38" width="6" height="3.4" rx="1.7" fill="#FF9900"/></svg>'
    ),
}
DOCK_ORDER = [
    ("github", "github"), ("react", "react"), ("typescript", "typescript"),
    ("spring", "spring boot"), ("docker", "docker"), ("python", "python"),
    ("mysql", "mysql"), ("linux", "linux"),
]


def bar_li(label, value, scale, unit_note=""):
    w = bar_width(value, scale)
    aria = f"{label}: {value}{unit_note}"
    return (
        '                <li class="dash-bar">\n'
        '                  <div class="dash-bar__top">\n'
        f'                    <span class="dash-bar__label">{e(label)}</span>\n'
        f'                    <span class="dash-bar__val">{e(value)}</span>\n'
        '                  </div>\n'
        f'                  <svg class="dash-bar__meter" viewBox="0 0 200 8" preserveAspectRatio="none" role="img" aria-label="{e(aria)}">\n'
        '                    <rect x="0" y="0" width="200" height="8" rx="4" fill="rgba(0,229,255,0.10)"/>\n'
        f'                    <rect class="dash-bar__fill" x="0" y="0" width="{w}" height="8" rx="4" fill="url(#dash-bar-grad)"/>\n'
        '                  </svg>\n'
        '                </li>\n'
    )


def dial_block(pct, frac, label, aria):
    circ, offset = dial_geom(frac)
    return (
        '                <div class="dash-dial">\n'
        '                  <div class="dash-dial__ring">\n'
        f'                    <svg viewBox="0 0 100 100" role="img" aria-label="{e(aria)}">\n'
        '                      <circle cx="50" cy="50" r="42" fill="none" stroke="rgba(0,229,255,0.12)" stroke-width="8"/>\n'
        f'                      <circle class="dash-dial__fill" cx="50" cy="50" r="42" fill="none" stroke="#00E5FF" stroke-width="8" stroke-linecap="round" stroke-dasharray="{circ}" stroke-dashoffset="{offset}" transform="rotate(-90 50 50)"/>\n'
        '                    </svg>\n'
        f'                    <span class="dash-dial__num">{pct}<i>%</i></span>\n'
        '                  </div>\n'
        f'                  <span class="dash-dial__label">{e(label)}</span>\n'
        '                </div>\n'
    )


def build(d):
    line_pts, area_pts = spark_points(d["totals"])
    commits_pct = round(100 * d["commits"] / d["total"]) if d["total"] else 0
    weeks_pct = round(100 * d["active_weeks"] / d["n_weeks"]) if d["n_weeks"] else 0

    bars = "".join([
        bar_li("Contributions · 52w", d["total"], 100, " contributions in the last year"),
        bar_li("Public repos", d["repos"], 60, " public repositories"),
        bar_li("Active days · 52w", d["active_days"], 40, " days with contributions"),
        bar_li("Followers", d["followers"], 20, " followers"),
    ])

    dials = (
        dial_block(commits_pct, commits_pct / 100, "commits",
                   f"Commits: {commits_pct}% of recorded contributions ({d['commits']} of {d['total']})")
        + dial_block(weeks_pct, weeks_pct / 100, "active weeks",
                     f"Active weeks: {weeks_pct}% of the last {d['n_weeks']} weeks ({d['active_weeks']} weeks)")
    )

    dock = "".join(
        f'            <span class="dash-app"><span class="dash-app__ico">{DOCK_ICONS[key]}</span>'
        f'<i>{e(lbl)}</i></span>\n'
        for key, lbl in DOCK_ORDER
    )

    # Spec: "Horizontal strip of forecast glyphs (static data)". Matches the
    # approved fixed prototype: glyph strip only, widget labeled typical/
    # static. No invented per-day temperatures (fake telemetry is rejected).
    wx_row = "".join(
        f'                <li>{glyph}</li>\n'
        for glyph in [WX_SUN, WX_CLOUD, WX_RAIN, WX_CLOUD, WX_SUN]
    )

    term_lines = "".join(
        f'                <li><span class="dash-term__t">{ts}</span>'
        f'<span class="dash-term__chev" aria-hidden="true">›</span> {e(txt)}</li>\n'
        for ts, txt in [
            ("00:00:01", "jarvis core online"),
            ("00:00:02", f"telemetry: github snapshot {d['generated']}"),
            ("00:00:03", f"{d['repos']} repos · {d['total']} contributions · {d['followers']} followers"),
            ("00:00:04", "companies: BRA · PAP · HTF · +1 (name pending)"),
            ("00:00:05", "security: self-contained · no trackers"),
        ]
    )

    arc = accent_arc()

    return f'''{BEGIN}
      <!-- ================= JARVIS DASHBOARD BAND =================
           GENERATED by scripts/render_dashboard.py from
           data/github-data.json. Do not hand-edit the numbers; re-run
           the script after refreshing the snapshot.
           Live layer: assets/js/dashboard.js · styles: assets/css/dashboard.css
           Snapshot: {e(d["generated"])} · login {e(d["login"])} -->
      <div class="dash" id="agent-dashboard" role="region" aria-label="JARVIS system dashboard">
        <svg class="dash-defs" width="0" height="0" aria-hidden="true" focusable="false">
          <defs>
            <linearGradient id="dash-bar-grad" x1="0" y1="0" x2="1" y2="0">
              <stop offset="0" stop-color="#00BFFF"/>
              <stop offset="1" stop-color="#00E5FF"/>
            </linearGradient>
            <linearGradient id="dash-spark-grad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0" stop-color="#00E5FF" stop-opacity="0.4"/>
              <stop offset="1" stop-color="#00E5FF" stop-opacity="0"/>
            </linearGradient>
            <radialGradient id="dash-core-grad" cx="50%" cy="50%" r="50%">
              <stop offset="0" stop-color="#EAFEFF" stop-opacity="0.95"/>
              <stop offset="0.45" stop-color="#67F0FF" stop-opacity="0.5"/>
              <stop offset="1" stop-color="#00BFFF" stop-opacity="0"/>
            </radialGradient>
            <filter id="dash-bloom" x="-40%" y="-40%" width="180%" height="180%">
              <feGaussianBlur stdDeviation="5" result="blur"/>
              <feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge>
            </filter>
          </defs>
        </svg>

        <div class="dash__topbar" aria-hidden="true">
          <span class="dash__wordmark">J.A.R.V.I.S</span>
          <span class="dash__topmeta"><i></i><i></i><i></i>AGENT OS // TELEMETRY LINK</span>
          <span class="dash__topright"><i class="dash__rec"></i>EAT · UTC+3</span>
        </div>

        <div class="container dash__grid">
          <!-- ============ LEFT: telemetry ============ -->
          <div class="dash__col dash__col--left">
            <div class="dash-panel reveal" data-dash-panel>
              <header class="dash-panel__head">
                <h2 class="dash-panel__title">System stats</h2>
                <span class="dash-panel__tag">github · 52w</span>
              </header>
              <ul class="dash-bars">
{bars.rstrip(chr(10))}
              </ul>
            </div>
            <div class="dash-panel reveal" data-delay="1" data-dash-panel>
              <header class="dash-panel__head">
                <h2 class="dash-panel__title">Activity split</h2>
                <span class="dash-panel__tag">snapshot</span>
              </header>
              <div class="dash-dials">
{dials.rstrip(chr(10))}
              </div>
            </div>
            <div class="dash-panel reveal" data-delay="2" data-dash-panel>
              <header class="dash-panel__head">
                <h2 class="dash-panel__title">Contribution flow</h2>
                <span class="dash-panel__tag">{d["n_weeks"]} weeks</span>
              </header>
              <svg class="dash-spark" viewBox="0 0 264 64" preserveAspectRatio="none" role="img" aria-label="Weekly contributions over the last {d["n_weeks"]} weeks: {d["total"]} total, peak week {d["peak"]}">
                <polygon points="{area_pts}" fill="url(#dash-spark-grad)"/>
                <polyline points="{line_pts}" fill="none" stroke="#00E5FF" stroke-width="1.6" stroke-linejoin="round" stroke-linecap="round" vector-effect="non-scaling-stroke"/>
              </svg>
            </div>
          </div>

          <!-- ============ CENTER: arc reactor stage ============ -->
          <div class="dash__stage">
            <div class="dash-reactor reveal" role="img" aria-label="Arc reactor gauge: core online">
              <svg class="dash-reactor__svg" viewBox="0 0 400 400" aria-hidden="true" focusable="false">
                <circle class="dash-reactor__halo" cx="200" cy="200" r="150" fill="url(#dash-core-grad)"/>
                <g class="dash-reactor__spin dash-reactor__spin--slow">
                  <circle cx="200" cy="200" r="190" fill="none" stroke="#00E5FF" stroke-opacity="0.5" stroke-width="2" stroke-dasharray="1.5 9"/>
                </g>
                <g class="dash-reactor__spin dash-reactor__spin--rev">
                  <circle cx="200" cy="200" r="172" fill="none" stroke="#00E5FF" stroke-opacity="0.7" stroke-width="3" stroke-dasharray="34 12"/>
                </g>
                <circle cx="200" cy="200" r="156" fill="none" stroke="#00E5FF" stroke-opacity="0.28" stroke-width="1"/>
                <path class="dash-reactor__accent" d="{arc}" fill="none" stroke="#FFB020" stroke-width="5" stroke-linecap="round" filter="url(#dash-bloom)"/>
                <g class="dash-reactor__spin dash-reactor__spin--fast">
                  <circle cx="200" cy="200" r="126" fill="none" stroke="#67F0FF" stroke-opacity="0.4" stroke-width="7" stroke-dasharray="16 30"/>
                </g>
                <circle cx="200" cy="200" r="100" fill="none" stroke="#00E5FF" stroke-opacity="0.6" stroke-width="2"/>
                <g stroke="#00E5FF" stroke-opacity="0.55" stroke-width="2">
                  <line x1="200" y1="88" x2="200" y2="74"/>
                  <line x1="200" y1="312" x2="200" y2="326"/>
                  <line x1="88" y1="200" x2="74" y2="200"/>
                  <line x1="312" y1="200" x2="326" y2="200"/>
                </g>
                <circle class="dash-reactor__core" cx="200" cy="200" r="84" fill="url(#dash-core-grad)" filter="url(#dash-bloom)"/>
                <circle cx="200" cy="200" r="84" fill="none" stroke="#B9F6FF" stroke-opacity="0.8" stroke-width="1.5"/>
                <text class="dash-reactor__label" x="200" y="190" text-anchor="middle">JARVIS</text>
                <text class="dash-reactor__sub" x="200" y="212" text-anchor="middle">AGENT OS</text>
                <text class="dash-reactor__state" x="200" y="234" text-anchor="middle">CORE ONLINE · {e(d["total"])} CONTRIB</text>
              </svg>
            </div>
            <ul class="dash-strip reveal" data-delay="1">
              <li><b>{e(d["repos"])}</b> repos</li>
              <li><b>{e(d["total"])}</b> contributions</li>
              <li><b>{e(d["followers"])}</b> followers</li>
              <li><b>4</b> companies</li>
              <li><b>{e(d["since"])}</b> on github</li>
            </ul>
          </div>

          <!-- ============ RIGHT: info column ============ -->
          <div class="dash__col dash__col--right">
            <div class="dash-panel reveal" data-dash-panel>
              <header class="dash-panel__head">
                <h2 class="dash-panel__title">Local time</h2>
                <span class="dash-panel__tag">nairobi · eat</span>
              </header>
              <p class="dash-clock"><span id="dash-clock-time">--:--:--</span></p>
              <p class="dash-date" id="dash-date">Kenya · East Africa Time (UTC+3)</p>
            </div>
            <div class="dash-panel reveal" data-delay="1" data-dash-panel>
              <header class="dash-panel__head">
                <h2 class="dash-panel__title" id="dash-cal-month">Calendar</h2>
                <span class="dash-panel__tag">eat</span>
              </header>
              <p class="dash-cal-fallback" id="dash-cal-fallback">Live mini-calendar renders with JavaScript.</p>
              <div class="dash-cal" id="dash-cal" hidden></div>
            </div>
            <div class="dash-panel reveal" data-delay="2" data-dash-panel>
              <header class="dash-panel__head">
                <h2 class="dash-panel__title">Weather</h2>
                <span class="dash-panel__tag">nbo · typical · static</span>
              </header>
              <div class="dash-wx">
                {WX_MAIN}
                <div class="dash-wx__main">
                  <p class="dash-wx__temp">24<span>°C</span></p>
                  <p class="dash-wx__cond">Partly cloudy · Nairobi, Kenya · typical</p>
                </div>
              </div>
              <ul class="dash-wx__row">
{wx_row.rstrip(chr(10))}
              </ul>
            </div>
            <div class="dash-panel dash-panel--term reveal" data-delay="3" data-dash-panel>
              <header class="dash-panel__head">
                <h2 class="dash-panel__title">Agent log</h2>
                <span class="dash-panel__tag">jarvis core</span>
              </header>
              <ol class="dash-term" id="dash-term">
{term_lines.rstrip(chr(10))}
              </ol>
              <p class="dash-prompt"><span class="dash-prompt__who">JARVIS&nbsp;›</span> <span id="dash-prompt-text">Anything else I can help with?</span><span class="dash-prompt__caret" aria-hidden="true"></span></p>
            </div>
          </div>
        </div>

        <!-- ============ BOTTOM: dock + taskbar ============ -->
        <div class="dash__dockwrap">
          <div class="dash__dock" aria-hidden="true">
{dock.rstrip(chr(10))}
          </div>
          <div class="dash__taskbar" aria-hidden="true">
            <span>AGENT-OS 4.0</span><i></i><span>TELEMETRY NOMINAL</span><i></i><span>NBO 24°C TYPICAL</span><i></i><span>UTC+3</span><i></i><span>SELF-CONTAINED · NO TRACKERS</span>
          </div>
        </div>
      </div>
{END}'''


def main():
    d = compute()
    index_src = INDEX.read_text(encoding="utf-8")
    if BEGIN not in index_src or END not in index_src:
        fail(f"sentinels '{BEGIN}' / '{END}' not found in {INDEX}")
    if index_src.index(BEGIN) >= index_src.index(END):
        fail("sentinel order is wrong (begin must come before end)")
    block = build(d)
    head, rest = index_src.split(BEGIN, 1)
    _old, tail = rest.split(END, 1)
    INDEX.write_text(head + block + tail, encoding="utf-8")
    print(
        f"OK: dashboard band regenerated from snapshot {d['generated']} "
        f"(repos {d['repos']}, total {d['total']}, commits {d['commits']}, "
        f"active days {d['active_days']}, active weeks {d['active_weeks']}/{d['n_weeks']}, "
        f"peak {d['peak']})"
    )


if __name__ == "__main__":
    main()
