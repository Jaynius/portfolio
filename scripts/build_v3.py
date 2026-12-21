#!/usr/bin/env python3
"""BRA-84 v3 — build the ONE-SCREEN Jarvis operator cockpit.

Reads /root/portfolio/site/data/facts.json + github-data.json and writes
/root/portfolio/site/index.html. Self-contained: all data inlined at build
time, no runtime external calls, CSP 'self' only. Re-running after a
facts.json change re-renders everything mechanically (companies pipeline).
"""
import html
import json
import os
import re
import sys
from collections import Counter

SITE = "/root/portfolio/site"
FACTS = json.load(open(f"{SITE}/data/facts.json"))
GH = json.load(open(f"{SITE}/data/github-data.json"))

gate = FACTS["autonomousCompanies"]["publishGate"]
if gate != "cleared":
    sys.exit(f"publish gate not cleared: {gate}")

E = html.escape

person = FACTS["person"]
stats = FACTS["stats"]
ac = FACTS["autonomousCompanies"]
companies = ac["companies"]
projects = FACTS["projects"]
skills = FACTS["skills"]
experience = FACTS["experience"]
education = FACTS["education"]
contact = FACTS["contact"]

act = GH["activity"]
ghuser = GH["user"]
repos = GH["repos"]
weeks = act["weeks"]
weekly = [sum(d["count"] for d in w) for w in weeks]
W = len(weekly)
total = sum(weekly)
assert total == act["totalContributions"] == 66, total

# ---- derived (all traceable to the two data files) -------------------------
core_langs = set(stats["coreLanguages"])

def proj_langs(p):
    langs = set()
    for c in p["chips"]:
        cl = c.split(" ")[0].rstrip("0123456789")
        for core in core_langs:
            if c.lower().startswith(core.lower()) or cl.lower() == core.lower():
                langs.add(core)
    return langs

proj_core = {p["id"]: proj_langs(p) for p in projects}
coverage = sum(1 for p in projects if proj_core[p["id"]]) / len(projects) * 100
top_skill_rows = []
skill_counter = Counter()
for p in projects:
    for c in p["chips"]:
        for key in ("React", "TypeScript", "Java", "Tailwind CSS", "Spring Boot", "MySQL", "Node.js", "Next.js"):
            if c == key or c.startswith(key + " ") or (key == "Java" and c.startswith("Java ")) or (key == "React" and c.startswith("React ")):
                skill_counter[key] += 1
                break
for name in ("React", "TypeScript", "Java"):
    n = skill_counter.get(name, 0)
    top_skill_rows.append((name, n, len(projects), round(n / len(projects) * 100)))

repo_langs = Counter(r["language"] for r in repos)
donut = Counter()
for p in projects:
    ls = proj_core[p["id"]]
    if "Java" in ls:
        donut["Java"] += 1
    if "TypeScript" in ls:
        donut["TypeScript"] += 1
    if not (ls & {"Java", "TypeScript"}):
        donut["Other"] += 1

# activity feed: last contribution days + most recent repo push (real timestamps)
days = [(d["date"], d["count"]) for w in weeks for d in w if d["count"] > 0]
feed = [("contrib", f"{cnt} contribution" + ("s" if cnt != 1 else ""), date) for date, cnt in days[-4:]]
pushes = sorted(repos, key=lambda r: r["pushedAt"], reverse=True)
feed.append(("push", f"{pushes[0]['name']} last pushed", pushes[0]["pushedAt"][:10]))
feed.sort(key=lambda r: (r[2], r[0] == "push"), reverse=True)
feed = feed[:4]

# skill cluster depth weights: DESIGN SCALE, resume-derived ordering (see
# verification note mapping table; not measured data)
SKILL_ORDER = [
    ("dailyDrivers", "Daily drivers", "DAILY", 100),
    ("payments", "Payments", "MIXED DEPTH", 88),
    ("buildWithRegularly", "Build with regularly", "MIXED DEPTH", 78),
    ("aiAndQuant", "AI & quant", "MIXED DEPTH", 69),
    ("practices", "Practices", "MIXED DEPTH", 69),
    ("systemsFoundation", "Systems foundation", "SOLID", 50),
    ("exploring", "Exploring", "EXPLORING", 25),
]

# heatmap svg (53w) — carried over from the v2 build, scales via viewBox
v2 = open(f"{SITE}/index.html").read() if os.path.exists(f"{SITE}/index.html") else ""
hm = re.search(r'<svg class="heat-svg".*?</svg>', v2, re.S)
heat_svg = hm.group(0) if hm else "<svg class='heat-svg' viewBox='0 0 608 79'></svg>"
heat_svg = heat_svg.replace('class="heat-svg"', 'class="heat-svg" preserveAspectRatio="xMidYMid meet"')

# ---- sparks ----------------------------------------------------------------
def spark_points(series, w=100, h=24, pad=2):
    mx = max(series) or 1
    pts = []
    for i, v in enumerate(series):
        x = pad + i * (w - 2 * pad) / max(1, len(series) - 1)
        y = h - pad - v / mx * (h - 2 * pad)
        pts.append(f"{x:.1f},{y:.1f}")
    return " ".join(pts)

SPARK = spark_points(weekly)

