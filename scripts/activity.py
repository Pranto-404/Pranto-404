"""Draws profile/activity.svg from live GitHub data.

Runs daily in GitHub Actions with the built-in GITHUB_TOKEN (public data only).
Local preview: python3 scripts/activity.py --mock
"""
import datetime as dt
import json
import os
import random
import sys
import urllib.request
from collections import Counter
from xml.sax.saxutils import escape as esc

LOGIN = os.environ.get("PROFILE_LOGIN", "Pranto-404")
OUT = os.path.join(os.path.dirname(__file__), "..", "profile", "activity.svg")

SANS = "'Segoe UI', Ubuntu, 'Helvetica Neue', Arial, sans-serif"
MONO = "'Cascadia Code', 'JetBrains Mono', 'SF Mono', Consolas, 'Liberation Mono', 'DejaVu Sans Mono', monospace"
BG, PANEL, LINE, ACC, AMB, DIM, TXT, SUB = "#0a0d13", "#0f141c", "#1f2a3c", "#3ddc97", "#ffb547", "#5b6b85", "#e8edf5", "#9aa8c0"
LEVELS = ["#151b25", "#0f3d2b", "#14704a", "#25a86b", "#3ddc97"]

QUERY = """
query($login: String!) {
  user(login: $login) {
    createdAt
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalPullRequestReviewContributions
      totalIssueContributions
      restrictedContributionsCount
      contributionCalendar { totalContributions weeks { contributionDays { date contributionCount weekday } } }
    }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, orderBy: {field: PUSHED_AT, direction: DESC}) {
      totalCount
      nodes { name pushedAt languages(first: 10, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name color } } } }
    }
  }
}"""

SKIP_LANGS = {"Batchfile", "PowerShell", "Shell", "Dockerfile", "Makefile", "CMake", "Procfile"}


def fetch():
    token = os.environ["GITHUB_TOKEN"]
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": LOGIN}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json", "User-Agent": "profile-activity"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if "errors" in data:
        raise SystemExit(f"GraphQL error: {data['errors']}")
    return data["data"]["user"]


def mock():
    random.seed(4)
    today = dt.date.today()
    start = today - dt.timedelta(days=364 + (today.weekday() + 1) % 7)
    weeks, d = [], start
    while d <= today:
        wk = []
        for _ in range(7):
            if d > today:
                break
            burst = 1 if d > today - dt.timedelta(days=60) else .35
            n = 0 if random.random() > .55 * burst else random.choice([1, 1, 2, 3, 4, 6, 9, 14])
            wk.append({"date": d.isoformat(), "contributionCount": n, "weekday": (d.weekday() + 1) % 7})
            d += dt.timedelta(days=1)
        weeks.append({"contributionDays": wk})
    total = sum(x["contributionCount"] for w in weeks for x in w["contributionDays"])
    langs = [("JavaScript", "#f1e05a", 46), ("TypeScript", "#3178c6", 23), ("CSS", "#663399", 11), ("HTML", "#e34c26", 7),
             ("C++", "#f34b7d", 4), ("Python", "#3572A5", 4), ("Kotlin", "#A97BFF", 3)]
    return {"createdAt": "2023-11-06T00:00:00Z",
            "contributionsCollection": {"totalCommitContributions": 196, "totalPullRequestContributions": 30,
                                        "totalPullRequestReviewContributions": 2, "totalIssueContributions": 3,
                                        "restrictedContributionsCount": 0,
                                        "contributionCalendar": {"totalContributions": total, "weeks": weeks}},
            "repositories": {"totalCount": 9, "nodes": [{"name": "x", "pushedAt": "", "languages": {"edges": [
                {"size": s * 1000, "node": {"name": n, "color": c}} for n, c, s in langs]}}]}}


def streaks(days):
    counts = [d["contributionCount"] for d in days]
    longest = run = 0
    for c in counts:
        run = run + 1 if c else 0
        longest = max(longest, run)
    cur, i = 0, len(counts) - 1
    if i >= 0 and counts[i] == 0:  # today not counted yet
        i -= 1
    while i >= 0 and counts[i]:
        cur += 1; i -= 1
    return cur, longest


def level(c, q):
    if c == 0:
        return 0
    for k, t in enumerate(q, 1):
        if c <= t:
            return k
    return 4


