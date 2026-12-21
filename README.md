# Bramwel Portfolio — Site

Static portfolio site for **Bramwel Juma Barasa** (github.com/Jaynius).
Pure HTML + CSS + vanilla JS. **No build step, no dependencies, no third-party
runtime requests.** Fonts (Inter / Space Grotesk / Anton / JetBrains Mono /
Orbitron / Share Tech Mono) are self-hosted.

## Run locally

Any static file server works. From this directory (`/root/portfolio/site`):

```bash
# Option A — python (no install needed)
python3 -m http.server 8095

# Option B — node
npx serve -l 8095 .
```

Then open http://localhost:8095

> The team preview is served by DevOps on port **8095** (avoid 8080/8090/8443/
> 8444/8445/3100/443 — in use on this host).

No build is required. There is no dist/ step; `index.html` is the site.

## Refreshing GitHub data (build-time)

`data/github-data.json` is a snapshot of **public** GitHub data (profile
stats, 53-week contribution calendar, featured-repo metadata), captured with
the `gh` CLI. **No token ever reaches the browser** — the fetch runs locally
at build time only, and the site consumes the static JSON.

```bash
python3 scripts/fetch_github_data.py   # requires: gh (authenticated), python3
```

Re-run any time to refresh the heatmap/stats, then reload the page. The
script refuses to write a snapshot if the contribution calendar comes back
empty (guards against corrupt data files).

Client-side, `data/github.js` (ES module) loads that JSON and renders the
"On GitHub" section (heatmap, stat counters, project-card stars/updated
stamps). It fails soft to a profile link if the JSON is missing.

Data contract (produced by `scripts/fetch_github_data.py`, consumed by
`data/github.js`):

```jsonc
{
  "generatedAt": "ISO-8601",
  "user":    { "login", "name", "bio", "location", "avatarUrl", "createdAt",
               "followers", "following", "publicRepos" },
  "activity":{ "totalContributions", "years": [2026, ...],
               "breakdown": { "commits", "pullRequests", "issues", "reviews" },
               "weeks": [ [ { "date": "YYYY-MM-DD", "count": N, "level": 0-4 }, ...7 ], ...53 ] },
  "repos":   [ { "name", "url", "description", "language", "stars", "forks",
                 "homepage", "topics", "pushedAt" } ]
}
```

## Structure

```
site/
├── index.html               # single-page site, semantic sections
├── README.md                # this file
├── assets/
│   ├── css/fonts.css        # self-hosted @font-face (Inter, Space Grotesk, Anton, JBM)
│   ├── css/tokens.css       # design tokens (neon-cyberpunk palette/type/spacing)
│   ├── css/styles.css       # all component styles
│   ├── css/jarvis.css       # JARVIS command-centre layer (boot, HUD, reactor, cursor)
│   ├── css/cyberpunk.css    # neon-cyberpunk skin (holo portrait, marquees, companies, contact gradient)
│   ├── css/dashboard.css    # JARVIS dashboard band (panels, reactor, widgets, dock)
│   ├── js/main.js           # nav, scrollspy, matrix, counters, form
│   ├── js/jarvis.js         # boot sequence, ambient canvas, decode, constellation, reactor
│   ├── js/cyberpunk.js      # hero plexus network, echo parallax, portrait tilt, headline decode
│   ├── js/dashboard.js      # dashboard live layer (EAT clock, mini calendar, fills, log cadence)
│   ├── img/                 # avatar, wireframe SVG decor, favicon
│   └── fonts/               # Inter, Space Grotesk, Anton, JetBrains Mono, Orbitron, Share Tech Mono woff2
├── data/github-data.json    # build-time snapshot of public GitHub data
├── data/github.js           # GitHub section renderer (ES module)
├── data/facts.json          # vendored copy of content/facts.json (build-time)
└── scripts/
    ├── fetch_github_data.py
    ├── render_companies.py  # generates #companies from facts.json (status-driven)
    └── render_dashboard.py  # generates the hero dashboard band from github-data.json
```

## Design