# ---- area chart (53 weeks) ---------------------------------------------------
def area_path(series, w=300, h=56, pad=4):
    mx = max(series) or 1
    pts = []
    for i, v in enumerate(series):
        x = pad + i * (w - 2 * pad) / max(1, len(series) - 1)
        y = h - pad - v / mx * (h - 2 * pad)
        pts.append((x, y))
    d = "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in pts)
    area = d + f" L {pts[-1][0]:.1f} {h - pad} L {pts[0][0]:.1f} {h - pad} Z"
    return d, area, pts[-1]

AREA_D, AREA_FILL, AREA_END = area_path(weekly)

# donut geometry
CIRC = 2 * 3.14159 * 26
ts_pct = donut.get("TypeScript", 0) / len(projects)
java_pct = donut.get("Java", 0) / len(projects)

# ---- HTML fragments ----------------------------------------------------------
def kpi(i, area, label, num, delta):
    return f'''<button class="kpi" type="button" data-area="{area}" style="--i:{i}" aria-label="{E(label)} {num}, open {E(label)} panel">
<span class="kpi__lbl">{E(label)}</span>
<span class="kpi__num">{num}</span>
<span class="kpi__delta">{E(delta)}</span>
<svg class="kpi__spark" viewBox="0 0 100 24" preserveAspectRatio="none" aria-hidden="true"><polyline points="{SPARK}" /></svg>
</button>'''

KPIS = "\n".join([
    kpi(0, "projects", "PROJECTS SHIPPED", len(projects), f"5 FEATURED \u00b7 LIVE 1"),
    kpi(1, "github", "GITHUB CONTRIBUTIONS", total, f"PEAK {max(weekly)} / WK"),
    kpi(2, "github", "PUBLIC REPOSITORIES", stats["publicRepos"], f"JOINED {ghuser['createdAt'][:4]}"),
    kpi(3, "companies", "AUTONOMOUS COMPANIES", len(companies), f"{companies[0]['agentCount']} AGENTS FLAGSHIP"),
])

# timeline rows
TL_ICONS = {"exp": "\u25b8", "edu": "\u25a0"}
tl_rows = []
for e in experience:
    tl_rows.append(("exp", e["period"], e["org"], e["title"], e))
for i, ed in enumerate(education):
    tl_rows.append(("edu", ed["period"], ed["institution"], ed["credential"], ed))
TL_ROWS = "\n".join(
    f'''<button class="tl-row" type="button" data-kind="{k}" data-idx="{i}" aria-label="{E(org)} {E(title)} {E(period)}">
<span class="tl-row__chip" style="--i:{i}">{E(period)}</span>
<span class="tl-row__ic" aria-hidden="true">{TL_ICONS[k]}</span>
<span class="tl-row__txt"><span class="tl-row__t1">{E(title)}</span><span class="tl-row__t2">{E(org)}</span></span>
</button>'''
    for i, (k, period, org, title, _e) in enumerate(tl_rows)
)
TL_FULL = "\n".join(
    f'''<div class="tl-full__blk"><span class="tl-full__k">{E(e['org'])} \u00b7 {E(e['title'])} \u00b7 {E(e['period'])}</span><ul>{"".join(f"<li>{E(b)}</li>" for b in e['bullets'])}</ul></div>'''
    for e in experience
) + "\n" + "\n".join(
    f'''<div class="tl-full__blk"><span class="tl-full__k">{E(ed['credential'])} \u00b7 {E(ed['institution'])} \u00b7 {E(ed['period'])}</span><ul><li>Credential verified via {E(ed['institution'])}.</li></ul></div>'''
    for ed in education
)

# deck: about
about_stats = [
    (stats["publicRepos"], "REPOS"),
    (stats["followers"], "FOLLOWERS"),
    (ghuser["createdAt"][:4], "ON GITHUB SINCE"),
    (stats["liveProductionPlatforms"], "LIVE PLATFORMS"),
]
ABOUT = f'''<div class="dp__photo" aria-hidden="true"><img src="assets/img/avatar.jpg" alt="" width="240" height="240"></div>
<div class="dp__who">
<h3 class="dp__name">{E(person['name'])}</h3>
<span class="dp__role">{E(person['role'])} \u00b7 {E(person['location'])}</span>
<p class="dp__tag">{E(person['tagline'])}</p>
<p class="dp__bio">{E(person['subhead'])}</p>
<div class="dp__chips" aria-label="Core languages">{"".join(f'<span class="chip">{E(l)}</span>' for l in stats['coreLanguages'])}</div>
<div class="dp__stats">{"".join(f'<span class="dp__stat"><b>{n}</b><i>{E(l)}</i></span>' for n, l in about_stats)}</div>
</div>'''

# deck: skills
SK = "\n".join(
    f'''<div class="sk-cat" data-cat="{key}" id="sk-{key}">
<div class="sk-cat__head">
<button class="sk-gauge" type="button" data-cat="{key}" aria-label="Skill cluster: {E(label)}, depth {pct} percent on design scale" style="--p:{pct}%"><span class="***" aria-hidden="true"></span><span class="sk-gauge__p">{pct}</span></button>
<span class="sk-cat__ttl"><b>{E(label)}</b><i>{E(kind)} \u00b7 {len(skills[key])} SKILLS</i></span>
</div>
<div class="chips sk-chips">{"".join(f'<span class="chip">{E(s)}</span>' for s in skills[key])}</div>
</div>'''
    for key, label, kind, pct in SKILL_ORDER
)
SKILLS = f'<p class="dp__note">Cluster depth: design scale from resume ordering (daily drivers deepest, exploring shallowest) \u2014 not measured data.</p>' + SK

