import html
import os
import textwrap
from datetime import datetime, timezone
from pathlib import Path

import requests

USERNAME = os.getenv("GITHUB_REPOSITORY_OWNER", "NeoASJ")
TOKEN = os.getenv("GITHUB_TOKEN", "")
OUTPUT = Path("assets/profile-telemetry.svg")

HEADERS = {
    "Accept": "application/vnd.github+json",
    **({"Authorization": f"Bearer {TOKEN}"} if TOKEN else {}),
}


def get_json(url, **kwargs):
    response = requests.get(url, headers=HEADERS, timeout=25, **kwargs)
    response.raise_for_status()
    return response.json()


def fetch_data():
    user = get_json(f"https://api.github.com/users/{USERNAME}")
    repos = []
    page = 1

    while True:
        batch = get_json(
            f"https://api.github.com/users/{USERNAME}/repos",
            params={"per_page": 100, "page": page, "type": "owner"},
        )
        repos.extend(batch)
        if len(batch) < 100:
            break
        page += 1

    repos = [r for r in repos if not r["fork"]]
    repos.sort(
        key=lambda r: (
            r["stargazers_count"],
            r["forks_count"],
            r.get("pushed_at") or "",
        ),
        reverse=True,
    )

    languages = {}
    for repo in repos[:15]:
        for lang, count in get_json(repo["languages_url"]).items():
            languages[lang] = languages.get(lang, 0) + count

    total = sum(languages.values()) or 1
    top = [
        (lang, count * 100 / total)
        for lang, count in sorted(
            languages.items(), key=lambda item: item[1], reverse=True
        )[:4]
    ]

    return {
        "name": user.get("name") or USERNAME,
        "location": user.get("location") or "",
        "joined": user["created_at"][:4],
        "followers": user["followers"],
        "following": user["following"],
        "repos": len(repos),
        "stars": sum(r["stargazers_count"] for r in repos),
        "forks": sum(r["forks_count"] for r in repos),
        "languages": top,
        "featured": repos[:3],
    }


def esc(value):
    return html.escape(str(value), quote=True)


def short(value):
    return f"{value / 1000:.1f}k" if value >= 1000 else str(value)


def cutbox(x, y, w, h, cut=10):
    return (
        f"{x+cut},{y} {x+w-cut},{y} {x+w},{y+cut} "
        f"{x+w},{y+h-cut} {x+w-cut},{y+h} {x+cut},{y+h} "
        f"{x},{y+h-cut} {x},{y+cut}"
    )


def label(x, y, value, size=12, color="#cbd5e1", weight=400, extra=""):
    return (
        f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" '
        f'font-weight="{weight}" {extra}>{esc(value)}</text>'
    )


def callout(x, y, w, title, lines, arrow):
    h = 24 + 15 * len(lines)
    parts = [
        f'<path d="{arrow}" fill="none" stroke="#8ba8bc" '
        'stroke-width="1.3" marker-end="url(#arrow)"/>',
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" '
        'fill="#172735" stroke="#527084"/>',
        label(x + 10, y + 17, title, 11, "#e2e8f0", 700),
    ]
    for i, line in enumerate(lines):
        parts.append(label(x + 10, y + 32 + i * 15, line, 10, "#b5c8d7"))
    return "".join(parts)


