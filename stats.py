"""Rebuild assets/stats-*.svg from public numbers. Run: uv run stats.py (needs a signed-in gh)."""
import json
import subprocess
import urllib.request
from datetime import datetime, timezone

USER = "mariadb-RupeshBiswas"
PACKAGES = ["local-stt", "bq-readonly-mcp", "google-sheets-mcp"]
QUERY = """query($u:String!,$q:String!){
  user(login:$u){contributionsCollection{contributionCalendar{
    totalContributions weeks{contributionDays{contributionCount}}}}}
  search(query:$q,type:ISSUE){issueCount}}"""
THEMES = {
    "dark": dict(bg="#0d1117", line="#30363d", text="#f0f6fc", muted="#9198a1", accent="#ff6b81"),
    "light": dict(bg="#ffffff", line="#d1d9e0", text="#1f2328", muted="#59636e", accent="#c92a45"),
}


def github():
    search = f"author:{USER} type:pr is:merged is:public"
    command = ["gh", "api", "graphql", "-f", f"u={USER}", "-f", f"q={search}", "-f", f"query={QUERY}"]
    return json.loads(subprocess.run(command, check=True, capture_output=True, text=True).stdout)["data"]


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "profile-stats"})
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.load(response)


def card(theme, tiles, weeks, active_days, today):
    parts = []
    for i, (value, label) in enumerate(tiles):
        x = 60 + i * 280
        parts.append(f'<text x="{x}" y="92" font-size="54" font-weight="700" fill="{theme["accent"]}">{value:,}</text>')
        parts.append(f'<text x="{x}" y="128" font-size="23" fill="{theme["muted"]}">{label}</text>')
    step = 1080 / len(weeks)
    for i, count in enumerate(weeks):
        height = max(3, 120 * count / max(weeks))
        color = theme["accent"] if count else theme["line"]
        parts.append(f'<rect x="{60 + i * step:.1f}" y="{300 - height:.1f}" width="{step - 5:.1f}" height="{height:.1f}" rx="3" fill="{color}"/>')
    summary = ", ".join(f"{value:,} {label}" for value, label in tiles)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 370" role="img" aria-labelledby="t">
<title id="t">{summary}. As of {today}.</title>
<rect x="1" y="1" width="1198" height="368" rx="18" fill="{theme["bg"]}" stroke="{theme["line"]}" stroke-width="2"/>
<g font-family="-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif">
{chr(10).join(parts)}
<text x="60" y="340" font-size="21" fill="{theme["muted"]}">Contributions per week, past year. Active on {active_days} days.</text>
<text x="1140" y="340" font-size="21" text-anchor="end" fill="{theme["muted"]}">As of {today}</text>
</g>
</svg>
'''


def main():
    data = github()
    calendar = data["user"]["contributionsCollection"]["contributionCalendar"]
    weeks = []
    active_days = 0
    for week in calendar["weeks"]:
        counts = [day["contributionCount"] for day in week["contributionDays"]]
        weeks.append(sum(counts))
        active_days += sum(1 for count in counts if count)
    assert sum(weeks) == calendar["totalContributions"], "weekly bars do not add up to the total"

    releases = 0
    downloads = 0
    for package in PACKAGES:
        releases += len(fetch(f"https://pypi.org/pypi/{package}/json")["releases"])
        days = fetch(f"https://pypistats.org/api/packages/{package}/overall?mirrors=false")["data"]
        assert days, f"no download data for {package}"
        downloads += sum(day["downloads"] for day in days)

    tiles = [
        (calendar["totalContributions"], "contributions, past year"),
        (data["search"]["issueCount"], "public PRs merged"),
        (releases, "PyPI releases"),
        (downloads, "downloads, 180 days"),
    ]
    now = datetime.now(timezone.utc)
    today = f"{now.day} {now:%b %Y}"
    for name, theme in THEMES.items():
        with open(f"assets/stats-{name}.svg", "w", encoding="utf-8") as file:
            file.write(card(theme, tiles, weeks, active_days, today))
    print(tiles, active_days, today)


main()
