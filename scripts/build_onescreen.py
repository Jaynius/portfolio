#!/usr/bin/env python3
"""Build the ONE-SCREEN Jarvis control centre index.html (BRA-84 v2).

Generates /root/portfolio/site/index.html with ALL portfolio content
statically embedded in in-place panel slots (no-JS fallback: everything
visible, document may scroll in that degraded mode). With JS, slots go
dormant until their dial lights them up in place.

Data sources (real, no invented telemetry):
  data/facts.json          - person, skills, experience, education, projects,
                             autonomousCompanies, contact, microcopy
  data/github-data.json    - build-time GitHub snapshot (no token in browser)

Rules enforced here:
  - Company cards: full name as heading, mono ticker badge only for
    BRA/PAP/HTF (None for the fourth), agentCount None hides the agent
    chip, "Name pending" badge on the fourth card, ZERO anchors.
  - Sparkline + heatmap rendered from the real contribution series.
  - No outbound links anywhere in the companies area.
"""
import html
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.dirname(HERE)

with open(os.path.join(SITE, "data", "facts.json"), encoding="utf-8") as f:
    F = json.load(f)
with open(os.path.join(SITE, "data", "github-data.json"), encoding="utf-8") as f:
    G = json.load(f)

E = html.escape


def esc(s):
    return E(str(s if s is not None else ""))


# ---------------------------------------------------------------- helpers
def chips(items, cls="chip", pending_ids=()):
    out = []
    for c in items or []:
        out.append(f'<span class="{cls}">{esc(c)}</span>')
    return "".join(out)


# ------------------------------------------------------------- about slot
def about_body():
    p = F["person"]
    stats = [
        (str(G["user"].get("publicRepos", 0)), "PUBLIC REPOS"),
        (str(len([x for x in F["projects"] if "LIVE" in x.get("badges", [])])), "LIVE PRODUCTION PLATFORM"),
        (str(G["user"].get("followers", 0)), "GITHUB FOLLOWERS"),
        (str(int(G["user"].get("createdAt", "2021")[:4])), "ON GITHUB SINCE"),
    ]
    stat_html = "".join(
        f'<div class="s-about__stat"><b>{esc(v)}</b><span>{esc(k)}</span></div>'
        for v, k in stats
    )
    return f'''<div class="s-about">
  <figure class="s-about__photo" aria-hidden="true">
    <span class="ck ck--tl"></span><span class="ck ck--tr"></span><span class="ck ck--bl"></span><span class="ck ck--br"></span>
    <img src="assets/img/avatar.jpg" alt="" width="240" height="240" loading="lazy">
    <figcaption>OPERATOR // BRAMWEL &middot; {esc(p["location"].upper())}</figcaption>
  </figure>
  <div class="s-about__bio">
    <h2 class="s-about__name">{esc(p["name"])}</h2>
    <p class="s-about__role">{esc(p["role"])} &middot; @{esc(p["handles"]["github"])}</p>
    <p class="s-about__tag">{esc(p["tagline"])}</p>
    <p class="s-about__sub">{esc(p["subhead"])}</p>
    <dl class="s-about__stats">{stat_html}</dl>
    <div class="chips s-about__langs"><span class="s-about__langs-label">CORE LANGS</span>{chips(F["stats"]["coreLanguages"])}</div>
  </div>
</div>'''


# ---------------------------------------------------------- skills slot
# Per-skill depth is curated in the content pack (resume.md); the old
# build kept the same mapping. Category gauge = mean of its skills' depth.
SKILL_TIERS = {
    'Java': 'daily', 'Spring Boot': 'daily', 'TypeScript': 'daily', 'React': 'daily', 'REST APIs': 'daily', 'MySQL': 'daily',
    'React Native (Expo)': 'principled', 'Next.js': 'principled', 'Redux Toolkit': 'principled', 'Tailwind CSS': 'principled', 'JPA/Hibernate': 'principled', 'Spring Security': 'principled', 'JWT': 'principled', 'Git': 'daily',
    'Linux': 'solid', 'Networking': 'solid', 'System administration': 'solid', 'VoIP and unified communications': 'solid', 'IT support automation': 'solid', 'Troubleshooting': 'solid',
    'AI agent operations (OpenClaw)': 'daily', 'Live market data over WebSockets': 'principled', 'Trading-signal tooling': 'principled', 'ML/NLP experiments (Python, Jupyter)': 'exploring',
    'M-Pesa (Lipa Na M-Pesa STK Push)': 'daily', 'PesaPal': 'principled',
    'Rust': 'exploring', 'Applied machine learning': 'exploring',
    'Agile sprints': 'principled', 'Code reviews': 'principled', 'Unit and integration testing': 'principled', 'Technical documentation': 'solid',
}
CAT_LABELS = {
    'dailyDrivers': 'Daily drivers',
    'buildWithRegularly': 'Build with regularly',
    'systemsFoundation': 'Systems foundation',
    'aiAndQuant': 'AI & quant',
    'payments': 'Payments',
    'exploring': 'Exploring',
    'practices': 'Practices',
}
TIER_PCT = {'daily': 100, 'principled': 75, 'solid': 50, 'exploring': 25}