# deck: experience
EXPER = "\n".join(
    f'''<div class="ex-entry" id="ex-{i}">
<div class="ex-entry__head"><span class="ex-entry__period">{E(e['period'])}</span><span class="ex-entry__org">{E(e['org'])}</span></div>
<div class="ex-entry__title">{E(e['title'])}</div>
{f"<span class='ex-entry__note'>{E(e['orgSpellingNote'])}</span>" if e.get('orgSpellingNote') else ''}
<ul class="ex-entry__bullets">{"".join(f"<li>{E(b)}</li>" for b in e['bullets'])}</ul>
</div>'''
    for i, e in enumerate(experience)
)
EXPERIENCE = f'<span class="pane-label">EXPERIENCE // FIELD LOG \u00b7 {len(experience)} ENTRIES</span>' + EXPER

# deck: education
EDU = "\n".join(
    f'''<div class="edu-cred" id="edu-{i}">
<div class="edu-cred__t">{E(ed['credential'])}</div>
<div class="edu-cred__m">{E(ed['institution'])} \u00b7 {E(ed['period'])}</div>
{f"<a class='edu-cred__v' href='{E(ed['verifyUrl'])}'>VERIFY CREDENTIAL \u2197</a>" if ed.get('verifyUrl') else ''}
</div>'''
    for i, ed in enumerate(education)
)
EDUCATION = f'<span class="pane-label">EDUCATION // CERTIFICATION LOG \u00b7 {len(education)} CREDENTIALS</span>' + EDU

# deck: projects (links allowed here; only company cards are link-free)
def proj_links(p):
    out = []
    if p["links"].get("live"):
        out.append(("LIVE DEMO", p["links"]["live"]))
    if p["links"].get("code"):
        out.append(("VIEW CODE", p["links"]["code"]))
    if p["links"].get("demo"):
        out.append(("WATCH", p["links"]["demo"]))
    return "".join(f"<a class='chip chip--link' href='{E(u)}' rel='noopener'>{E(lbl)} \u2197</a>" for lbl, u in out)

PROJ = "\n".join(
    f'''<div class="pj-card" id="pj-{p['id']}" data-proj="{p['id']}" role="button" tabindex="0" aria-label="Open project: {E(p['name'])}">
<div class="pj-card__head"><span class="pj-card__no">P{p['order']}</span><h4 class="pj-card__name">{E(p['name'])}</h4>{"".join(f'<span class="chip chip--badge">{E(b)}</span>' for b in p['badges'])}</div>
<p class="pj-card__line">{E(p['oneLiner'])}</p>
<div class="chips">{"".join(f'<span class="chip">{E(c)}</span>' for c in p['chips'])}</div>
<div class="pj-card__links">{proj_links(p)}</div>
</div>'''
    for p in projects
)
PROJECTS = f'<span class="pane-label">PROJECTS // {len(projects)} BUILT</span>' + PROJ

# deck: companies (NO outbound links, ever)
CO_INTRO = E(ac["intro"])
CO = "\n".join(
    f'''<div class="co-card" id="co-{c['id']}" data-co="{c['id']}" role="button" tabindex="0" aria-label="Open company: {E(c['name'])}">
<div class="co-card__head">
{'<span class="co-card__tick">' + E(c['ticker']) + '</span>' if c.get('ticker') else '<span class="co-card__tick co-card__tick--none" aria-hidden="true">&#9679;</span>'}
<h4 class="co-card__name">{E(c['name'])}</h4>
</div>
<div class="co-card__badges"><span class="chip chip--live">{E(c['status'].upper())}</span>{"".join(f'<span class="chip">{E(b)}</span>' for b in c['badges'])}</div>
<p class="co-card__line">{E(c['oneLiner'])}</p>
<p class="co-card__body">{E(c['body'])}</p>
<div class="chips co-card__stack">{"".join(f'<span class="chip">{E(s)}</span>' for s in c['stack'])}</div>
{'<span class="co-card__agents">' + str(c['agentCount']) + ' AGENTS ACTIVE</span>' if c.get('agentCount') is not None else ''}
</div>'''
    for c in companies
)
COMPANIES = (
    f'<span class="pane-label">AUTONOMOUS COMPANIES \u00b7 {len(companies)} \u00b7 BOARDS LIVE</span>'
    f'<p class="dp__bio">{CO_INTRO}</p>' + CO
)

# deck: github
GH_STATS = "\n".join(
    f'''<span class="gh-stat"><b>{v}</b><i>{E(l)}</i></span>'''
    for v, l in [
        (stats["publicRepos"], "PUBLIC REPOS"),
        (total, f"CONTRIBS / {W}W"),
        (act["breakdown"]["commits"], "COMMITS"),
        (stats["followers"], "FOLLOWERS"),
        (ghuser["createdAt"][:4], "JOINED"),
    ]
)
GH_REPOS = "\n".join(
    f'''<li class="gh-repo"><b>{E(r['name'])}</b><span class="gh-repo__lang">{E(r['language'])}</span><span class="gh-repo__meta">\u2605 {r['stars']} \u00b7 {E(r['pushedAt'][:10])}</span></li>'''
    for r in repos
)
GITHUB = (
    f'<div class="gh-stats">{GH_STATS}</div>'
    f'<div class="gh-heat"><span class="pane-label">CONTRIBUTIONS \u00b7 {W} WEEKS</span>{heat_svg}</div>'
    f'<span class="pane-label">RECENTLY PUSHED \u00b7 {len(repos)} SHOWN</span><ul class="gh-repos">{GH_REPOS}</ul>'
    f'<p class="dp__note">Snapshot {E(GH["generatedAt"][:10])} \u00b7 GitHub public API at build time \u00b7 no token, no runtime calls.</p>'
)