def build(u):
    cc = u["contributionsCollection"]
    cal = cc["contributionCalendar"]
    weeks = cal["weeks"]
    days = [d for w in weeks for d in w["contributionDays"]]
    total = cal["totalContributions"]
    cur, longest = streaks(days)
    active = sum(1 for d in days if d["contributionCount"])
    nz = sorted(d["contributionCount"] for d in days if d["contributionCount"])
    q = [nz[int(len(nz) * f)] for f in (.25, .5, .75)] if nz else [1, 2, 3]
    best = max(days, key=lambda d: d["contributionCount"]) if days else None

    by_wd = Counter()
    for d in days:
        by_wd[d["weekday"]] += d["contributionCount"]
    lang = Counter(); colors = {}
    for r in u["repositories"]["nodes"]:
        for e in r["languages"]["edges"]:
            n = e["node"]["name"]
            if n in SKIP_LANGS:
                continue
            lang[n] += e["size"]; colors[n] = e["node"]["color"] or "#8b949e"
    weekly = [sum(d["contributionCount"] for d in w["contributionDays"]) for w in weeks]

    W, H = 1200, 584
    P = []
    css = """
.in{opacity:0;animation:in .8s cubic-bezier(.16,1,.3,1) forwards}
.cell{opacity:0;animation:pop .5s ease-out forwards}
.bar{transform-box:fill-box;transform-origin:bottom;transform:scaleY(0);animation:grow 1s cubic-bezier(.16,1,.3,1) forwards}
.hbar{transform-box:fill-box;transform-origin:left;transform:scaleX(0);animation:growx 1.2s cubic-bezier(.16,1,.3,1) forwards}
.line{animation:draw 2.2s cubic-bezier(.65,0,.35,1) .6s forwards}
.live{animation:blink 1.6s ease-in-out infinite}
@keyframes in{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}
@keyframes pop{from{opacity:0}to{opacity:1}}
@keyframes grow{to{transform:scaleY(1)}}
@keyframes growx{to{transform:scaleX(1)}}
@keyframes draw{to{stroke-dashoffset:0}}
@keyframes blink{50%{opacity:.2}}
@media (prefers-reduced-motion: reduce){*{animation:none!important}.in,.cell{opacity:1}.bar,.hbar{transform:none}.line{stroke-dashoffset:0}}"""

    # header row
    today = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    P.append(f'<text x="32" y="44" font-family="{MONO}" font-size="14" fill="{DIM}">//</text>'
             f'<text x="56" y="44" font-family="{MONO}" font-size="14" font-weight="600" fill="{ACC}">github activity · last 12 months</text>'
             f'<circle cx="{W - 32 - len("live · updated " + today) * 12.5 * .6 - 12:.0f}" cy="39.5" r="4" fill="{ACC}" class="live"/>'
             f'<text x="{W - 32}" y="44" text-anchor="end" font-family="{MONO}" font-size="12.5" fill="{DIM}">live · updated {today}</text>')

    # KPI tiles
    kpis = [(f"{total:,}", "contributions"), (f"{cc['totalCommitContributions']:,}", "commits"),
            (f"{cc['totalPullRequestContributions']:,}", "pull requests"), (f"{u['repositories']['totalCount']}", "public repos"),
            (f"{cur}d", "current streak"), (f"{longest}d", "longest streak")]
    gap, ty = 12, 66
    tw = (W - 64 - 5 * gap) / 6
    for i, (v, l) in enumerate(kpis):
        x = round(32 + i * (tw + gap), 1)
        col = AMB if "streak" in l and i == 4 else TXT
        P.append(f'<g class="in" style="animation-delay:{.05 + i * .06:.2f}s"><rect x="{x}" y="{ty}" width="{tw:.1f}" height="84" rx="10" fill="{PANEL}" stroke="{LINE}"/>'
                 f'<text x="{x + 18}" y="{ty + 46}" font-family="{MONO}" font-size="30" font-weight="700" fill="{col}">{esc(v)}</text>'
                 f'<text x="{x + 18}" y="{ty + 68}" font-family="{MONO}" font-size="12" fill="{DIM}">{esc(l)}</text></g>')

    # heatmap
    cell, cg = 13, 3
    hx, hy = 64, 196
    months, last_m = [], None
    for wi, w in enumerate(weeks):
        first = dt.date.fromisoformat(w["contributionDays"][0]["date"])
        if first.month != last_m:
            if last_m is not None or first.day <= 7:
                months.append((wi, first.strftime("%b").lower()))
            last_m = first.month
        for d in w["contributionDays"]:
            lv = level(d["contributionCount"], q)
            delay = .3 + wi * .018 + d["weekday"] * .01
            P.append(f'<rect class="cell" style="animation-delay:{delay:.3f}s" x="{hx + wi * (cell + cg)}" y="{hy + d["weekday"] * (cell + cg)}" '
                     f'width="{cell}" height="{cell}" rx="3" fill="{LEVELS[lv]}"><title>{d["date"]}: {d["contributionCount"]}</title></rect>')
    for wi, m in months:
        if wi < len(weeks) - 2:
            P.append(f'<text class="in" x="{hx + wi * (cell + cg)}" y="{hy - 10}" font-family="{MONO}" font-size="11" fill="{DIM}">{m}</text>')
    for wd, lab in ((1, "mon"), (3, "wed"), (5, "fri")):
        P.append(f'<text class="in" x="{hx - 10}" y="{hy + wd * (cell + cg) + 10}" text-anchor="end" font-family="{MONO}" font-size="11" fill="{DIM}">{lab}</text>')
    lx = hx + len(weeks) * (cell + cg) - 5 * (cell + cg) - 40
    ly = hy + 7 * (cell + cg) + 14
    P.append(f'<text x="{lx - 8}" y="{ly + 10}" text-anchor="end" font-family="{MONO}" font-size="11" fill="{DIM}">less</text>')
    for k, c in enumerate(LEVELS):
        P.append(f'<rect x="{lx + k * 16}" y="{ly}" width="12" height="12" rx="3" fill="{c}"/>')
    P.append(f'<text x="{lx + 5 * 16 + 4}" y="{ly + 10}" font-family="{MONO}" font-size="11" fill="{DIM}">more</text>')
    hm_right = hx + len(weeks) * (cell + cg)
    if best and best["contributionCount"]:
        P.append(f'<text class="in" x="{hx}" y="{ly + 10}" font-family="{MONO}" font-size="11.5" fill="{SUB}">'
                 f'{active} active days · best day <tspan fill="{AMB}">{best["contributionCount"]}</tspan> on {dt.date.fromisoformat(best["date"]).strftime("%d %b %Y")}</text>')

    # weekday rhythm (right of heatmap)
    rx0 = hm_right + 28
    rw = W - 32 - rx0
    P.append(f'<text class="in" x="{rx0}" y="{hy - 10}" font-family="{MONO}" font-size="11" fill="{DIM}">weekly rhythm</text>')
    mx = max(by_wd.values() or [1]) or 1
    bw = (rw - 6 * 6) / 7
    names = "smtwtfs"
    for wd in range(7):
        v = by_wd[wd]
        h = max(3, 96 * v / mx)
        x = rx0 + wd * (bw + 6)
        col = AMB if v == mx else ACC
        P.append(f'<rect class="bar" style="animation-delay:{.6 + wd * .07:.2f}s" x="{x:.1f}" y="{hy + 104 - h:.1f}" width="{bw:.1f}" height="{h:.1f}" rx="3" fill="{col}" fill-opacity="{.95 if v == mx else .55}"/>'
                 f'<text x="{x + bw / 2:.1f}" y="{hy + 122}" text-anchor="middle" font-family="{MONO}" font-size="11" fill="{DIM}">{names[wd]}</text>')

    # weekly trend line (bottom left)
    by = 400
    P.append(f'<line x1="32" x2="{W - 32}" y1="{by - 26}" y2="{by - 26}" stroke="{LINE}" stroke-dasharray="2 6"/>')
    tx, tw2, th = 32, 640, 120
    P.append(f'<text class="in" x="{tx}" y="{by}" font-family="{MONO}" font-size="11" fill="{DIM}">contributions per week</text>')
    mw = max(weekly or [1]) or 1
    pts = []
    for i, v in enumerate(weekly):
        x = tx + i * tw2 / max(1, len(weekly) - 1)
        y = by + 22 + th - th * v / mw
        pts.append((x, y))
    if pts:
        d = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        area = d + f" L{pts[-1][0]:.1f},{by + 22 + th} L{pts[0][0]:.1f},{by + 22 + th} Z"
        L = sum(((pts[i + 1][0] - pts[i][0]) ** 2 + (pts[i + 1][1] - pts[i][1]) ** 2) ** .5 for i in range(len(pts) - 1))
        P.append(f'<path class="in" style="animation-delay:1.4s" d="{area}" fill="url(#ar)"/>')
        P.append(f'<path class="line" d="{d}" fill="none" stroke="{ACC}" stroke-width="2.2" stroke-linejoin="round" style="stroke-dasharray:{L:.0f};stroke-dashoffset:{L:.0f}"/>')
        ex, ey = pts[-1]
        P.append(f'<circle class="in" style="animation-delay:2.6s" cx="{ex:.1f}" cy="{ey:.1f}" r="4.5" fill="{AMB}"/>'
                 f'<text class="in" style="animation-delay:2.6s" x="{ex - 8:.1f}" y="{ey - 10:.1f}" text-anchor="end" font-family="{MONO}" font-size="11" fill="{AMB}">this week: {weekly[-1]}</text>')
        for gy_ in (0, .5, 1):
            yy = by + 22 + th * gy_
            P.append(f'<line x1="{tx}" x2="{tx + tw2}" y1="{yy:.1f}" y2="{yy:.1f}" stroke="{LINE}" stroke-opacity=".6"/>')

    # languages (bottom right)
    lx0, lw = 712, W - 32 - 712
    P.append(f'<text class="in" x="{lx0}" y="{by}" font-family="{MONO}" font-size="11" fill="{DIM}">languages across public repos</text>')
    tot = sum(lang.values()) or 1
    top = lang.most_common(6)
    other = tot - sum(v for _, v in top)
    segs = top + ([("other", other)] if other > 0 else [])
    x = lx0
    for i, (n, v) in enumerate(segs):
        w = lw * v / tot
        col = colors.get(n, "#3a4658")
        P.append(f'<rect class="hbar" style="animation-delay:{.8 + i * .08:.2f}s" x="{x:.1f}" y="{by + 18}" width="{max(w - 2, 1):.1f}" height="12" rx="3" fill="{col}"/>')
        x += w
    for i, (n, v) in enumerate(segs):
        col = colors.get(n, "#3a4658")
        cx = lx0 + (i % 2) * (lw / 2)
        cy = by + 58 + (i // 2) * 24
        P.append(f'<g class="in" style="animation-delay:{1 + i * .06:.2f}s"><rect x="{cx}" y="{cy - 9}" width="10" height="10" rx="2" fill="{col}"/>'
                 f'<text x="{cx + 18}" y="{cy}" font-family="{SANS}" font-size="13.5" fill="{TXT}">{esc(n)}</text>'
                 f'<text x="{cx + lw / 2 - 24}" y="{cy}" text-anchor="end" font-family="{MONO}" font-size="12.5" fill="{SUB}">{100 * v / tot:.1f}%</text></g>')

    defs = (f'<linearGradient id="ar" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{ACC}" stop-opacity=".28"/>'
            f'<stop offset="1" stop-color="{ACC}" stop-opacity="0"/></linearGradient>'
            f'<pattern id="dots" width="22" height="22" patternUnits="userSpaceOnUse"><circle cx="1.5" cy="1.5" r="1.1" fill="#8aa0c8"/></pattern>')
    label = (f"GitHub activity for {LOGIN} over the last 12 months: {total} contributions, {cc['totalCommitContributions']} commits, "
             f"{cc['totalPullRequestContributions']} pull requests, current streak {cur} days, longest streak {longest} days.")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{esc(label)}">'
            f'<title>{esc(label)}</title><defs>{defs}<style>{css}</style></defs>'
            f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="16" fill="{BG}" stroke="{LINE}"/>'
            f'<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="16" fill="url(#dots)" opacity=".07"/>'
            + "".join(P) + "</svg>")


if __name__ == "__main__":
    user = mock() if "--mock" in sys.argv else fetch()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(build(user))
    print("wrote", OUT)