def skills_body():
    blocks = []
    for cat_id, skills in F['skills'].items():
        label = CAT_LABELS.get(cat_id, cat_id)
        pcts = [TIER_PCT[SKILL_TIERS.get(s, 'solid')] for s in skills]
        pct = int(round(sum(pcts) / len(pcts))) if pcts else 50
        tiers = sorted({SKILL_TIERS.get(s, 'solid') for s in skills})
        tier_txt = tiers[0].upper() if len(tiers) == 1 else 'MIXED DEPTH'
        blocks.append(f'''<section class="sk-cat" id="sk-{esc(cat_id)}" data-cat="{esc(cat_id)}">
  <header class="sk-cat__head">
    <button class="sk-gauge" type="button" data-cat="{esc(cat_id)}" aria-label="Highlight {esc(label)} cluster">
      <span class="sk-gauge__ring" style="--p:{pct}%"></span>
    </button>
    <div class="sk-cat__ttl"><h4>{esc(label)}</h4><span class="sk-cat__tier">{esc(tier_txt)} &middot; {len(skills)} SKILLS</span></div>
  </header>
  <div class="chips sk-chips">{chips(skills, "chip")}</div>
</section>''')
    return f'''<div class="s-skills s-skills--stack">
  {"".join(blocks)}
  <p class="s-skills__note">DEPTH SCALE: DAILY &gt; PRINCIPLED &gt; SOLID &gt; EXPLORING &middot; SOURCE: facts.json</p>
</div>'''


# ------------------------------------------------- experience slot
def experience_body():
    entries = []
    for x in F["experience"]:
        bullets = "".join(f"<li>{esc(b)}</li>" for b in x.get("bullets", x.get("highlights", [])))
        note = f'<span class="s-exp__note">{esc(x["orgSpellingNote"])}</span>' if x.get("orgSpellingNote") else ""
        entries.append(f'''<article class="s-exp__entry">
  <div class="s-exp__entry-head">
    <span class="s-exp__period">{esc(x["period"])}</span>
    <span class="s-exp__org">{esc(x["org"])}</span>
  </div>
  <div class="s-exp__title">{esc(x["title"])}</div>
  {note}
  <ul class="s-exp__bullets">{bullets}</ul>
</article>''')
    return f'''<div class="s-exp s-exp--stack">
  <span class="s-exp__pane-label">EXPERIENCE // FIELD LOG &middot; {len(F["experience"])} ENTRIES</span>
  {"".join(entries)}
</div>'''


# ------------------------------------------------- education slot
def education_body():
    entries = []
    for e in F["education"]:
        verify = f'<a class="s-edu__verify" href="{esc(e["verifyUrl"])}" target="_blank" rel="noopener">VERIFY &nearr;</a>' if e.get("verifyUrl") else ""
        entries.append(f'''<article class="s-edu__entry">
  <div class="s-edu__cred">{esc(e["credential"])}</div>
  <div class="s-edu__meta">{esc(e["institution"])} &middot; {esc(e["period"])}</div>
  {verify}
</article>''')
    return f'''<div class="s-edu s-edu--stack">
  <span class="s-exp__pane-label">EDUCATION // CERTIFICATION LOG &middot; {len(F["education"])} CREDENTIALS</span>
  {"".join(entries)}
  <p class="s-skills__note">SELF-TAUGHT CORE &middot; CERTIFIED IN CLOUD &middot; SOURCE: facts.json</p>
</div>'''