# deck: contact
_phone = person.get("phoneOptional") or {}
_phone_line = ""
if _phone.get("value") and _phone.get("displayByDefault"):
    _phone_line = (
        '<span class="ct-line ct-line--static">'
        f'<span class="ct-line__k">PHONE</span><span class="ct-line__v">{E(_phone["value"])}</span></span>\n'
    )
CONTACT_LINES = _phone_line + "\n".join(
    f'''<a class="ct-line" href="{E(u)}" rel="noopener"><span class="ct-line__k">{E(k)}</span><span class="ct-line__v">{E(v)}</span></a>'''
    for k, v, u in [
        ("EMAIL", person["email"], f"mailto:{person['email']}"),
        ("GITHUB", "@Jaynius", person["links"]["github"]),
        ("LINKEDIN", "barasabram22-dev", person["links"]["linkedin"]),
        ("CREDLY", "credential vault", person["links"]["credly"]),
    ]
)
CONTACT = f'''<h3 class="ct__h">{E(contact['heading'])}</h3>
<p class="dp__bio">{E(contact['body'])}</p>
<form class="ct__form" novalidate>
<div class="ct__group"><label class="ct__lbl" for="cf-name">NAME</label><input id="cf-name" name="name" type="text" autocomplete="name" required></div>
<div class="ct__group"><label class="ct__lbl" for="cf-email">EMAIL</label><input id="cf-email" name="email" type="email" autocomplete="email" required></div>
<div class="ct__group"><label class="ct__lbl" for="cf-msg">MESSAGE</label><textarea id="cf-msg" name="message" rows="3" required></textarea></div>
<button class="ct__send" type="submit">TRANSMIT \u2192</button>
<p class="ct__status" role="status" aria-live="polite"></p>
</form>
<span class="pane-label">DIRECT LINES</span>
<div class="ct__lines">{CONTACT_LINES}</div>
<p class="ct__foot">{E(contact['footer'])}</p>'''

DECKS = {
    "about": ABOUT, "skills": SKILLS, "experience": EXPERIENCE,
    "education": EDUCATION, "projects": PROJECTS, "companies": COMPANIES,
    "github": GITHUB, "contact": CONTACT,
}
DECK_NAMES = {
    "about": "OPERATOR", "skills": "SKILLS", "experience": "EXPERIENCE",
    "education": "EDUCATION", "projects": "PROJECTS", "companies": "COMPANIES",
    "github": "GITHUB", "contact": "CONTACT",
}
DECK_HTML = "\n".join(
    f'''<div class="deck-panel" id="deck-{a}" data-area="{a}" role="region" aria-label="{DECK_NAMES[a]} content">{DECKS[a]}</div>'''
    for a in ("about", "skills", "experience", "education", "projects", "companies", "github", "contact")
)

# ---- v5 holographic popup: same real content, IDs re-scoped so the popup
# copy never collides with the deck copy in the DOM ---------------------------
_ID_PREFIXES = ("sk-", "ex-", "edu-", "pj-", "co-", "cf-")
def scope_ids(h, pre="pop-"):
    for pfx in _ID_PREFIXES:
        h = h.replace(f'id="{pfx}', f'id="{pre}{pfx}')
        h = h.replace(f'for="{pfx}', f'for="{pre}{pfx}')
    return h

POPUPS = {a: scope_ids(DECKS[a]) for a in DECKS}
POPUP_CODES = {a: f"SYS.{i + 1:02d}" for i, a in enumerate(
    ("about", "skills", "experience", "education", "projects", "companies", "github", "contact"))}
POPUP_PANELS = "\n".join(
    f'''<div class="holo-panel" data-area="{a}" hidden>{POPUPS[a]}</div>'''
    for a in ("about", "skills", "experience", "education", "projects", "companies", "github", "contact")
)

# nav dials
DIALS = "\n".join(
    f'''<button class="dial" type="button" data-area="{a}" data-key="{i + 1}" aria-expanded="false" aria-controls="deck-{a}">
<span class="dial__arc" aria-hidden="true"><svg viewBox="0 0 20 20"><circle class="dial__arc-bg" cx="10" cy="10" r="8" /><circle class="dial__arc-fg" cx="10" cy="10" r="8" /></svg></span>
<span class="dial__lbl">{E(DECK_NAMES[a])}</span><kbd class="dial__key">{i + 1}</kbd>
</button>'''
    for i, a in enumerate(("about", "skills", "experience", "education", "projects", "companies", "github", "contact"))
)