Neon-cyberpunk retheme per the founder's reference video: the source of truth
is `/root/portfolio/design/jarvis/spec-neon-cyberpunk.md` +
`design/jarvis/reference/REFERENCE-SPEC.md`. Pure-black canvas (#000 →
#05060A), electric cyan #00E5FF + magenta #D946EF neon bloom, holographic
particle network over the tilted HUD-bracket portrait card, blinking-caret
wordmark, scramble/decode headlines with ghost echo, giant Anton marquee
bands, cyan→blue gradient glass contact panel, magenta closing card. The
JARVIS command-centre mechanics (boot intro ≤2.5s, ambient canvas, neural
skills constellation, reactor heatmap, targeting cursor) from
`design/jarvis/spec.md` remain layered underneath, evolved per
`design/jarvis/JARVIS-DASHBOARD-SPEC-FINAL.md` into an AI-agent-OS control
dashboard: a three-zone HUD band inside the hero (arc-reactor gauge, live
EAT clock, mini calendar, static typical weather, system-stat bars, ring
dials, contribution sparkline, agent log, app dock; see below). The hero
headline is the
adopted tagline "I build software that holds up in production." The layout is
fully responsive (desktop, tablet, phone): the nav collapses to a hamburger
drawer below 900px and no viewport width scrolls sideways.

## Autonomous Companies section

`#companies` (eyebrow "06 / AUTONOMOUS COMPANIES") is **generated, not
hand-edited**: `scripts/render_companies.py` renders it from
`/root/portfolio/content/facts.json` → `autonomousCompanies` and splices it
into `index.html` between the `<!-- companies:begin/end -->` sentinels. It
also vendors the source facts to `data/facts.json`. Rendering is
status-driven:

- `status: "confirmed"` → full card (name, one-liner, body, stack chips,
  badges; the Agents row renders only when `agentCount` is an integer).
  Currently: Bramwel AI (BRA, 21 agents), Autonomous Software Company (PAP)
  and Autonomous Trade Signal Generator (HTF). Card headings are the full
  names (founder correction 2026-12-20 06:44 UTC); PAP/HTF remain mono
  ticker badges only.
- `status: "name_pending"` → full card as well (pack v4): the founder
  authorized rendering the fourth company, Autonomous Social Media and
  Marketing Company, now with a descriptive placeholder name
  (`nameIsPlaceholder: true`, "Name pending" badge, no ticker monogram,
  no agent count). The card carries `data-name-placeholder="true"` for the
  mechanical swap when the founder confirms the final name.
- `status: "pending_founder_confirmation"` → legacy ticker-only placeholder
  slot. Unused since pack v4; the script still **refuses** to leak
  unconfirmed copy through it and refuses unknown-status cards with copy set.

**No outbound links (pack v4, founder directive 2026-12-20 08:23 UTC):**
company cards carry no anchors at all; the "VIEW LIVE BOARD" buttons are
gone and names, badges and chips are plain text. Board URLs live only in
`facts.json → meta.boardProvenance` as internal provenance and are never
rendered. The script fails hard (exit 1) if `cardLinks` is anything but
`"none"`.

**Publish gate (mechanical):** `data-publish-gate` mirrors
`autonomousCompanies.publishGate` (`"cleared"` → `"open"`); otherwise it is
`"open"` only while every company is confirmed. As of pack v4 the gate is
**open** with all four cards rendering (final publish step still gated by
BRA-82: QA PASS + founder approval). Check with:
`grep -o 'data-publish-gate="[a-z]*"' index.html`.

**Future copy updates** (e.g. the fourth company's final name): edit
`content/facts.json`, then run `python3 scripts/render_companies.py` and
re-run the responsive matrix.

## JARVIS dashboard band (hero)

`#agent-dashboard` inside the hero is **generated, not hand-edited**:
`scripts/render_dashboard.py` derives every number (system-stat bars, ring
dials, contribution sparkline, reactor readout, agent-log lines, strip
chips) from the build-time `data/github-data.json` snapshot, so no value is
ever hand-typed or invented. The weather widget is static and labeled
"typical · static" (climatological placeholder, no runtime API calls).
Regenerate after refreshing the snapshot:

```bash
python3 scripts/fetch_github_data.py
python3 scripts/render_dashboard.py
```

`assets/js/dashboard.js` adds only the live layer: the EAT clock (UTC+3,
no DST), the current-month mini calendar, reveal-triggered bar/dial fills,
the agent-log cadence, and offscreen/hidden-tab pausing. With JS off, the
band shows its static data-backed final state (bars/dials at final values,
clock placeholder, calendar fallback note). `prefers-reduced-motion` skips
boot, rotation, fills and typing; content renders immediately.

## Accessibility & security

- Semantic landmarks, skip link, visible focus states, `aria-current` scrollspy.
- `prefers-reduced-motion` disables all animation/parallax/counters.
- WCAG AA contrast for body text; heatmap summarised via `aria-label`.
- Skills matrix degrades to grouped chip cards on narrow screens / no JS;
  heatmap degrades to a link to the GitHub profile.
- CSP meta tag: `default-src 'self'` — no inline JS, no external requests.
- All dynamic DOM built with `textContent`/`createElement` (no `innerHTML`
  with data) — no XSS surface. External links carry `rel="noopener noreferrer"`.
- No secrets anywhere in the repo; GitHub data is public and fetched at
  build time via the local `gh` CLI.

## Contact form

The form composes a `mailto:` message (no backend, nothing is sent from the
site itself).