# ------------------------------------------------- companies slot
def co_card(c):
    ticker = (c.get("ticker") or "").strip()
    badge = f'<span class="s-co__ticker">{esc(ticker)}</span>' if ticker else ""
    agent = c.get("agentCount")
    agent_html = f'<span class="s-co__agents">{agent} AGENTS ACTIVE</span>' if agent is not None else ""

    def badge_chip(t):
        cls = "chip chip--pending" if t.lower() == "name pending" else "chip chip--badge"
        return f'<span class="{cls}">{esc(t)}</span>'

    badges = "".join(badge_chip(t) for t in c.get("badges", []))
    stack = chips(c.get("stack"), "chip")
    return f'''<article class="s-co__card" id="co-{esc(c["id"])}" data-co="{esc(c["id"])}" aria-label="{esc(c["name"])}">
  <div class="s-co__card-head">{badge}<h3 class="s-co__name">{esc(c["name"])}</h3></div>
  <p class="s-co__oneliner">{esc(c["oneLiner"])}</p>
  <p class="s-co__body">{esc(c["body"])}</p>
  <div class="s-co__chips">{badges}{stack}</div>
  {agent_html}
</article>'''


def companies_body():
    ac = F["autonomousCompanies"]
    sels = []
    for c in ac["companies"]:
        t = (c.get("ticker") or "").strip() or f'{c["order"]:02d}'
        sels.append(f'<button class="co-sel" type="button" data-co="{esc(c["id"])}" aria-label="Select {esc(c["name"])}">{esc(t.upper())}</button>')
    return f'''<div class="s-co s-co--stack">
  <p class="s-co__intro">{esc(ac["intro"])}</p>
  <div class="s-co__sel" role="group" aria-label="Company selector">{"".join(sels)}</div>
  <div class="s-co__grid">
    {"".join(co_card(c) for c in ac["companies"])}
  </div>
  <p class="s-gh__note">NO OUTBOUND LINKS IN THIS AREA &middot; BOARD URLS ARE INTERNAL PROVENANCE ONLY &middot; SOURCE: facts.json</p>
</div>'''


# ------------------------------------------------- github slot
HEAT_COLORS = [
    "rgba(255,255,255,0.05)",
    "rgba(0,229,255,0.25)",
    "rgba(0,229,255,0.45)",
    "rgba(0,229,255,0.70)",
    "#00E5FF",
]


def heat_svg():
    weeks = G["activity"]["weeks"]
    cw = 10
    gap = 1.5
    w = len(weeks) * (cw + gap) - gap
    h = 7 * (cw + gap) - gap
    cells = []
    for xi, week in enumerate(weeks):
        for yi, day in enumerate(week):
            lvl = min(int(day.get("level", 0)), 4)
            cells.append(
                f'<rect x="{xi * (cw + gap):.1f}" y="{yi * (cw + gap):.1f}" width="{cw}" height="{cw}" '
                f'fill="{HEAT_COLORS[lvl]}" shape-rendering="crispEdges">'
                f'<title>{esc(day["date"])}: {day.get("count", 0)} contributions</title></rect>'
            )
    return (
        f'<svg class="heat-svg" viewBox="0 0 {w:.1f} {h:.1f}" role="img" '
        f'aria-label="Contribution heatmap, {len(weeks)} weeks, {G["activity"]["totalContributions"]} contributions total" '
        f'preserveAspectRatio="xMidYMid meet">{"".join(cells)}</svg>'
    )


def spark_svg(points, cls="spark-svg", w=56 * 6, h=26):
    if not points:
        return ""
    mx = max(points) or 1
    n = len(points)
    pts = []
    for i, v in enumerate(points):
        x = (i / (n - 1)) * w if n > 1 else 0
        y = h - 2 - (v / mx) * (h - 6)
        pts.append(f"{x:.1f},{y:.1f}")
    return (
        f'<svg class="{cls}" viewBox="0 0 {w} {h}" preserveAspectRatio="none" aria-hidden="true">'
        f'<polyline points="{" ".join(pts)}" fill="none" stroke="#00E5FF" stroke-width="1.4" '
        f'opacity="0.9"></polyline></svg>'
    )