# deck standby view (visible while no area is active; no empty voids)
AREAS_ORDER = ("about", "skills", "experience", "education", "projects", "companies", "github", "contact")
DS_SYS = "\n".join(
    f'''<button class="ds__sys" type="button" data-area="{a}"><kbd class="ds__sys__k">{i + 1}</kbd><span class="ds__sys__n">{E(DECK_NAMES[a])}</span><span class="ds__sys__s">READY</span></button>'''
    for i, a in enumerate(AREAS_ORDER)
)
DECK_STANDBY = f'''<div class="deck-standby is-on" id="deck-standby">
<span class="ds__k">SYSTEM READOUT <i>// ALL CHANNELS NOMINAL</i></span>
<div class="ds__grid">
<span class="ds__cell"><b>{len(projects)}</b><i>PROJECTS</i></span>
<span class="ds__cell"><b>{total}</b><i>CONTRIBS</i></span>
<span class="ds__cell"><b>{stats["publicRepos"]}</b><i>REPOS</i></span>
<span class="ds__cell"><b>{len(companies)}</b><i>COMPANIES</i></span>
<span class="ds__cell"><b>{companies[0]["agentCount"]}</b><i>AGENTS \u00b7 BRA</i></span>
<span class="ds__cell ds__cell--time"><b id="ds-up">T+00:00</b><i>SESSION</i></span>
</div>
<p class="ds__hint">SELECT A SYSTEM TO OPEN ITS RECORD IN PLACE</p>
<div class="ds__list">
{DS_SYS}
</div>
</div>'''

# map nodes
NODE_POS = {
    "core": (50, 50),
    "bra": (17, 27), "pap": (83, 24), "htf": (84, 74), "social-media-marketing": (16, 74),
    "vendapay": (30, 10), "everyday-ai-hq": (66, 9), "online-matatu": (93, 48),
    "sweep-signal-pro": (52, 89), "streamly-share": (7, 47),
}
ROUTE_COLORS = {"bra": "cyan", "pap": "mag", "htf": "cyan", "social-media-marketing": "mag"}

def node_btn(kind, nid, name, sub, dot=""):
    x, y = NODE_POS[nid]
    return f'''<button class="node node--{kind}" type="button" data-node="{nid}" data-x="{x}" data-y="{y}" style="left:{x}%;top:{y}%" aria-label="{E(name)}, {E(sub)}">
<span class="node__halo" aria-hidden="true"></span>
<span class="node__dot" aria-hidden="true">{E(dot)}</span>
<span class="node__lbl">{E(name)}</span>
</button>'''

# Map node labels: SHORT complete labels (no mid-word truncation). Full names
# live in the popup/deck cards; the map label is a compact identifier.
CO_SHORT = {"social-media-marketing": "SOCIAL MEDIA"}
def co_short(c):
    return c["ticker"] or CO_SHORT.get(c["id"], c["name"].split()[0])
CO_NODES = "\n".join(
    node_btn("co", c["id"], co_short(c), "autonomous company", c.get("ticker") or "\u25cf")
    for c in companies
)
PJ_SHORT = {
    "vendapay": "VendaPay", "everyday-ai-hq": "Everyday AI", "online-matatu": "Online Matatu",
    "sweep-signal-pro": "Sweep Signal", "streamly-share": "Streamly",
}
PJ_NODES = "\n".join(
    node_btn("pj", p["id"], f"P{p['order']} {PJ_SHORT.get(p['id'], p['name'].split()[0])}", "project", str(p["order"]))
    for p in projects
)
ROUTES = "\n".join(
    f'<line class="route route--{ROUTE_COLORS[c["id"]] if kind=="co" else "mag2"}" x1="50" y1="50" x2="{NODE_POS[c["id"]][0]}" y2="{NODE_POS[c["id"]][1]}" />' if kind == "co" else
    f'<line class="route route--thin" x1="50" y1="50" x2="{NODE_POS[p["id"]][0]}" y2="{NODE_POS[p["id"]][1]}" />'
    for kind, c, p in [("co", c, None) for c in companies] + [("pj", None, p) for p in projects]
)

# feed rows
FEED_ICON = {"contrib": "\u25cf", "push": "\u21bb"}
FEED = "\n".join(
    f'''<button class="feed-row" type="button" data-area="github" aria-label="{E(t)} on {E(d)}">
<span class="feed-row__ic feed-row__ic--{k}" aria-hidden="true">{FEED_ICON[k]}</span>
<span class="feed-row__txt"><b>{E(t)}</b><i>{E(d)}</i></span>
</button>'''
    for k, t, d in feed
)

# bottom charts
donut_ts = CIRC * ts_pct
donut_java = CIRC * java_pct
lang_bar_rows = "\n".join(
    f'''<div class="bar-row"><span class="bar-row__k">{E(n)}</span><span class="bar-row__track"><span class="bar-row__fill" style="--w:{round(v / len(repos) * 100)}%"></span></span><span class="bar-row__v">{v}/{len(repos)}</span></div>'''
    for n, v in repo_langs.most_common()
)

def _lang_tag(lang):
    if not lang:
        return "\u2014"
    l = lang.lower()
    if "typescript" in l:
        return "TS"
    if "javascript" in l:
        return "JS"
    if l.startswith("java"):
        return "JAVA"
    return lang[:4].upper()

def _lang_cls(lang):
    if not lang:
        return "none"
    l = lang.lower()
    if "typescript" in l or "javascript" in l:
        return "js"
    if l.startswith("java"):
        return "java"
    return "none"

repo_rows = "\n".join(
    f'''<span class="repo-chip"><i class="repo-chip__d repo-chip__d--{_lang_cls(r["language"])}" aria-hidden="true"></i><b>{E(r["name"])}</b><u class="repo-chip__l">{_lang_tag(r["language"])}</u></span>'''
    for r in repos
)

KPI_COUNT = len(projects)