def generate_svg(d):
    # Reference layout: 1200 x 800, dark technical HUD.
    parts = ['''<svg xmlns="http://www.w3.org/2000/svg"
      width="1200" height="800" viewBox="0 0 1200 800"
      font-family="Arial, Helvetica, sans-serif">
      <defs>
        <linearGradient id="bg" x2="1" y2="1">
          <stop stop-color="#101d27"/><stop offset=".55" stop-color="#050d14"/>
          <stop offset="1" stop-color="#101c26"/>
        </linearGradient>
        <linearGradient id="panel" x2="0" y2="1">
          <stop stop-color="#20313f"/><stop offset="1" stop-color="#0a141d"/>
        </linearGradient>
        <linearGradient id="purple"><stop stop-color="#7336bd"/>
          <stop offset="1" stop-color="#d18bff"/></linearGradient>
        <linearGradient id="cyan"><stop stop-color="#087caa"/>
          <stop offset="1" stop-color="#8beaff"/></linearGradient>
        <linearGradient id="orange"><stop stop-color="#a64b18"/>
          <stop offset="1" stop-color="#ffc369"/></linearGradient>
        <linearGradient id="green"><stop stop-color="#087a51"/>
          <stop offset="1" stop-color="#54efac"/></linearGradient>
        <filter id="glow" x="-30%" y="-60%" width="160%" height="220%">
          <feGaussianBlur stdDeviation="3" result="b"/>
          <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
        </filter>
        <pattern id="grid" width="16" height="16" patternUnits="userSpaceOnUse">
          <path d="M16 0H0V16" fill="none" stroke="#8ab4cc" opacity=".09"/>
        </pattern>
        <marker id="arrow" markerWidth="7" markerHeight="7" refX="6" refY="3"
          orient="auto"><path d="M0 0L6 3L0 6Z" fill="#8ba8bc"/></marker>
      </defs>
      <rect width="1200" height="800" fill="url(#bg)"/>
      <rect x="16" y="16" width="1168" height="768" rx="18"
        fill="none" stroke="#486071" stroke-width="2"/>
      <path d="M16 65V28L28 16H70 M1130 16H1172L1184 28V65
        M16 735V772L28 784H70 M1130 784H1172L1184 772V735"
        fill="none" stroke="#7792a5" stroke-width="3"/>
      <path d="M338 0H862L839 51H361Z" fill="#203342" stroke="#486071"/>
      <path d="M40 174H1160 M40 560H1160" stroke="#344958"/>
    ''']

    parts.append(label(600, 22, "BUILD BLUEPRINT // GITHUB ACTIONS TELEMETRY ENGINE",
                       15, "#f1f5f9", 700, 'text-anchor="middle"'))
    parts.append(label(600, 41, f"Step-by-Step Implementation Map for @{USERNAME}",
                       12, "#b9cbd8", 400, 'text-anchor="middle"'))

    # Circular emblem and profile header.
    initials = "".join(word[0] for word in d["name"].split() if word)[:3].upper()
    for radius, color, width, dash in [
        (52, "#344b61", 2, "5 5"),
        (44, "#a76aff", 4, "100 14"),
        (36, "#55d9ff", 2, "65 12"),
    ]:
        parts.append(
            f'<circle cx="100" cy="103" r="{radius}" fill="none" '
            f'stroke="{color}" stroke-width="{width}" stroke-dasharray="{dash}"/>'
        )
    parts.append(label(100, 113, initials, 27, "#f1e9ff", 800, 'text-anchor="middle"'))
    parts.append(label(170, 88, d["name"].upper(), 32, "#f1f8ff", 800))
    parts.append(label(170, 116, f"@{USERNAME}", 18, "#aabed0", 500))
    parts.append(label(170, 142, d["location"].upper(), 12, "#aabed0", 600))
    parts.append(
        '<rect x="895" y="59" width="260" height="34" rx="10" '
        'fill="#112333" stroke="#4a819f"/>'
    )
    parts.append(label(1025, 81, f'{d["followers"]} FOLLOWERS // {d["following"]} FOLLOWING',
                       12, "#e2e8f0", 700, 'text-anchor="middle"'))
    parts.append(label(1154, 115, f'MEMBER SINCE {d["joined"]}', 12,
                       "#aabed0", 500, 'text-anchor="end"'))
    parts.append('<rect x="1054" y="130" width="102" height="24" rx="5" fill="#10352e" stroke="#268e6e"/>')
    parts.append(label(1105, 146, "● SYNCED", 11, "#60e5b3", 700, 'text-anchor="middle"'))

    # Six stat cards, matching the reference's color order.
    stats = [
        ("OWN REPOS", d["repos"], "purple", "#bb82f4", "PUBLIC PROJECTS"),
        ("FOLLOWERS", d["followers"], "green", "#48d99c", "NETWORK"),
        ("FOLLOWING", d["following"], "cyan", "#57d9ff", "CONNECTIONS"),
        ("TOTAL STARS", d["stars"], "orange", "#f5b850", "REPOSITORY STARS"),
        ("LANGUAGES", len(d["languages"]), "purple", "#bb82f4", "TOP STACK"),
        ("FORKS", d["forks"], "green", "#48d99c", "REPOSITORY FORKS"),
    ]
    for i, (title, value, grad, accent, sub) in enumerate(stats):
        x = 46 + i * 188
        parts.append(f'<polygon points="{cutbox(x, 191, 174, 94)}" fill="#101b28" stroke="{accent}" stroke-width="2"/>')
        parts.append(f'<polygon points="{cutbox(x+4, 195, 166, 86, 7)}" fill="url(#grid)" stroke="{accent}" opacity=".35"/>')
        parts.append(label(x+14, 215, ["▥", "★", "◇", "✧", "⑂", "⑂"][i], 19, accent, 700))
        parts.append(label(x+87, 236, short(value), 32, accent, 800, 'text-anchor="middle"'))
        parts.append(label(x+87, 255, title, 12, "#e2e8f0", 700, 'text-anchor="middle"'))
        parts.append(f'<path d="M{x+10} 264H{x+164}" stroke="{accent}" opacity=".5"/>')
        parts.append(label(x+87, 278, sub, 9, accent, 600, 'text-anchor="middle"'))

    # Decorative heatmap: deterministic, not real contribution history.
    parts.append(label(48, 320, "CONTRIBUTION MATRIX // 18-WEEK VISUAL", 14, "#d6e3ec", 700))
    shades = ["#1a3037", "#07543c", "#087b4d", "#12b765", "#54ef8b"]
    seed = d["stars"] * 17 + d["repos"] * 131 + d["followers"] * 7
    for c in range(18):
        parts.append(label(83+c*26, 345, f"{c+1:02}", 10, "#8ba3b3", 400, 'text-anchor="middle"'))
    for r, day in enumerate(["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]):
        parts.append(label(60, 371+r*26, day, 10, "#9aafbf", 400, 'text-anchor="end"'))
        for c in range(18):
            seed = (1664525 * seed + 1013904223) & 0xffffffff
            color = shades[(seed >> 29) % 5]
            parts.append(f'<rect x="{71+c*26}" y="{354+r*26}" width="21" height="21" rx="3" fill="{color}" stroke="#335348"/>')

    # Language bars.
    parts.append(label(620, 320, "TOP LANGUAGES USED // CORE STACK", 14, "#d6e3ec", 700))
    gradients = ["purple", "orange", "cyan", "cyan"]
    for i, (lang, pct) in enumerate(d["languages"]):
        y = 351 + i * 53
        parts.append(label(620, y, "◆  " + lang.upper(), 15, "#e2e8f0", 700))
        parts.append(label(1156, y, f"{pct:.1f}%", 14, "#c6d6e3", 600, 'text-anchor="end"'))
        parts.append(f'<rect x="620" y="{y+10}" width="536" height="11" rx="5.5" fill="#1b2b37" stroke="#425363"/>')
        if pct > 0:
            parts.append(f'<rect x="620" y="{y+10}" width="{536*pct/100:.2f}" height="11" rx="5.5" fill="url(#{gradients[i]})" filter="url(#glow)"/>')

    # Featured repositories.
    parts.append(label(48, 593, "FEATURED REPOSITORIES // OPEN-SOURCE ARTIFACTS", 14, "#d6e3ec", 700))
    for i, repo in enumerate(d["featured"]):
        x = 46 + i * 374
        parts.append(f'<polygon points="{cutbox(x, 610, 358, 135, 12)}" fill="url(#panel)" stroke="#62d5f4" stroke-width="2"/>')
        parts.append(f'<path d="M{x+12} 614H{x+225}L{x+207} 641H{x+12}Z" fill="#243d4e" stroke="#426779"/>')
        parts.append(label(x+18, 635, "◆  " + repo["name"], 16, "#f1f5f9", 700))
        desc = repo.get("description") or "Open-source project"
        lines = textwrap.wrap(desc[:100], width=43)[:2]
        for j, line in enumerate(lines):
            parts.append(label(x+18, 666+j*16, line, 12, "#c2d2df"))
        parts.append(label(x+18, 721, repo.get("language") or "Code", 12, "#c4a0ff", 700))
        parts.append(label(x+135, 721, f'★ {repo["stargazers_count"]}   ⑂ {repo["forks_count"]}', 12, "#d3e1ed"))
        parts.append(f'<path d="M{x+10} 625V618L{x+20} 612 M{x+338} 742L{x+350} 730V718" fill="none" stroke="#8eeaff" stroke-width="3"/>')

    # Blueprint annotations, placed in the gaps rather than over data.
    parts.append(callout(650, 123, 224, "1. REPO & AUTH",
                         ["GitHub API + optional token"], "M650 146H620L590 184"))
    parts.append(callout(953, 291, 205, "2. API INGESTION",
                         ["Fetch repos and languages"], "M953 309H925L903 326"))
    parts.append(callout(615, 549, 210, "3. SVG RENDERING",
                         ["Draw cards, bars and matrix"], "M615 568H590L568 541"))
    parts.append(callout(696, 750, 218, "4. ACTIONS WORKFLOW",
                         ["Write profile-telemetry.svg"], "M696 770H670L646 746"))
    parts.append(callout(904, 549, 252, "5. PROFILE EMBED",
                         ["Use existing README image path"], "M904 568H880L852 603"))

    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    parts.append(label(46, 771, f"LAST SYNC // {stamp}", 10, "#7890a1"))
    parts.append("</svg>")
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text("".join(parts), encoding="utf-8")
    print(f"Generated {OUTPUT}")


if __name__ == "__main__":
    generate_svg(fetch_data())