def weekly_totals():
    return [sum(int(d.get("count", 0)) for d in wk) for wk in G["activity"]["weeks"]]


def github_body():
    st = G["stats"] if "stats" in G else {}
    act = G["activity"]
    u = G["user"]
    br = act["breakdown"]
    stats = [
        (str(u.get("publicRepos", st.get("publicRepos", 0))), "PUBLIC REPOS", False),
        (str(act.get("totalContributions", 0)), "CONTRIBS / 52W", False),
        (str(br.get("commits", br.get("code", 0))), "COMMITS", False),
        (str(br.get("issues", 0)), "ISSUES", True),
        (str(br.get("pullRequests", br.get("pulls", 0))), "PULL REQUESTS", True),
        (str(u.get("followers", 0)), "FOLLOWERS", True),
    ]
    stats_html = "".join(
        f'<div class="s-gh__stat{" s-gh__stat--mag" if m else ""}"><b>{esc(v)}</b><span>{esc(k)}</span></div>'
        for v, k, m in stats
    )
    repos = []
    for r in G.get("repos", []):
        repos.append(
            f'<li class="s-gh__repo"><span class="s-gh__repo-name">{esc(r["name"])}</span>'
            f'<span class="s-gh__repo-lang">{esc((r.get("language") or "").upper() or "-")}</span>'
            f'<span class="s-gh__repo-stars">&#9733; {r.get("stars", r.get("stargazersCount", 0))}</span>'
            f'<span class="s-gh__repo-date">{esc(r.get("pushedAt", "")[:10])}</span></li>'
        )
    return f'''<div class="s-gh s-gh--stack">
  <div class="s-gh__stats">{stats_html}</div>
  <div class="s-gh__spark"><span class="s-gh__spark-label">WEEKLY PULSE &middot; 53 WEEKS</span>{spark_svg(weekly_totals(), w=53 * 6)}</div>
  <div class="s-gh__heat">
    <div class="s-gh__heat-head"><span>CONTRIBUTIONS &middot; 52W</span><span class="s-gh__legend"><i style="background:{HEAT_COLORS[0]}"></i><i style="background:{HEAT_COLORS[1]}"></i><i style="background:{HEAT_COLORS[2]}"></i><i style="background:{HEAT_COLORS[3]}"></i><i style="background:{HEAT_COLORS[4]}"></i><em>LOW&ndash;HIGH</em></span></div>
    {heat_svg()}
  </div>
  <div class="s-gh__heat-head" style="margin-top:2px"><span>RECENTLY PUSHED &middot; {len(G.get("repos", []))} SHOWN</span></div>
  <ul class="s-gh__repos">{"".join(repos)}</ul>
  <p class="s-gh__note">SNAPSHOT {esc(G.get("generatedAt", "")[:10])} &middot; @Jaynius &middot; NO RUNTIME API CALLS &middot; SOURCE: github-data.json</p>
</div>'''