import os as _os
_CSSV = int(_os.path.getmtime("assets/css/cockpit.css"))
_CSSV5 = int(_os.path.getmtime("assets/css/v5.css"))
_CSSVIV = int(_os.path.getmtime("assets/css/vivify.css"))
_JSCCK = int(_os.path.getmtime("assets/js/cockpit.js"))
_JSVIV = int(_os.path.getmtime("assets/js/vivify.js"))

HTML = f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Bramwel Juma Barasa | Jarvis Control Centre</title>
<meta name="description" content="One-screen Jarvis operator cockpit for Bramwel Juma Barasa — full-stack engineer, autonomous AI companies, live projects.">
<meta http-equiv="Content-Security-Policy" content="default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; connect-src 'self'; base-uri 'self'; object-src 'none'">
<link rel="icon" href="assets/img/favicon.svg" type="image/svg+xml">
<link rel="preload" href="assets/fonts/inter-var.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="assets/fonts/spacegrotesk-var.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="assets/fonts/jetbrainsmono-400-cc27b304.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="assets/fonts/orbitron-var.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="assets/fonts/sharetechmono-400-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="assets/fonts/anton-400-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="assets/css/fonts.css">
<link rel="stylesheet" href="assets/css/cockpit.css?v={_CSSV}">
<link rel="stylesheet" href="assets/css/vivify.css?v={_CSSVIV}">
<link rel="stylesheet" href="assets/css/v5.css?v={_CSSV5}">
</head>
<body>
<div id="boot" aria-hidden="true"><div class="boot__mark" aria-hidden="true"><svg viewBox="0 0 48 48"><circle cx="24" cy="24" r="20" class="boot__ring"/><circle cx="24" cy="24" r="12" class="boot__ring boot__ring--2"/><circle cx="24" cy="24" r="5" class="boot__core"/></svg></div><div class="boot__bar"><span id="boot-fill"></span></div><span class="boot__hint">INITIALISING REACTOR \u2014 CLICK OR PRESS ANY KEY</span></div>

<div id="cockpit" class="cockpit">
<div class="cockpit__grid">

<aside class="rail" aria-label="Operator console navigation">
<section class="rail__brand panel">
<span class="rail__mark" aria-hidden="true"><svg viewBox="0 0 48 48"><circle cx="24" cy="24" r="19" class="mk__r1"/><circle cx="24" cy="24" r="12" class="mk__r2"/><circle cx="24" cy="24" r="4.5" class="mk__core"/></svg></span>
<span class="rail__wm"><b>BRAMWEL AI</b><i>OPERATOR CONSOLE</i></span>
<span class="rail__sys"><span class="sysdot" aria-hidden="true"></span>SYS ONLINE</span>
<span class="rail__clock" id="clock"><span id="clock-time">--:--:--</span><span id="clock-date">EAT</span></span>
</section>
<nav class="rail__nav panel" aria-label="Portfolio dials">
{DIALS}
</nav>
<section class="timeline panel" aria-label="Timeline of experience and education">
<header class="tl-head"><span class="tl-head__t">TIMELINE</span><span class="tl-head__s">FIELD RECORD \u00b7 5</span></header>
<div class="tl-rows" id="tl-rows">
{TL_ROWS}
</div>
<div class="tl-full" id="tl-full" hidden>
{TL_FULL}
</div>
<button class="tl-full__pill" type="button" id="tl-full-toggle" aria-expanded="false" aria-controls="tl-full">FULL RECORD \u2195</button>
</section>
</aside>

<main class="stage" id="main">
<header class="topbar">
<div class="topbar__hi">
<h1>OPERATOR <span class="topbar__sep">//</span> {E(person['name'].upper())}</h1>
<p>{E(person['role'])} \u00b7 {E(person['location'])}</p>
</div>
<div class="topbar__tools">
<label class="cmd"><svg class="cmd__ic" viewBox="0 0 16 16" aria-hidden="true"><circle cx="7" cy="7" r="4.5" fill="none" stroke="currentColor" stroke-width="1.5"/><line x1="10.5" y1="10.5" x2="14" y2="14" stroke="currentColor" stroke-width="1.5"/></svg>
<input id="cmd" type="search" placeholder="FILTER CONSOLE\u2026" aria-label="Filter nodes, records and panels" autocomplete="off" spellcheck="false">
<span class="cmd__count" id="cmd-count" aria-live="polite"></span></label>
<span class="statuschip" title="Autonomous companies with live boards, from data/facts.json"><span class="statuschip__dot" aria-hidden="true"></span>BOARDS {len(companies)}/{len(companies)} LIVE</span>
<span class="profile" title="{E(person['name'])}, {E(person['role'])}"><img src="assets/img/avatar.jpg" alt="" width="32" height="32"><span class="profile__t"><b>{E(person['name'].split()[0])} {E(person['name'].split()[-1])}</b><i>{E(person['role'])}</i></span></span>
</div>
</header>

<section class="kpis" aria-label="Key metrics">
{KPIS}
</section>

<section class="mid" aria-label="Main console">
<section class="deck panel" id="deck" aria-label="Content deck">
<header class="deck__head">
<span class="deck__idx" id="deck-idx">01</span>
<h2 id="deck-title">{DECK_NAMES['about']}</h2>
<span class="deck__state" id="deck-state">ACTIVE</span>
<button class="deck__close" type="button" data-close aria-label="Return deck to standby">&times;</button>
</header>
<div class="deck__panels" id="deck-panels">
{DECK_HTML}
</div>
{DECK_STANDBY}
</section>

