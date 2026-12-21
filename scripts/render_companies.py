#!/usr/bin/env python3
"""render_companies.py - generate the #companies section of index.html
status-driven from content/facts.json -> autonomousCompanies (BRA-76/BRA-78).

Pack v4 semantics (founder directive 2026-12-20 08:23 UTC, BRA-76):

  * NO outbound links on any company card. The "VIEW LIVE BOARD" anchors are
    gone; names, badges and chips are plain text. Board URLs live only in
    facts.json meta.boardProvenance (internal provenance, never rendered).
  * A FOURTH company exists (social media + marketing AI). Its final name is
    pending founder confirmation; the founder authorized rendering the card
    NOW with a descriptive placeholder name (status "name_pending").

status drives the card state:

  confirmed    -> full card (name, one-liner, body, agents, stack chips,
                  badges). agentCount null hides the Agents row entirely.
  name_pending -> full card exactly like confirmed (founder-authorized
                  placeholder copy; name/oneLiner required). Ticker is
                  optional: absent ticker hides the mono monogram. The card
                  carries data-name-placeholder="true" when
                  nameIsPlaceholder is set, for the mechanical swap when
                  the founder confirms the final name.
  pending_founder_confirmation
               -> legacy ticker-only placeholder slot (workingTitle
                  monogram, honest "pending" label). Null name/oneLiner/
                  body are never rendered and nothing is invented.
  any other status -> treated as legacy pending (conservative).

Publish gate: data-publish-gate mirrors facts.json
autonomousCompanies.publishGate ("cleared" -> "open"); otherwise it is
"open" only while every company is confirmed. Public deployment itself is
gated separately on BRA-82 (QA PASS) + founder approval.

Name-confirmation swap procedure (when the founder names company #4):
    1. PM updates /root/portfolio/content/facts.json (status -> confirmed,
       final name, ticker if any; drop nameIsPlaceholder).
    2. python3 site/scripts/render_companies.py
    3. Re-run the responsive matrix, then close BRA-76.

Usage:  python3 render_companies.py [path/to/facts.json]
Splices between the sentinels in site/index.html:
    <!-- companies:begin -->  ...  <!-- companies:end -->
Also vendors the source facts.json to site/data/facts.json so the shipped
site is self-contained and auditable.
"""
import html
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent          # site/scripts
SITE = HERE.parent                              # site/
INDEX = SITE / "index.html"
VENDORED = SITE / "data" / "facts.json"
DEFAULT_FACTS = Path("/root/portfolio/content/facts.json")

BEGIN = "<!-- companies:begin -->"
END = "<!-- companies:end -->"

# Legacy pre-confirmation placeholder copy (ticker-only slots). Deliberately
# generic: it states only what the founder already said publicly (autonomous
# AI companies on Paperclip) and flags the pending state.
PLACEHOLDER_LINE = (
    "An autonomous AI company running on Paperclip. The full name and "
    "description land here once the founder confirms them."
)
PENDING_TAG = "Name pending founder confirmation"
PENDING_AGENTS = "To be confirmed"

# Badge text -> modifier class. Unknown badge text renders plain.
BADGE_CLASS = {
    "Live board": "company-card__badge--live",
    "Flagship": "company-card__badge--flagship",
    "Name pending": "company-card__badge--pending",
}


def e(value):
    """Escape interpolated data. All facts.json strings pass through here."""
    return html.escape(str(value), quote=True)


def fail(msg):
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(1)


def badge_html(text, indent):
    t = e(text)
    cls = BADGE_CLASS.get(text)
    klass = f"company-card__badge {cls}" if cls else "company-card__badge"
    dot = '<i class="live-dot" aria-hidden="true"></i>' if text == "Live board" else ""
    return f'{indent}<span class="{klass}">{dot}{t}</span>\n'