# ------------------------------------------------- contact slot
def contact_body():
    p = F["person"]
    c = F["contact"]
    lk = p["links"]
    lines = [
        ("mail", f"mailto:{p['email']}", True, p["email"]),
        ("gh", lk["github"], True, f"@{p['handles']['github']}"),
        ("in", lk["linkedin"], True, lk["linkedin"].rstrip("/").rsplit("/", 1)[-1]),
        ("cr", lk["credly"], True, "CREDLY PROFILE"),
        ("base", None, False, p["location"]),
    ]
    ic = {
        "mail": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><rect x="3" y="5" width="18" height="14"/><path d="M3 7l9 6 9-6"/></svg>',
        "gh": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 2a10 10 0 0 0-3.16 19.49c.5.09.68-.22.68-.48v-1.7c-2.78.6-3.37-1.34-3.37-1.34-.45-1.16-1.11-1.47-1.11-1.47-.9-.62.07-.6.07-.6 1 .07 1.53 1.03 1.53 1.03.89 1.52 2.34 1.08 2.91.83.09-.65.35-1.09.63-1.34-2.22-.25-4.55-1.11-4.55-4.94 0-1.09.39-1.98 1.03-2.68-.1-.25-.45-1.27.1-2.64 0 0 .84-.27 2.75 1.02a9.56 9.56 0 0 1 5 0c1.91-1.29 2.75-1.02 2.75-1.02.55 1.37.2 2.39.1 2.64.64.7 1.03 1.59 1.03 2.68 0 3.84-2.34 4.68-4.57 4.93.36.31.68.92.68 1.85v2.74c0 .27.18.58.69.48A10 10 0 0 0 12 2z"/></svg>',
        "in": '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M4.98 3.5a2.5 2.5 0 1 1 0 5 2.5 2.5 0 0 1 0-5zM3 9h4v12H3zM9 9h3.8v1.7h.05c.53-1 1.83-2.05 3.77-2.05 4.03 0 4.78 2.65 4.78 6.1V21h-4v-5.5c0-1.31-.02-3-1.83-3-1.83 0-2.11 1.43-2.11 2.9V21H9z"/></svg>',
        "cr": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><circle cx="12" cy="9" r="5"/><path d="M9 13.5L7.5 21l4.5-2.5L16.5 21 15 13.5"/></svg>',
        "base": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M12 21s-7-5.5-7-11a7 7 0 1 1 14 0c0 5.5-7 11-7 11z"/><circle cx="12" cy="10" r="2.5"/></svg>',
    }
    out = []
    for kind, href, linked, label in lines:
        if linked:
            out.append(f'<a class="s-contact__line" data-channel="{kind}" href="{esc(href)}" target="_blank" rel="noopener">{ic[kind]}<code>{esc(label)}</code></a>')
        else:
            out.append(f'<span class="s-contact__line s-contact__line--plain" data-channel="{kind}">{ic[kind]}<code>{esc(label)}</code></span>')
    return f'''<div class="s-contact">
  <h3 class="s-contact__heading">{esc(c["heading"])}</h3>
  <p class="s-contact__blurb">{esc(c["body"])}</p>
  <form class="s-contact__form" novalidate>
    <div class="s-contact__group"><label class="s-contact__label" for="cf-name">NAME</label><input class="s-contact__input" id="cf-name" name="name" type="text" autocomplete="name" required></div>
    <div class="s-contact__group"><label class="s-contact__label" for="cf-email">EMAIL</label><input class="s-contact__input" id="cf-email" name="email" type="email" autocomplete="email" required></div>
    <div class="s-contact__group"><label class="s-contact__label" for="cf-msg">MESSAGE</label><textarea class="s-contact__textarea" id="cf-msg" name="message" rows="3" required></textarea></div>
    <button class="s-contact__send" type="submit">TRANSMIT <span aria-hidden="true">&rarr;</span></button>
    <p class="s-contact__hint">OPENS YOUR MAIL CLIENT &mdash; NO DATA LEAVES THIS PAGE</p>
    <p class="s-contact__status" role="status" aria-live="polite"></p>
  </form>
  <div class="s-contact__lines">
    <span class="s-contact__lines-label">DIRECT LINES</span>
    {"".join(out)}
    <p class="s-contact__footer">{esc(c["footer"])}</p>
  </div>
</div>'''


# ------------------------------------------------- projects (bottom)
def proj_bar(p, i):
    badge = p["badges"][0] if p.get("badges") else ""
    live = " proj-bar--live" if badge == "LIVE" else ""
    return (
        f'<button class="proj-bar{live}" type="button" data-proj="{esc(p["id"])}" '
        f'aria-label="Show {esc(p["name"])} details">{chr(9312 + i)}'
        f'<span class="proj-bar__name">{esc(p["name"].upper())}</span>'
        f'<span class="chip proj-bar__badge{" chip--live" if badge == "LIVE" else ""}">{esc(badge)}</span></button>'
    )


def proj_card(p, i):
    badges = chips(p["badges"], "chip" + (" chip--live" if "LIVE" in p["badges"] else " chip--flagship"))
    link_order = [("live", "LIVE DEMO"), ("code", "VIEW CODE"), ("demo", "DEMO")]
    ld = p.get("links", {}) or {}
    links = []
    for k, label in link_order:
        if k in ld:
            klass = " s-proj__link--live" if k == "live" else ""
            links.append(f'<a class="s-proj__link{klass}" href="{esc(ld[k])}" target="_blank" rel="noopener">{label} &nearr;</a>')
    return f'''<article class="proj-card" id="card-{esc(p["id"])}" data-proj="{esc(p["id"])}" tabindex="-1">
  <div class="s-proj__detail-head"><span class="s-proj__idx">P{i + 1}</span><h3 class="s-proj__detail-name">{esc(p["name"])}</h3>{badges}</div>
  <p class="s-proj__oneliner">{esc(p["oneLiner"])}</p>
  <div class="chips">{chips(p["chips"])}</div>
  <div class="s-proj__links">{"".join(links)}</div>
</article>'''