<section class="map panel" aria-label="Live system map of companies and projects">
<header class="map__head">
<span><b>LIVE SYSTEM MAP</b><i>{len(companies)} COMPANIES \u00b7 {len(projects)} PROJECTS \u00b7 CORE ONLINE</i></span>
<span class="map__utils">
<button class="map__util" type="button" id="mp-labels" aria-pressed="true" title="Toggle node labels">LBL</button>
<button class="map__util" type="button" id="mp-routes" aria-pressed="true" title="Toggle routes">RTE</button>
<button class="map__util" type="button" id="mp-pulse" aria-pressed="true" title="Toggle pulse">PUL</button>
</span>
</header>
<div class="map__body" id="map-body">
<svg class="map__routes" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">{ROUTES}</svg>
<button class="node node--core" type="button" data-node="core" data-x="50" data-y="50" style="left:50%;top:50%" aria-label="Operator core, opens about panel">
<span class="node__halo node__halo--core" aria-hidden="true"></span>
<span class="node__dot node__dot--core" aria-hidden="true"></span>
<span class="node__lbl">OPERATOR CORE</span>
</button>
{CO_NODES}
{PJ_NODES}
<div class="map__tip" id="map-tip" role="dialog" aria-label="Node detail" hidden>
<button class="map__tip-x" type="button" id="map-tip-x" aria-label="Close node detail">&times;</button>
<div class="map__tip-body" id="map-tip-body"></div>
</div>
</div>
<footer class="map__dock" aria-label="Node quick select">
{"".join(f'<button class="dock-n" type="button" data-node="{c["id"]}" aria-label="Select node: {E(c["name"])}">{E(c["ticker"] or "\u25cf")}</button>' for c in companies)}
<span class="dock-n__sep" aria-hidden="true"></span>
{"".join(f'<button class="dock-n dock-n--pj" type="button" data-node="{p["id"]}" aria-label="Select node: {E(p["name"])}">P{p["order"]}</button>' for p in projects)}
</footer>
</section>

<div class="rstack" aria-label="Proficiency and activity">
<section class="ring panel" aria-label="Stack proficiency">
<header class="panel__head"><span class="panel__t">STACK PROFICIENCY</span><button class="panel__more" type="button" data-area="skills" aria-label="Open full skills panel">FULL \u2197</button></header>
<div class="ring__wrap">
<svg class="ring__svg" viewBox="0 0 76 76" aria-hidden="true"><circle class="ring__bg" cx="38" cy="38" r="30"/><circle class="ring__fg" cx="38" cy="38" r="30" style="--p:{coverage:.0f}%"/></svg>
<span class="ring__num">{coverage:.0f}<i>%</i></span>
<span class="ring__lbl">CORE LANGS COVER {coverage:.0f}% OF SHIPPED PROJECTS</span>
</div>
<div class="meters">
{"".join(f'<button class="meter" type="button" data-area="skills" data-skill="{E(n)}" aria-label="Skill {E(n)}, depth {n2} of {n3}, open skills panel"><span class="meter__k">{E(n)}</span><span class="meter__track"><span class="meter__fill" style="--w:{pct}%"></span></span><span class="meter__v">{n2}/{n3}</span></button>' for n, n2, n3, pct in top_skill_rows)}
</div>
</section>
<section class="feed panel" aria-label="Activity feed">
<header class="panel__head"><span class="panel__t">ACTIVITY FEED</span><button class="panel__more" type="button" data-area="github" aria-label="Open full GitHub log">LOG \u2197</button></header>
<div class="feed__rows">
{FEED}
</div>
</section>
</div>
</section>

<section class="bottom" aria-label="Analytics strip">
<div class="chart panel" aria-label="Project stack distribution">
<span class="chart__t">STACK DISTRIBUTION</span>
<div class="chart__body chart__donut">
<span class="donut__wrap">
<svg class="donut" viewBox="0 0 72 72" aria-hidden="true">
<defs><linearGradient id="gradDonut" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#22D3EE"/><stop offset="1" stop-color="#3B82F6"/></linearGradient></defs>
<circle class="donut__bg" cx="36" cy="36" r="26"/>
<circle class="donut__seg donut__seg--ts" cx="36" cy="36" r="26" style="--a:{ts_pct}"/>
<circle class="donut__seg donut__seg--java" cx="36" cy="36" r="26" style="--a:{ts_pct};--b:{java_pct}"/>
</svg>
<span class="donut__ctr"><b>{len(projects)}</b><i>PROJECTS</i></span>
</span>
<ul class="legend">
<li><span class="legend__k legend__k--ts">TYPESCRIPT</span><b>{donut.get('TypeScript',0)}</b></li>
<li><span class="legend__k legend__k--java">JAVA</span><b>{donut.get('Java',0)}</b></li>
</ul>
</div>
</div>
<div class="chart panel" aria-label="Contributions over 53 weeks">
<span class="chart__t">CONTRIBUTIONS \u00b7 53W</span>
<div class="chart__body chart__area">
<svg class="area" viewBox="0 0 300 56" preserveAspectRatio="none" aria-hidden="true">
<defs><linearGradient id="ag" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="rgba(34,211,238,0.45)"/><stop offset="1" stop-color="rgba(34,211,238,0)"/></linearGradient></defs>
<path class="area__fill" d="{AREA_FILL}" fill="url(#ag)"/>
<path class="area__line" d="{AREA_D}"/>
<circle class="area__end" cx="{AREA_END[0]:.1f}" cy="{AREA_END[1]:.1f}" r="2.5"/>
</svg>
<span class="area__badge">{total} TOTAL</span>
</div>
</div>
<div class="chart panel chart--stack" aria-label="Repository languages">
<span class="chart__t">REPO LANGUAGES \u00b7 {len(repos)} REPOS</span>
<div class="chart__body">
{lang_bar_rows}
<div class="repo-grid" role="list" aria-label="All {len(repos)} repositories">{repo_rows}</div>
</div>
</div>
</section>
</main>
</div>
</div>

