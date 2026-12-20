# Bramwel Portfolio — Site

Static portfolio site for **Bramwel Juma Barasa** (github.com/Jaynius).
Pure HTML + CSS + vanilla JS. **No build step, no dependencies, no third-party
runtime requests.** Fonts (Inter / JetBrains Mono) are self-hosted.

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
│   ├── css/fonts.css        # self-hosted @font-face (generated)
│   ├── css/tokens.css       # design tokens (palette/type/spacing)
│   ├── css/styles.css       # all component styles
│   ├── js/main.js           # nav, scrollspy, matrix, counters, form
│   ├── img/                 # avatar, wireframe SVG decor, favicon
│   └── fonts/               # Inter + JetBrains Mono woff2
├── data/github-data.json    # build-time snapshot of public GitHub data
├── data/github.js           # GitHub section renderer (ES module)
└── scripts/fetch_github_data.py
```

## Design

Built from the UX/UI Designer's spec (`/root/portfolio/design/spec.md`,
"Quantum Interface", plus the final `portfolio-home.html` mockup): deep-space
palette (#0a0a12 base, electric purple #6a5acd + quantum blue #4fc3f7
accents), self-hosted Inter / JetBrains Mono typography, floating pill nav,
rotating 3D wireframe cube hero, radial skills matrix, bento project grid,
contribution heatmap + stat dashboard. The hero headline is the adopted
tagline "I build software that holds up in production." The layout is fully
responsive (desktop, tablet, phone): the nav collapses to a hamburger drawer
below 900px and no viewport width scrolls sideways.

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