def projects_body():
    bars = "".join(proj_bar(p, i) for i, p in enumerate(F["projects"]))
    cards = "".join(proj_card(p, i) for i, p in enumerate(F["projects"]))
    return f'''<div class="proj" aria-label="Projects console">
  <div class="proj__head"><span>PROJECTS // {len(F["projects"])} BUILT</span><span class="proj__hint">SELECT A BAR &middot; DETAILS LIGHT UP IN PLACE</span></div>
  <div class="proj__bars" role="group" aria-label="Project selectors">{bars}</div>
  <div class="proj__detail" id="proj-detail" role="region" aria-label="Project details" tabindex="-1">
    {cards}
  </div>
</div>'''


# ------------------------------------------------- telemetry chips
def tele_chips():
    act = G["activity"]
    live = len([x for x in F["projects"] if "LIVE" in x.get("badges", [])])
    agents = None
    for c in F["autonomousCompanies"]["companies"]:
        if c.get("agentCount") is not None:
            agents = c["agentCount"]
            break
    items = [
        (str(act.get("totalContributions", 0)), "CONTRIBS"),
        (str(G["user"].get("publicRepos", 0)), "REPOS"),
        (str(G["user"].get("followers", 0)), "FOLLOWERS"),
        (str(agents) if agents is not None else "-", "AGENTS"),
        (str(int(G["user"].get("createdAt", "2021")[:4])), "SINCE"),
        (str(live), "LIVE"),
    ]
    return "".join(
        f'<span class="tele__chip"><b>{esc(v)}</b><span>{esc(k)}</span></span>'
        for v, k in items
    )


# ------------------------------------------------- stage dials
def mdial(area, key, label):
    return f'''<button class="mdial" type="button" data-area="{area}" aria-expanded="false" aria-controls="body-{area}" aria-label="{label} panel (key {key})">
  <span class="mdial__ring" aria-hidden="true"><i class="mdial__needle" style="--ang:{key * 47 + 13}deg"></i></span>
  <span class="mdial__label">{label.upper()}</span><span class="mdial__key">0{key}</span>
</button>'''


def ringdial():
    ac = F["autonomousCompanies"]["companies"]
    segs = []
    pos = {"1": "ringdial__pos--1", "2": "ringdial__pos--2", "3": "ringdial__pos--3", "4": "ringdial__pos--4"}
    for i, c in enumerate(ac, start=1):
        t = (c.get("ticker") or "").strip() or f'{c["order"]:02d}'
        segs.append(
            f'<button class="seg {pos[str(i)]}" type="button" data-area="companies" data-co="{esc(c["id"])}" '
            f'aria-pressed="false" aria-label="Select {esc(c["name"])} company">{esc(t.upper())}</button>'
        )
    return f'''<div class="ringdial" role="group" aria-label="Companies dial">
  <button class="ringdial__center" type="button" data-area="companies" aria-expanded="false" aria-controls="body-companies" aria-label="Companies panel (key 6)">
    <span class="ringdial__ring" aria-hidden="true"><i class="mdial__needle" style="--ang:238deg"></i></span>
    <span class="mdial__label">COMPANIES</span><span class="mdial__key">06</span>
  </button>
  {"".join(segs)}
</div>'''