<div class="holo" id="holo" hidden>
<section class="holo__box" role="dialog" aria-labelledby="holo-title" aria-describedby="holo-desc" id="holo-box">
<svg class="holo__draw" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><rect x="0.6" y="0.6" width="98.8" height="98.8" pathLength="100"/></svg>
<span class="holo__tick holo__tick--tl" aria-hidden="true"></span>
<span class="holo__tick holo__tick--tr" aria-hidden="true"></span>
<span class="holo__tick holo__tick--bl" aria-hidden="true"></span>
<span class="holo__tick holo__tick--br" aria-hidden="true"></span>
<span class="holo__scan" aria-hidden="true"></span>
<span class="holo__flash" aria-hidden="true"></span>
<header class="holo__head">
<span class="holo__tag" id="holo-tag">SYSTEM</span>
<h3 class="holo__ttl" id="holo-title">RECORD</h3>
<span class="holo__code" id="holo-code">SYS.01</span>
<p class="holo__desc" id="holo-desc">Anchored record callout — the console stays live around it. Press Esc, click outside, or the close control to return to the console.</p>
<button class="holo__x" type="button" id="holo-x" aria-label="Close popup">&times;</button>
</header>
<div class="holo__body" id="holo-body">
{POPUP_PANELS}
</div>
</section>
</div>

<noscript><style>
html{{overflow:auto!important}}
.cockpit__grid{{height:auto;overflow:visible}}
.rail,.stage{{height:auto;min-height:0}}
.deck-panel{{display:flex!important}}
.kpis,.bottom,.mid,.topbar{{position:static}}
#boot{{display:none}}
</style><p style="color:#9CA3AF;padding:12px">JavaScript is off — all panels are shown below. Enable JS for the interactive cockpit.</p></noscript>
<script type="module" src="assets/js/cockpit.js?v={_JSCCK}"></script>
<script src="assets/js/vivify.js?v={_JSVIV}"></script>
</body>
</html>
'''

# --- CSP: convert inline style="..." attrs into a hashed <style> block -------
# This Chromium ignores style-ATTRIBUTE hashes but honors <style>-ELEMENT hashes,
# so inline style attributes would violate the CSP on every load. Move them all
# into one generated <style> block (static, so the no-JS fallback keeps working).
import re as _svre, hashlib as _svh, base64 as _svb
_sv_rules = []
def _sv_conv(_m):
    _tag = _m.group(0)  # full opening tag incl. < and >
    _sm = _svre.search(r' style="([^"]*)"', _tag)
    if not _sm:
        return _tag  # no inline style, leave untouched
    _val = _sm.group(1)
    _cls = "csp-sv%d" % len(_sv_rules)
    _sv_rules.append(".%s{%s}" % (_cls, _val))
    # remove the style attr from wherever it sits in the tag (must be safe for
    # tags with attributes AFTER style=, e.g. aria-label)
    _tag = _tag.replace(_sm.group(0), "", 1)
    _body, _close = _tag[:-1], _tag[-1]
    if ' class="' in _body:
        _body = _svre.sub(r' class="([^"]*)"', lambda _c: ' class="%s %s"' % (_c.group(1), _cls), _body, count=1)
    else:
        _body = _body.rstrip() + ' class="%s"' % _cls
    return _body + _close
HTML = _svre.sub(r'<[a-zA-Z][^>]*>', _sv_conv, HTML)
if _sv_rules:
    HTML = HTML.replace("</head>", "<style>" + "".join(_sv_rules) + "</style>\n</head>")

# --- strict CSP: hash every inline style (attribute + <style> block) ---------
import re as _re, hashlib as _hashlib, base64 as _b64
_hashes = set()
for _m in _re.findall(r'style="([^"]+)"', HTML):
    _hashes.add(_b64.b64encode(_hashlib.sha256(_m.encode()).digest()).decode())
for _m in _re.findall(r"<style>(.*?)</style>", HTML, _re.S):
    _hashes.add(_b64.b64encode(_hashlib.sha256(_m.encode()).digest()).decode())
_csp_hashes = " ".join(f"'sha256-{h}'" for h in sorted(_hashes))
HTML = HTML.replace("style-src 'self';", f"style-src 'self' {_csp_hashes};")

with open(f"{SITE}/index.html", "w") as fh:
    fh.write(HTML)
print(f"wrote {SITE}/index.html ({len(HTML)} bytes, csp style hashes: {len(_hashes)})")
print(f"derived: coverage={coverage:.0f}% top={[(n, v2) for n, v2, _, _ in top_skill_rows]} donut={dict(donut)} repo_langs={dict(repo_langs)} feed={[f[1] for f in feed]}")
