"""Draws the GitHub activity card (dark and light) from GitHub's GraphQL API.

Runs in GitHub Actions with the built-in token. Only public data is read.
If the API call fails, the old cards stay as they are.
"""
import json
import os
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from xml.sax.saxutils import escape

LOGIN = os.environ.get("GITHUB_USERNAME", "jsurya114")
OUT = Path(__file__).resolve().parent.parent / "assets"

QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      totalCommitContributions
      totalPullRequestContributions
      totalPullRequestReviewContributions
      contributionCalendar { totalContributions weeks { contributionDays { date contributionCount } } }
    }
    repositories(ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false, first: 1) { totalCount }
  }
}
"""

THEMES = {
    "dark": dict(bg="#131417", ink="#f3f1ec", mut="#9a9ca3", acc="#f5a524", tile="#1c1e23", line="#33363d",
                 cells=("#22252b", "#5c3d0c", "#94600f", "#c98114", "#f5a524")),
    "light": dict(bg="#fbfaf7", ink="#1b1b1d", mut="#64666c", acc="#b45309", tile="#ffffff", line="#e2ded5",
                  cells=("#ece8df", "#f3d9a8", "#e6ad55", "#c97d1c", "#9a5a0b")),
}
SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"


def fetch(token):
    to = datetime.now(timezone.utc).replace(microsecond=0)
    frm = to - timedelta(days=364)
    body = json.dumps({"query": QUERY, "variables": {"login": LOGIN, "from": frm.isoformat(), "to": to.isoformat()}}).encode()
    req = urllib.request.Request("https://api.github.com/graphql", data=body,
                                 headers={"Authorization": f"bearer {token}", "Content-Type": "application/json",
                                          "User-Agent": "profile-activity-card"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if data.get("errors") or not data.get("data", {}).get("user"):
        raise RuntimeError(f"GitHub API error: {data.get('errors')}")
    u = data["data"]["user"]
    cc = u["contributionsCollection"]
    days = [d for w in cc["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    return dict(total=cc["contributionCalendar"]["totalContributions"], commits=cc["totalCommitContributions"],
                prs=cc["totalPullRequestContributions"], reviews=cc["totalPullRequestReviewContributions"],
                repos=u["repositories"]["totalCount"], days=days, stamp=to)


def level(n, peak):
    if n == 0:
        return 0
    return min(4, 1 + int(3 * n / max(peak, 1)))


def card(m, c):
    W, H = 1200, 330
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-labelledby="t d">',
         f'<title id="t">GitHub activity for {LOGIN}</title>',
         f'<desc id="d">{m["total"]} contributions in the last year, {m["commits"]} commits, {m["prs"]} pull requests, '
         f'{m["reviews"]} reviews, {m["repos"]} public repositories. Updated {m["stamp"]:%d %b %Y}.</desc>',
         f'<rect x=".5" y=".5" width="{W-1}" height="{H-1}" rx="20" fill="{c["bg"]}" stroke="{c["line"]}"/>',
         f'<rect width="{W}" height="3" rx="1.5" fill="{c["acc"]}"/>']
    t = lambda x, y, s, fill, size, w=400, fam=SANS, extra="": o.append(
        f'<text x="{x}" y="{y}" fill="{fill}" font-family="{fam}" font-size="{size}" font-weight="{w}" {extra}>{escape(str(s))}</text>')
    t(40, 52, "LAST 12 MONTHS ON GITHUB", c["acc"], 13, 700, MONO, 'letter-spacing="2"')
    t(W - 40, 52, f"updated {m['stamp']:%d %b %Y}", c["mut"], 12, 400, MONO, 'text-anchor="end"')
    stats = [(m["total"], "contributions"), (m["commits"], "commits"), (m["prs"], "pull requests"),
             (m["reviews"], "reviews"), (m["repos"], "public repos")]
    tw = (W - 80 - 4 * 14) / 5
    for i, (v, lab) in enumerate(stats):
        x = 40 + i * (tw + 14)
        o.append(f'<rect x="{x:.0f}" y="72" width="{tw:.0f}" height="84" rx="12" fill="{c["tile"]}" stroke="{c["line"]}"/>')
        t(f"{x+18:.0f}", 116, f"{v:,}", c["acc"] if i == 0 else c["ink"], 32, 800)
        t(f"{x+18:.0f}", 140, lab, c["mut"], 13)
    days = m["days"][-371:]
    peak = sorted(d["contributionCount"] for d in days)[int(len(days) * 0.95)] if days else 1
    size, gap = 15, 4
    cols = (len(days) + 6) // 7
    gx = (W - cols * (size + gap) + gap) / 2
    first_dow = (datetime.fromisoformat(days[0]["date"]).weekday() + 1) % 7 if days else 0
    for i, d in enumerate(days):
        k = i + first_dow
        x, y = gx + (k // 7) * (size + gap), 180 + (k % 7) * (size + gap)
        o.append(f'<rect x="{x:.0f}" y="{y}" width="{size}" height="{size}" rx="3" fill="{c["cells"][level(d["contributionCount"], peak)]}">'
                 f'<title>{d["date"]}: {d["contributionCount"]}</title></rect>')
    o.append("</svg>")
    return "\n".join(o)


def main():
    token = os.environ.get("GH_TOKEN")
    if not token:
        sys.exit("GH_TOKEN is not set")
    m = fetch(token)
    OUT.mkdir(exist_ok=True)
    for name, theme in THEMES.items():
        (OUT / f"activity-{name}.svg").write_text(card(m, theme), encoding="utf-8")
    print(f"{m['total']} contributions, {m['repos']} repos")


if __name__ == "__main__":
    main()