def dock():
    c = F["contact"]
    items = [
        ("email", "EMAIL", '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><rect x="3" y="5" width="18" height="14"/><path d="M3 7l9 6 9-6"/></svg>'),
        ("gh", "GITHUB", '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 2a10 10 0 0 0-3.16 19.49c.5.09.68-.22.68-.48v-1.7c-2.78.6-3.37-1.34-3.37-1.34-.45-1.16-1.11-1.47-1.11-1.47-.9-.62.07-.6.07-.6 1 .07 1.53 1.03 1.53 1.03.89 1.52 2.34 1.08 2.91.83.09-.65.35-1.09.63-1.34-2.22-.25-4.55-1.11-4.55-4.94 0-1.09.39-1.98 1.03-2.64-.1-.25-.45-1.27.1-2.64 0 0 .84-.27 2.75 1.02a9.56 9.56 0 0 1 5 0c1.91-1.29 2.75-1.02 2.75-1.02.55 1.37.2 2.39.1 2.64.64.7 1.03 1.59 1.03 2.68 0 3.84-2.34 4.68-4.57 4.93.36.31.68.92.68 1.85v2.74c0 .27.18.58.69.48A10 10 0 0 0 12 2z"/></svg>'),
        ("in", "LINKEDIN", '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M4.98 3.5a2.5 2.5 0 1 1 0 5 2.5 2.5 0 0 1 0-5zM3 9h4v12H3zM9 9h3.8v1.7h.05c.53-1 1.83-2.05 3.77-2.05 4.03 0 4.78 2.65 4.78 6.1V21h-4v-5.5c0-1.31-.02-3-1.83-3-1.83 0-2.11 1.43-2.11 2.9V21H9z"/></svg>'),
        ("cr", "CREDLY", '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><circle cx="12" cy="9" r="5"/><path d="M9 13.5L7.5 21l4.5-2.5L16.5 21 15 13.5"/></svg>'),
    ]
    return "".join(
        f'<button class="dock__app" type="button" data-area="contact" data-channel="{k}" aria-label="Open contact panel, {lbl} line">{svg}<i>{lbl}</i></button>'
        for k, lbl, svg in items
    )


# ------------------------------------------------- slots
def slot(area, key, name, body_html, aria=""):
    return f'''<section class="slot" id="slot-{area}" data-area="{area}" aria-label="{name} panel">
  <header class="slot__head">
    <span class="slot__idx">0{key}</span>
    <span class="slot__name">{name.upper()}</span>
    <span class="slot__key" aria-hidden="true">KEY {key}</span>
    <span class="slot__state" aria-hidden="true">STANDBY</span>
    <button class="slot__close" type="button" data-close="{area}" aria-label="Close {name.lower()} panel (Esc)">&times;</button>
  </header>
  <div class="slot__standby" aria-hidden="true"><span>STANDBY</span><span>PRESS KEY {key} TO POWER UP</span></div>
  <div class="slot__body" id="body-{area}" tabindex="-1">{body_html}</div>
</section>'''


# ------------------------------------------------- assemble page
SLOT_SKILLS = slot("skills", 2, "Skills", skills_body())
SLOT_EXP = slot("experience", 3, "Experience", experience_body())
SLOT_EDU = slot("education", 4, "Education", education_body())
SLOT_ABOUT = slot("about", 1, "Operator", about_body())
SLOT_GH = slot("github", 7, "GitHub", github_body())
SLOT_CO = slot("companies", 6, "Companies", companies_body())
SLOT_CT = slot("contact", 8, "Contact", contact_body())

PAGE = f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Bramwel Juma Barasa | Jarvis Control Centre</title>
<meta name="description" content="One screen. No scroll. Eight dials reveal the entire portfolio in place — a Jarvis command centre for Bramwel Juma Barasa (Jaynius).">
<meta http-equiv="Content-Security-Policy" content="default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; connect-src 'self'; base-uri 'self'; object-src 'none'">
<link rel="preload" href="assets/fonts/inter-var.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="assets/fonts/spacegrotesk-var.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="assets/fonts/anton-400-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="assets/fonts/jetbrainsmono-400-cc27b304.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="assets/fonts/orbitron-var.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="assets/fonts/sharetechmono-400-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="assets/css/fonts.css">
<link rel="stylesheet" href="assets/css/jarvis-onscreen.css">
</head>
<body>
<a class="skip-link" href="#body-about">Skip to operator panel</a>

