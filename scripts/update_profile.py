"""Generate profile graphics using GitHub's API and the standard library."""
import datetime as dt
import html
import json
import os
import re
from pathlib import Path
from urllib.request import Request, urlopen

USER = "Ursulazzaro"
TOKEN = os.environ["GITHUB_TOKEN"]
ASSETS = Path("assets")
ASSETS.mkdir(exist_ok=True)
COLORS = ["#292032", "#4a3698", "#7142b2", "#b366ff", "#ff61d8"]

def api(url, payload=None):
    headers = {"Authorization": "Bearer " + TOKEN, "Accept": "application/vnd.github+json",
               "User-Agent": "profile-graphics"}
    data = json.dumps(payload).encode() if payload else None
    if data:
        headers["Content-Type"] = "application/json"
    with urlopen(Request(url, data=data, headers=headers), timeout=30) as response:
        return json.load(response)

def esc(text):
    return html.escape(str(text))

LIGHT_COLORS = {"#20152c":"#f3eefb","#684088":"#cdbbe9","#e7d8ff":"#30263e","#ffb3ff":"#833c85","#bca5de":"#665675","#292032":"#e5dff0","#4a3698":"#c9b6ef","#7142b2":"#a788dc","#b366ff":"#7742bd","#ff61d8":"#a3268a","#5f7cff":"#345acb","#a58aff":"#9473cc"}

def write(name, body):
    (ASSETS / name).write_text(body + "\n", encoding="utf-8")
    light = re.sub(r"#[0-9a-fA-F]{6}", lambda match: LIGHT_COLORS.get(match.group(0).lower(), match.group(0)), body)
    light_name = name.replace(".svg", "-light.svg")
    (ASSETS / light_name).write_text(light + "\n", encoding="utf-8")

def text(x, y, value, size=16, fill="#e7d8ff", extra=""):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" {extra}>{esc(value)}</text>'

def svg_start(w, h, title):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img">'
            f'<title>{esc(title)}</title><rect x="1" y="1" width="{w-2}" height="{h-2}" rx="16" fill="#20152c" stroke="#684088"/>'
            '<g font-family="Arial,Helvetica,sans-serif">')

repos = []
page = 1
while True:
    batch = api(f"https://api.github.com/users/{USER}/repos?type=owner&per_page=100&page={page}")
    repos.extend(r for r in batch if not r["private"] and r["name"].lower() != USER.lower())
    if len(batch) < 100:
        break
    page += 1

today = dt.datetime.now(dt.timezone.utc).date().isoformat()
stars = sum(r["stargazers_count"] for r in repos)
languages = {}
for r in repos:
    lang = r.get("language")
    if lang:
        languages[lang] = languages.get(lang, 0) + 1

s = svg_start(960, 240, "Public repository statistics")
s += text(480, 30, "GITHUB REPOSITORY OVERVIEW", 15, "#ffb3ff", 'text-anchor="middle" font-weight="700" letter-spacing="2"')
for x, number, label, color in [(160,len(repos),"Public projects","#b366ff"),(480,stars,"Stars received","#ff61d8"),(800,len(languages),"Primary languages","#5f7cff")]:
    s += text(x, 85, number, 42, color, 'text-anchor="middle" font-weight="700"')
    s += text(x, 110, label, 15, extra='text-anchor="middle"')
s += '<path d="M24 129H936" stroke="#684088"/>'
s += text(480, 155, "PRIMARY LANGUAGES BY REPOSITORY COUNT", 13, "#ffb3ff", 'text-anchor="middle" font-weight="700"')
pairs = sorted(languages.items(), key=lambda kv: (-kv[1], kv[0]))[:6]
total = sum(n for _, n in pairs)
if total:
    x = 40
    for i, (lang, count) in enumerate(pairs):
        width = 880 * count / total
        color = ["#5f7cff","#b366ff","#ff61d8","#a58aff","#ffb3ff","#7142b2"][i]
        s += f'<rect x="{x:.2f}" y="166" width="{width:.2f}" height="12" fill="{color}"/>'
        x += width
    s += text(480, 199, "  ·  ".join(f"{l}: {n}" for l,n in pairs), 14, extra='text-anchor="middle"')
s += text(480, 224, f"Updated {today} UTC · Includes public forks · Excludes profile repository", 12, "#bca5de", 'text-anchor="middle"')
write("repository-overview.svg", s + "</g></svg>")

query = """query($login:String!){user(login:$login){contributionsCollection{contributionCalendar{totalContributions weeks{contributionDays{date contributionCount contributionLevel weekday}}}}}}"""
result = api("https://api.github.com/graphql", {"query":query,"variables":{"login":USER}})
if result.get("errors"):
    raise RuntimeError("GitHub GraphQL contribution query failed: " + str(result["errors"]))
calendar = result["data"]["user"]["contributionsCollection"]["contributionCalendar"]
weeks = calendar["weeks"]
levels = {"NONE":0,"FIRST_QUARTILE":1,"SECOND_QUARTILE":2,"THIRD_QUARTILE":3,"FOURTH_QUARTILE":4}
step, cell, x0, y0 = 16, 13, 48, 48
w, h = max(960, x0 + len(weeks)*step + 25), 194
s = svg_start(w,h,"Animated snake on GitHub contribution calendar")
s += text(w/2,29,"CONTRIBUTION ACTIVITY · " + str(calendar["totalContributions"]) + " VISIBLE CONTRIBUTIONS",15,"#ffb3ff",'text-anchor="middle" font-weight="700"')
for i,week in enumerate(weeks):
    for day in week["contributionDays"]:
        x, y = x0+i*step, y0+day["weekday"]*step
        color = COLORS[levels.get(day["contributionLevel"],0)]
        s += f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="3" fill="{color}"><title>{esc(day["date"])}: {day["contributionCount"]} contributions</title></rect>'
# Snake follows a serpentine path along the real calendar. Cells are not fabricated.
points = []
for row in range(7):
    cols = range(len(weeks)) if row%2==0 else range(len(weeks)-1,-1,-1)
    for col in cols:
        points.append(f"{x0+col*step+cell/2},{y0+row*step+cell/2}")
path = "M" + " L".join(points)
length = max(1, (len(points)-1)*step)
s += f'<path d="{path}" fill="none" stroke="#ffb3ff" stroke-width="8" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="48 {length}" stroke-dashoffset="48" opacity=".95"><animate attributeName="stroke-dashoffset" from="48" to="-{length}" dur="28s" repeatCount="indefinite"/></path>'
s += text(w/2,175,f"Past year · GitHub calendar · Updated {today} UTC",12,"#bca5de",'text-anchor="middle"')
write("contributions.svg",s+"</g></svg>")
