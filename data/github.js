/* ============================================================
   Bramwel portfolio — GitHub data module (data/github.js)

   ES module, zero dependencies. Powers the "On GitHub" section:
   contribution heatmap, stat counters, profile facts, and
   star/updated stamps on the project cards.

   Data source: ./github-data.json — a build-time snapshot of
   PUBLIC GitHub data for Jaynius, captured locally via the `gh`
   CLI (scripts/fetch_github_data.py). No token is ever sent,
   stored, or required; the site makes no third-party runtime
   requests (CSP: connect-src 'self').

   Security:
   - All dynamic DOM built with createElement + textContent
     (no innerHTML with data) to prevent XSS.
   - Fails soft: if the JSON is missing/broken the section
     degrades to a link to github.com/Jaynius.
   - Honors prefers-reduced-motion (counters handled by main.js;
     heatmap is static SVG-free DOM with hover tooltips only on
     pointer devices).

   Integration:
     main.js (ES module, at assets/js/main.js) does:
       import { initGithubSection } from "../../data/github.js";
       initGithubSection().then(initCounters);
   initGithubSection() resolves after the snapshot is rendered;
   main.js then runs the animated counters.
   ============================================================ */
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

const doc = document;

const DATA_URL = new URL("./github-data.json", import.meta.url).href;

function qs(sel, root) { return (root || doc).querySelector(sel); }

export function loadGithubData() {
  return fetch(DATA_URL, { cache: "force-cache" })
    .then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
    .catch(function () { return null; });
}

function fmtDate(iso) {
  const d = new Date(iso + "T00:00:00Z");
  return d.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
}

function setNum(id, val) {
  const el = doc.getElementById(id);
  if (el && typeof val === "number") el.setAttribute("data-count", String(val));
}

function renderHeatmap(activity) {
  const wrap = qs("#heatmap");
  if (!wrap || !activity || !activity.weeks) return;

  const weeks = activity.weeks;
  const monthRow = doc.createElement("div");
  monthRow.className = "heatmap__months";
  monthRow.setAttribute("aria-hidden", "true");

  const grid = doc.createElement("div");
  grid.className = "heatmap__grid";

  const tip = qs(".heatmap__tip");
  let lastMonth = -1;
  let best = { count: -1, date: "" };

  weeks.forEach(function (week, wi) {
    const mCell = doc.createElement("span");
    const firstDay = week[0];
    if (firstDay) {
      const m = new Date(firstDay.date + "T00:00:00Z").getUTCMonth();
      if (m !== lastMonth && wi > 0) {
        mCell.textContent = MONTHS[m];
        lastMonth = m;
      } else if (wi === 0) {
        lastMonth = m;
      }
    }
    monthRow.appendChild(mCell);

    week.forEach(function (day) {
      const cell = doc.createElement("div");
      cell.className = "heatmap__cell";
      cell.setAttribute("data-level", String(day.level));
      const label = day.count + (day.count === 1 ? " contribution" : " contributions") + " on " + fmtDate(day.date);
      cell.setAttribute("title", label);
      if (day.count > best.count) best = { count: day.count, date: day.date };
      if (tip) {
        cell.addEventListener("mouseenter", function (e) {
          tip.textContent = label;
          tip.setAttribute("data-show", "1");
          moveTip(e);
        });
        cell.addEventListener("mousemove", moveTip);
        cell.addEventListener("mouseleave", function () {
          tip.setAttribute("data-show", "0");
        });
      }
      grid.appendChild(cell);
    });
  });

  function moveTip(e) {
    if (!tip) return;
    tip.style.left = (e.clientX + 14) + "px";
    tip.style.top = (e.clientY - 10) + "px";
  }

  wrap.textContent = "";
  wrap.appendChild(monthRow);
  wrap.appendChild(grid);

  const fig = wrap.closest("figure");
  if (fig) {
    let summary = activity.totalContributions + " contributions in the last year";
    if (best.count > 0) summary += ". Busiest day: " + best.count + " on " + fmtDate(best.date) + ".";
    fig.setAttribute("aria-label", summary);
  }

  const totalEl = qs("#gh-total");
  if (totalEl) totalEl.textContent = String(activity.totalContributions);
  setNum("gh-contributions", activity.totalContributions);
  const bestEl = qs("#gh-best");
  if (bestEl && best.count > 0) {
    bestEl.textContent = best.count + " on " + fmtDate(best.date);
  }

  // "Active days (last year)": days with >=1 contribution in the calendar
  // window. (A "commits (last year)" tile is not derivable from this data:
  // the calendar aggregates all contribution types, and
  // totalCommitContributions is an all-time, default-branch-only count.)
  const activeDays = activity.weeks.reduce(
    (n, week) => n + week.filter(function (d) { return d.count > 0; }).length,
    0
  );
  setNum("gh-activedays", activeDays);
  const years = activity.years || [];
  if (years.length) {
    const el = qs("#gh-years");
    if (el) el.textContent = years[years.length - 1] + " \u2192 " + years[0];
  }
}

function renderUser(user) {
  if (!user) return;
  setNum("gh-repos", user.publicRepos);
  setNum("gh-followers", user.followers);
  if (user.createdAt) {
    const since = new Date(user.createdAt).getUTCFullYear();
    const el = qs("#gh-since");
    if (el) el.textContent = String(since);
    const yrs = qs("#gh-years-coding");
    if (yrs) yrs.textContent = String(Math.max(1, new Date().getUTCFullYear() - since));
  }
  const bio = qs("#gh-bio");
  if (bio && user.bio) bio.textContent = user.bio;
}

function enrichProjects(repos) {
  if (!repos || !repos.length) return;
  repos.forEach(function (r) {
    const card = qs('[data-repo="' + CSS.escape(r.name) + '"]');
    if (!card) return;
    const stars = qs("[data-meta='stars']", card);
    if (stars) stars.textContent = "\u2605 " + r.stars;
    const pushed = qs("[data-meta='pushed']", card);
    if (pushed && r.pushedAt) {
      const d = new Date(r.pushedAt);
      const days = Math.floor((Date.now() - d.getTime()) / 86400000);
      pushed.textContent = days <= 1 ? "updated today"
        : days < 30 ? "updated " + days + "d ago"
        : "updated " + d.toLocaleDateString("en-GB", { month: "short", year: "numeric" });
    }
  });
}

function renderErrorState() {
  const wrap = qs("#heatmap");
  if (!wrap) return;
  wrap.textContent = "";
  const p = doc.createElement("p");
  p.className = "form__hint";
  p.appendChild(doc.createTextNode("GitHub activity is unavailable right now. See "));
  const a = doc.createElement("a");
  a.href = "https://github.com/Jaynius";
  a.target = "_blank";
  a.rel = "noopener noreferrer";
  a.textContent = "github.com/Jaynius";
  p.appendChild(a);
  p.appendChild(doc.createTextNode(" directly."));
  wrap.appendChild(p);
}

/**
 * Render the "On GitHub" section from the static snapshot.
 * Resolves with the data object (null if the snapshot is
 * missing/broken, in which case a soft error state is shown).
 * main.js runs initCounters() after this resolves so the
 * animated counters pick up the freshly-set data-count values.
 */
export function initGithubSection() {
  return loadGithubData().then(function (data) {
    if (!data) {
      renderErrorState();
      return null;
    }
    renderHeatmap(data.activity);
    renderUser(data.user);
    enrichProjects(data.repos);
    const gen = qs("#gh-generated");
    if (gen && data.generatedAt) {
      gen.textContent = "· snapshot " + data.generatedAt.slice(0, 10);
    }
    return data;
  });
}