<div class="onscreen" id="onscreen">
  <div class="onscreen__grid" aria-hidden="true"></div>
  <div class="onscreen__scanlines" aria-hidden="true"></div>

  <header class="hud-top">
    <div class="hud-top__brand"><span class="hud-top__brand-word">BRAMWEL</span><span class="hud-top__caret" aria-hidden="true"></span></div>
    <div class="hud-top__mid">
      <span class="hud-top__sysdot" aria-hidden="true"></span><span class="hud-top__sys">SYS ONLINE</span>
      <span class="hud-top__scan" id="scan-label">SCAN: CORE</span>
    </div>
    <div class="hud-top__clock" id="clock" role="timer">
      <span id="clock-time" aria-label="Nairobi time">--:--:--</span>
      <span id="clock-date">-- --- ---- EAT</span>
    </div>
  </header>

  <main class="console" id="main">
    <div class="col col--left">
      {SLOT_SKILLS}
      {SLOT_EXP}
      {SLOT_EDU}
    </div>

    <div class="col col--center">
      <div class="stage" role="group" aria-label="Control dials — each dial reveals its portfolio panel in place on this screen">
        {mdial("skills", 2, "Skills")}
        {mdial("experience", 3, "Experience")}
        {mdial("education", 4, "Education")}
        {mdial("projects", 5, "Projects")}
        <button class="reactor" type="button" data-area="about" id="core-control" aria-expanded="false" aria-controls="body-about" aria-label="Operator panel (key 1)">
          <span class="reactor__rings" aria-hidden="true">
            <span class="reactor__ring reactor__ring--1"></span>
            <span class="reactor__ring reactor__ring--2"></span>
            <span class="reactor__ring reactor__ring--3"></span>
            <span class="reactor__ring reactor__ring--4"></span>
            <span class="reactor__ticks"></span>
            <span class="reactor__sweep"></span>
          </span>
          <span class="reactor__core" aria-hidden="true"></span>
          <span class="reactor__label">OPERATOR</span>
          <span class="reactor__key">01</span>
        </button>
        {ringdial()}
        {mdial("github", 7, "GitHub")}
        {mdial("contact", 8, "Contact")}
        <div class="stage__spark" aria-hidden="true">
          {spark_svg(weekly_totals(), cls="stage__spark-svg", w=53 * 6, h=22)}
          <span class="stage__spark-lbl">53W PULSE</span>
        </div>
      </div>
      {SLOT_ABOUT}
    </div>

    <div class="col col--right">
      {SLOT_GH}
      {SLOT_CO}
      {SLOT_CT}
    </div>
  </main>

  <footer class="hud-bottom">
    {projects_body()}
    <div class="console-side">
      <div class="tele" role="group" aria-label="Telemetry readouts — live data">{tele_chips()}</div>
      <div class="sw" role="group" aria-label="Console switches">
        <button class="sw__btn" type="button" id="sw-grid" aria-pressed="true">GRID</button>
        <button class="sw__btn" type="button" id="sw-scan" aria-pressed="true">SCAN</button>
      </div>
      <div class="dock" role="group" aria-label="Contact channels">{dock()}</div>
    </div>
  </footer>
</div>

<div class="boot" id="boot" role="status" aria-label="Booting">
  <div class="boot__title">SYSTEM INITIALIZING</div>
  <div class="boot__bar"><i id="boot-fill"></i></div>
  <div class="boot__hint">CLICK OR PRESS ANY KEY TO SKIP</div>
</div>

<script type="module" src="assets/js/jarvis-onscreen.js"></script>
</body>
</html>
'''

out = os.path.join(SITE, "index.html")
with open(out, "w", encoding="utf-8") as f:
    f.write(PAGE)
print(f"wrote {out} ({len(PAGE)} bytes)")

# ---- sanity checks
assert "<a " not in companies_body(), "company card contains an anchor"
assert "NAME PENDING" in companies_body().upper()
n_cards = companies_body().count('class="s-co__card"')
assert n_cards == 4, f"expected 4 company cards, got {n_cards}"
# 7 toggleable slots (skills, experience, education, about, github, companies,
# contact) + projects rendered as the permanent bottom console bar.
assert PAGE.count('class="slot"') == 7, f"expected 7 slots, got {PAGE.count('class=\"slot\"')}"
# all 8 areas present as data-area targets (7 slots + projects console)
for a in ["about", "skills", "experience", "education", "projects", "companies", "github", "contact"]:
    assert f'data-area="{a}"' in PAGE, f"missing data-area target: {a}"
print("sanity: OK (7 slots + permanent projects console, 4 company cards, zero anchors in companies area, 8 areas wired)")
