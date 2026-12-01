"""Refresh development graphics using real, account-linked GitHub commits."""
import datetime as dt
import html
import json
import os
import re
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlencode

USER = "Ursulazzaro"
PROJECTS = [["postgrados_frlp","Posgrados UTN FRLP"],["portfolio-Lazzaro-Ursula","Personal Portfolio"],["Proyecto-los-ciruelos","Los Ciruelos"]]
LIGHT_COLORS = {"#20152c":"#f3eefb","#684088":"#cdbbe9","#e7d8ff":"#30263e","#ffb3ff":"#833c85","#bca5de":"#665675","#292032":"#e5dff0","#4a3698":"#c9b6ef","#7142b2":"#a788dc","#b366ff":"#7742bd","#ff61d8":"#a3268a","#5f7cff":"#345acb","#a58aff":"#9473cc"}
COLORS = ["#b366ff", "#ff61d8", "#5f7cff"]
ASSETS = Path("assets")
ASSETS.mkdir(exist_ok=True)
TOKEN = os.environ["GITHUB_TOKEN"]

def api(url):
    headers = {"Authorization": "Bearer " + TOKEN,
               "Accept": "application/vnd.github+json",
               "User-Agent": "profile-graphics"}
    with urlopen(Request(url, headers=headers), timeout=30) as response:
        return json.load(response)

def commits(repo):
    result = {}
    page = 1
    while True:
        query = urlencode({"author": USER, "per_page": 100, "page": page})
        batch = api(f"https://api.github.com/repos/{USER}/{repo}/commits?{query}")
        if not isinstance(batch, list):
            raise RuntimeError("Unexpected GitHub commits response")
        for item in batch:
            if (item.get("author") or {}).get("login", "").lower() == USER.lower():
                result[item["sha"]] = item["commit"]["author"]["date"]
        if len(batch) < 100:
            return result
        page += 1

def tx(x, y, value, size=16, fill="#e7d8ff", extra=""):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" {extra}>{html.escape(str(value))}</text>'

CENTER = 'text-anchor="middle"'
BOLD = CENTER + ' font-weight="700"'

def svg(w, h, title, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img">'
            f'<title>{html.escape(title)}</title><rect x="1" y="1" width="{w-2}" height="{h-2}" rx="16" fill="#20152c" stroke="#684088"/>'
            f'<g font-family="Arial,Helvetica,sans-serif">{body}</g></svg>')

def write(name, body):
    (ASSETS / name).write_text(body + "\n", encoding="utf-8")
    light = re.sub(r"#[0-9a-fA-F]{6}", lambda m: LIGHT_COLORS.get(m.group(0).lower(), m.group(0)), body)
    (ASSETS / name.replace(".svg", "-light.svg")).write_text(light + "\n", encoding="utf-8")

today = dt.datetime.now(dt.timezone.utc).date()
groups = [(label, commits(repo)) for repo, label in PROJECTS]
# Preserve the previous verified graphics on unexpected empty results.
if any(not items for _, items in groups):
    raise RuntimeError("A selected project returned no account-linked commits; verify API visibility before replacing graphics.")
unique = {sha: date for _, items in groups for sha, date in items.items()}
month_index = today.year * 12 + today.month - 1
month_keys = [f"{i//12:04d}-{i%12+1:02d}" for i in range(month_index-11, month_index+1)]
counts = [sum(date.startswith(month) for date in unique.values()) for month in month_keys]

s = tx(480,34,"SELECTED PROJECTS · DEVELOPMENT OVERVIEW",15,"#ffb3ff",BOLD+' letter-spacing="1.5"')
for x, value, label, color in [
    (160,len(unique),"Account-linked commits","#b366ff"),
    (480,len(groups),"Project repositories","#ff61d8"),
    (800,sum(n>0 for n in counts),"Active months (last 12)","#5f7cff")
]:
    s += tx(x,87,value,42,color,BOLD) + tx(x,111,label,15,"#e7d8ff",CENTER)
s += '<path d="M30 132H930" stroke="#684088"/>'
s += tx(30,157,"COMMITS BY REPOSITORY",13,"#ffb3ff",'font-weight="700"')
max_count = max(1, *(len(items) for _, items in groups))
for i,(label,items) in enumerate(groups):
    y = 179+i*36
    s += tx(30,y+14,label,15)
    s += f'<rect x="285" y="{y}" width="570" height="16" rx="8" fill="#292032"/><rect x="285" y="{y}" width="{570*len(items)/max_count:.2f}" height="16" rx="8" fill="{COLORS[i]}"/>'
    s += tx(920,y+14,len(items),15,"#e7d8ff",'text-anchor="end" font-weight="700"')
s += tx(480,306,f"Default branches · All available history · Profile repository excluded · Updated {today.isoformat()} UTC",12,"#bca5de",CENTER)
stats = svg(960,323,"Development overview: account-linked commits in selected projects",s)

# Draw a snake over actual dated commits from the same public project history.
# This is a project commit calendar, not the GitHub-wide contribution calendar.
start = today - dt.timedelta(days=363)
start -= dt.timedelta(days=(start.weekday()+1)%7)
by_day = {}
for date in unique.values():
    day = date[:10]
    by_day[day] = by_day.get(day, 0) + 1
days = (today-start).days+1
weeks = (days+6)//7
total = sum(n for day,n in by_day.items() if start.isoformat() <= day <= today.isoformat())
if not total:
    raise RuntimeError("No recent project commits returned; verify before replacing the calendar.")
w = max(960,48+weeks*16+32)
colors = ["#292032","#4a3698","#7142b2","#b366ff","#ff61d8"]
chart = tx(w/2,30,f"PROJECT COMMIT CALENDAR · {total} COMMITS",15,"#ffb3ff",BOLD)
for i in range(days):
    day = (start+dt.timedelta(days=i)).isoformat()
    n = by_day.get(day,0)
    level = 0 if n==0 else 1 if n==1 else 2 if n<=3 else 3 if n<=6 else 4
    x,y = 48+(i//7)*16,49+(i%7)*16
    chart += f'<rect x="{x}" y="{y}" width="13" height="13" rx="3" fill="{colors[level]}"><title>{day}: {n} account-linked commits</title></rect>'
points = []
for row in range(7):
    cols = range(weeks-1,-1,-1) if row%2 else range(weeks)
    for col in cols:
        points.append(f"{54.5+col*16},{55.5+row*16}")
path = "M" + " L".join(points)
length = (len(points)-1)*16
chart += f'<path d="{path}" fill="none" stroke="#ffb3ff" stroke-width="9" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="48 {length+48}" stroke-dashoffset="0"><animate attributeName="stroke-dashoffset" from="48" to="-{length}" dur="35s" repeatCount="indefinite"/></path>'
chart += tx(w/2,179,f"Selected public projects · {start.isoformat()} to {today.isoformat()} UTC",12,"#bca5de",CENTER)
activity = svg(w,196,"Animated snake on verified public project commit activity",chart)
write("repository-overview.svg",stats)
write("contributions.svg",activity)
print("Updated project statistics and contribution snake:",len(unique),"unique commits")