def card_html(c, idx):
    """One company card. Status-driven; pack v4 renders NO links."""
    status = str(c.get("status") or "")
    confirmed = status == "confirmed"
    name_pending = status == "name_pending"
    full = confirmed or name_pending
    if not full and status != "pending_founder_confirmation":
        print(f"WARN: {c.get('id')}: unknown status {status!r}; rendering as pending")
    legacy_pending = not full

    cid = e(c.get("id") or f"company-{idx}")
    ticker = c.get("ticker") or c.get("workingTitle")

    if full:
        for field in ("name", "oneLiner"):
            if not c.get(field):
                fail(f"company {cid}: status={status} but {field} is empty")
        if name_pending and not c.get("nameIsPlaceholder"):
            print(
                f"WARN: {cid}: status=name_pending without nameIsPlaceholder flag"
            )
    else:
        if not ticker:
            fail(f"company #{idx}: legacy pending slot needs ticker or workingTitle")
        for field in ("name", "oneLiner", "body"):
            if c.get(field):
                # Legacy pending slot must stay ticker-only; refuse to leak
                # unconfirmed copy.
                fail(
                    f"company {cid}: status={status} but {field} is set; "
                    "pending slots render ticker-only (clear the field or confirm)"
                )

    i = " " * 10   # article indent inside .companies__grid (8) + 2
    h = " " * 12   # child indent
    klass = (
        "company-card company-card--pending reveal"
        if legacy_pending
        else "company-card reveal"
    )
    delay = "" if idx == 0 else f' data-delay="{idx}"'
    placeholder_attr = (
        ' data-name-placeholder="true"'
        if full and c.get("nameIsPlaceholder")
        else ""
    )
    out = [
        f'{i}<article class="{klass}"{delay} data-company="{cid}" '
        f'data-status="{e(status)}"{placeholder_attr}>\n',
        f'{h}<div class="company-card__head">\n',
    ]
    if ticker:
        out.append(
            f'{h}  <span class="company-card__mono" aria-hidden="true">{e(ticker)}</span>\n'
        )
    if full:
        out.append(f'{h}  <h3 class="company-card__name">{e(c["name"])}</h3>\n')
    else:
        out.append(f'{h}  <h3 class="company-card__name">{e(ticker)}</h3>\n')
    for b in c.get("badges") or []:
        out.append(badge_html(b, h + "  "))
    out.append(f'{h}</div>\n')

    if full:
        out.append(f'{h}<p class="company-card__line">{e(c["oneLiner"])}</p>\n')
        if c.get("body"):
            out.append(f'{h}<p class="company-card__body">{e(c["body"])}</p>\n')
    else:
        out.append(f'{h}<span class="hud-tag hud-tag--warn">{e(PENDING_TAG)}</span>\n')
        out.append(
            f'{h}<p class="company-card__line company-card__line--placeholder">'
            f'{e(PLACEHOLDER_LINE)}</p>\n'
        )

    # agentCount null on a full card (PAP/HTF/#4) renders NO Agents row;
    # dim "To be confirmed" chips only ever appear on legacy pending slots.
    agents = c.get("agentCount")
    facts_rows = []
    if isinstance(agents, int):
        facts_rows.append(
            f'{h}  <div><dt class="hud-tag">Agents</dt>'
            f'<dd><span class="chip">{e(agents)} agents</span></dd></div>\n'
        )
    elif legacy_pending:
        facts_rows.append(
            f'{h}  <div><dt class="hud-tag">Agents</dt>'
            f'<dd><span class="chip chip--dim">{e(PENDING_AGENTS)}</span></dd></div>\n'
        )
    stack_chips = "".join(
        f'<span class="chip">{e(s)}</span>' for s in (c.get("stack") or [])
    )
    if stack_chips:
        facts_rows.append(
            f'{h}  <div><dt class="hud-tag">Stack</dt><dd>{stack_chips}</dd></div>\n'
        )
    elif legacy_pending:
        facts_rows.append(
            f'{h}  <div><dt class="hud-tag">Stack</dt>'
            f'<dd><span class="chip chip--dim">{e(PENDING_AGENTS)}</span></dd></div>\n'
        )
    if facts_rows:
        out += [
            f'{h}<dl class="company-card__facts">\n',
            *facts_rows,
            f'{h}</dl>\n',
        ]
    # Pack v4: NO board link. Cards never link out (founder directive).
    out.append(f'{i}</article>\n')
    return "".join(out)


def section_html(ac):
    companies = sorted(ac.get("companies") or [], key=lambda c: c.get("order", 99))
    if not companies:
        fail("autonomousCompanies.companies is empty")
    if ac.get("cardLinks") and ac["cardLinks"] != "none":
        fail(f"unsupported cardLinks value {ac['cardLinks']!r} (pack v4 renders none)")
    publish_gate = str(ac.get("publishGate") or "")
    if publish_gate == "cleared":
        gate = "open"
    else:
        gate = "open" if all(c.get("status") == "confirmed" for c in companies) else "closed"

    s4, s6, s8 = " " * 4, " " * 6, " " * 8
    parts = [
        f'{s4}<!-- ================= AUTONOMOUS COMPANIES =================\n',
        f'{s4}     GENERATED by scripts/render_companies.py from\n',
        f'{s4}     content/facts.json -> autonomousCompanies. Do not hand-edit;\n',
        f'{s4}     re-run the script after any pack update (BRA-78).\n',
        f'{s4}     Pack v4: no outbound links on cards (founder directive).\n',
        f'{s4}     publishGate ({gate}): {e(publish_gate)} -->\n',
        f'{s4}<section class="section" id="companies" aria-labelledby="companies-title" data-publish-gate="{gate}">\n',
        f'{s6}<div class="container">\n',
        f'{s8}<div class="section-header reveal">\n',
        f'{s8}  <span class="section-eyebrow">{e(ac.get("eyebrow", ""))}</span>\n',
        f'{s8}  <h2 class="section-title" id="companies-title">{e(ac.get("title", ""))}</h2>\n',
        f'{s8}</div>\n',
        f'{s8}<p class="companies__intro reveal">{e(ac.get("intro", ""))}</p>\n',
        f'{s8}<div class="companies__grid">\n',
    ]
    for idx, c in enumerate(companies):
        parts.append(card_html(c, idx))
    parts += [
        f'{s8}</div>\n',
        f'{s6}</div>\n',
        f'{s4}</section>\n',
    ]
    return "".join(parts), gate


def main():
    facts_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_FACTS
    if not facts_path.exists():
        fail(f"facts file not found: {facts_path}")
    try:
        facts = json.loads(facts_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        fail(f"{facts_path}: invalid JSON ({exc})")

    ac = facts.get("autonomousCompanies")
    if not isinstance(ac, dict):
        fail(f"{facts_path}: missing autonomousCompanies object")

    index_src = INDEX.read_text(encoding="utf-8")
    if BEGIN not in index_src or END not in index_src:
        print(
            f"ERROR: sentinels '{BEGIN}' / '{END}' not found in {INDEX}",
            file=sys.stderr,
        )
        sys.exit(2)
    if index_src.index(BEGIN) >= index_src.index(END):
        fail("sentinel order is wrong (begin must come before end)")

    block, gate = section_html(ac)
    head, rest = index_src.split(BEGIN, 1)
    _old, tail = rest.split(END, 1)
    new_index = head + BEGIN + "\n" + block.rstrip("\n") + "\n" + f'{END}' + tail

    INDEX.write_text(new_index, encoding="utf-8")
    VENDORED.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(facts_path, VENDORED)

    statuses = ", ".join(
        f'{c.get("ticker") or c.get("workingTitle") or c.get("id")}={c.get("status")}'
        for c in sorted(ac.get("companies") or [], key=lambda c: c.get("order", 99))
    )
    links = "none" if "board-link" not in block else "PRESENT (BUG)"
    print(f"OK: section regenerated (publish-gate {gate}); {statuses}")
    print(f"OK: card links: {links}")
    print(f"OK: vendored {facts_path} -> {VENDORED}")
    if gate == "closed":
        print(
            "NOTE: gate closed - placeholders may show in local preview only; "
            "do NOT publish this section publicly until the gate clears."
        )


if __name__ == "__main__":
    main()
