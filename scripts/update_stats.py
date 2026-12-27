import html
import os
import textwrap
from datetime import datetime, timezone

import requests

USERNAME = os.environ.get("GITHUB_REPOSITORY_OWNER", "NeoASJ")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
HEADERS = {
    "Accept": "application/vnd.github+json",
    **({"Authorization": f"Bearer {TOKEN}"} if TOKEN else {}),
}
OUTPUT = "assets/profile-telemetry.svg"


def fetch_github_data():
    response = requests.get(
        f"https://api.github.com/users/{USERNAME}",
        headers=HEADERS,
        timeout=20,
    )
    response.raise_for_status()
    user = response.json()

    repos = []
    page = 1
    while True:
        response = requests.get(
            f"https://api.github.com/users/{USERNAME}/repos",
            headers=HEADERS,
            params={"per_page": 100, "page": page, "type": "owner"},
            timeout=20,
        )
        response.raise_for_status()
        batch = response.json()
        if not batch:
            break
        repos.extend(batch)
        page += 1

    own_repos = [repo for repo in repos if not repo.get("fork")]
    ranked = sorted(
        own_repos,
        key=lambda repo: (
            repo.get("stargazers_count", 0),
            repo.get("forks_count", 0),
            repo.get("pushed_at") or "",
        ),
        reverse=True,
    )

    lang_bytes = {}
    for repo in ranked[:15]:
        url = repo.get("languages_url")
        if not url:
            continue
        response = requests.get(url, headers=HEADERS, timeout=20)
        response.raise_for_status()
        for lang, count in response.json().items():
            lang_bytes[lang] = lang_bytes.get(lang, 0) + count

    total = sum(lang_bytes.values()) or 1
    languages = [
        (lang, count / total * 100, count)
        for lang, count in sorted(
            lang_bytes.items(), key=lambda item: item[1], reverse=True
        )[:5]
    ]

    stars = sum(repo.get("stargazers_count", 0) for repo in own_repos)
    forks = sum(repo.get("forks_count", 0) for repo in own_repos)
    followers = user.get("followers", 0)

    # Decorative matrix, not actual daily GitHub contributions.
    seed = (len(own_repos) * 131 + stars * 17 + followers * 7) & 0xFFFFFFFF
    matrix = []
    for _ in range(7):
        row = []
        for _ in range(18):
            seed = (1664525 * seed + 1013904223) & 0xFFFFFFFF
            row.append((seed >> 29) % 5)
        matrix.append(row)

    return {
        "name": (user.get("name") or "Anush S Jathan").upper(),
        "location": (user.get("location") or "MANIPAL, UDUPI [ IN ]").upper(),
        "followers": followers,
        "following": user.get("following", 0),
        "repos": len(own_repos),
        "stars": stars,
        "forks": forks,
        "languages": languages,
        "featured": ranked[:3],
        "matrix": matrix,
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
    }


def esc(value):
    return html.escape(str(value), quote=True)


def hud_box(x, y, w, h, stroke, fill="#0b1320"):
    c = 12
    points = (
        f"{x+c},{y} {x+w-c},{y} {x+w},{y+c} "
        f"{x+w},{y+h-c} {x+w-c},{y+h} {x+c},{y+h} "
        f"{x},{y+h-c} {x},{y+c}"
    )
    return (
        f'<polygon points="{points}" fill="{fill}" '
        f'stroke="{stroke}" stroke-width="1.8"/>'
    )


def generate_svg(data):
    heat_fills = ["#172a32", "#064e3b", "#047857", "#10b981", "#6ee7b7"]
    matrix_svg = []
    days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    for c in range(18):
        matrix_svg.append(
            f'<text x="{85+c*23}" y="322" text-anchor="middle" '
            f'fill="#64748b" font-size="10">{c+1:02d}</text>'
        )
    for r, day in enumerate(days):
        y = 338 + r * 23
        matrix_svg.append(
            f'<text x="66" y="{y+13}" text-anchor="end" '
            f'fill="#94a3b8" font-size="10">{day}</text>'
        )
        for c in range(18):
            level = data["matrix"][r][c]
            x = 76 + c * 23
            stroke = ' stroke="#a7f3d0" stroke-width="1"' if level == 4 else ""
            matrix_svg.append(
                f'<rect x="{x}" y="{y}" width="18" height="18" '
                f'rx="3" fill="{heat_fills[level]}"{stroke}/>'
            )

    lang_svg = []
    for i, (lang, pct, count) in enumerate(data["languages"]):
        y = 334 + i * 43
        width = min(340, pct * 3.4)
        lang_svg.append(
            f'<text x="536" y="{y}" fill="#e2e8f0" font-size="13" '
            f'font-weight="700">{esc(lang.upper())}</text>'
            f'<text x="895" y="{y}" text-anchor="end" '
            f'fill="#cbd5e1" font-size="12">{pct:.1f}%</text>'
            f'<text x="956" y="{y}" text-anchor="end" '
            f'fill="#94a3b8" font-size="12">{count/1024:.1f}k</text>'
            f'<rect x="536" y="{y+9}" width="340" height="9" '
            f'rx="4.5" fill="#1e293b"/>'
            f'<rect x="536" y="{y+9}" width="{width:.1f}" height="9" '
            f'rx="4.5" fill="url(#barGrad{i % 3})"/>'
        )

    cards = [
        ("OWN REPOS", data["repos"], "PUBLIC OWNER", "#a855f7"),
        ("TOTAL STARS", data["stars"], "REPOSITORY STARS", "#f59e0b"),
        ("TOTAL FORKS", data["forks"], "REPOSITORY FORKS", "#06b6d4"),
        ("FOLLOWERS", data["followers"], "NETWORK", "#10b981"),
    ]
    stat_svg = []
    for i, (label, value, sub, accent) in enumerate(cards):
        x = 44 + i * 232
        stat_svg.append(
            hud_box(x, 166, 216, 102, accent, "#0a121f")
            + f'<text x="{x+18}" y="196" fill="#94a3b8" font-size="11">{label}</text>'
            + f'<text x="{x+18}" y="236" fill="#f8fafc" font-size="34" font-weight="800">{value}</text>'
            + f'<text x="{x+18}" y="257" fill="{accent}" font-size="10.5">{sub}</text>'
            + f'<path d="M {x+164} 180 h 30 l 8 8" fill="none" stroke="{accent}" stroke-width="2"/>'
        )

    repo_svg = []
    for i, repo in enumerate(data["featured"]):
        x = 44 + i * 314
        name = esc(repo.get("name") or "Repository")
        lang = esc(repo.get("language") or "Code")
        desc = repo.get("description") or "Open-source project"
        lines = textwrap.wrap(desc[:100], width=39)[:2]
        desc_svg = "".join(
            f'<text x="{x+18}" y="{672+j*16}" fill="#94a3b8" '
            f'font-size="11.5">{esc(line)}</text>'
            for j, line in enumerate(lines)
        )
        repo_svg.append(
            hud_box(x, 616, 296, 126, "#0ea5e9", "#09111d")
            + f'<text x="{x+18}" y="646" fill="#38bdf8" font-size="15" font-weight="700">{name}</text>'
            + desc_svg
            + f'<rect x="{x+18}" y="704" width="92" height="22" rx="5" fill="#1e1b4b" stroke="#7c3aed"/>'
            + f'<text x="{x+64}" y="719" text-anchor="middle" fill="#e9d5ff" font-size="11">{lang}</text>'
            + f'<text x="{x+278}" y="719" text-anchor="end" fill="#cbd5e1" font-size="12">'
            + f'★ {repo.get("stargazers_count", 0)} · Forks {repo.get("forks_count", 0)}</text>'
        )

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="790"
      viewBox="0 0 1000 790" font-family="Arial, Helvetica, sans-serif">
      <defs>
        <linearGradient id="bg" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stop-color="#05080f"/>
          <stop offset="55%" stop-color="#09111e"/>
          <stop offset="100%" stop-color="#060b14"/>
        </linearGradient>
        <linearGradient id="barGrad0">
          <stop stop-color="#7c3aed"/><stop offset="100%" stop-color="#22d3ee"/>
        </linearGradient>
        <linearGradient id="barGrad1">
          <stop stop-color="#ea580c"/><stop offset="100%" stop-color="#facc15"/>
        </linearGradient>
        <linearGradient id="barGrad2">
          <stop stop-color="#0284c7"/><stop offset="100%" stop-color="#34d399"/>
        </linearGradient>
      </defs>
      <rect x="6" y="6" width="988" height="778" rx="18" fill="url(#bg)" stroke="#334155" stroke-width="2"/>
      <path d="M 30 6 H 970 M 6 45 V 20 L 20 6 M 980 784 L 994 770 V 740"
        stroke="#22d3ee" stroke-width="2" fill="none"/>
      <text x="28" y="32" fill="#94a3b8" font-size="11">SYS_OP // TELEMETRY.HUD</text>
      <text x="972" y="32" text-anchor="end" fill="#94a3b8" font-size="11">GITHUB ACTIONS ENGINE</text>

      <circle cx="88" cy="96" r="44" fill="#0f172a" stroke="#a855f7" stroke-width="3"/>
      <circle cx="88" cy="96" r="37" fill="none" stroke="#22d3ee" stroke-width="1.5" stroke-dasharray="6 4"/>
      <text x="88" y="105" text-anchor="middle" fill="#f8fafc" font-size="24" font-weight="800">ASJ</text>
      <text x="150" y="82" fill="#f8fafc" font-size="30" font-weight="800">{esc(data["name"])}</text>
      <text x="150" y="109" fill="#22d3ee" font-size="13">@{esc(USERNAME)} // AI &amp; DATA SYSTEMS</text>
      <text x="150" y="132" fill="#94a3b8" font-size="12">{esc(data["location"])}</text>
      <rect x="706" y="54" width="250" height="34" rx="17" fill="#0f172a" stroke="#334155"/>
      <text x="831" y="76" text-anchor="middle" fill="#e2e8f0" font-size="12" font-weight="700">{data["followers"]} FOLLOWERS · {data["following"]} FOLLOWING</text>
      <rect x="782" y="98" width="174" height="26" rx="6" fill="#052e16" stroke="#10b981"/>
      <text x="869" y="115" text-anchor="middle" fill="#34d399" font-size="11">● PROFILE SYNCED</text>

      {''.join(stat_svg)}
      <rect x="44" y="290" width="452" height="284" rx="12" fill="#080e18" stroke="#334155"/>
      <text x="64" y="308" fill="#cbd5e1" font-size="12" font-weight="700">CONTRIBUTION MATRIX // DECORATIVE</text>
      {''.join(matrix_svg)}
      <rect x="514" y="290" width="442" height="284" rx="12" fill="#080e18" stroke="#334155"/>
      <text x="536" y="310" fill="#cbd5e1" font-size="12" font-weight="700">TOP LANGUAGES // CORE STACK</text>
      {''.join(lang_svg)}
      <text x="44" y="602" fill="#cbd5e1" font-size="12" font-weight="700">FEATURED REPOSITORIES // CORE ARTIFACTS</text>
      {''.join(repo_svg)}
      <text x="44" y="768" fill="#94a3b8" font-size="11">LAST SYNC: {esc(data["updated"])}</text>
    </svg>"""

    os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)
    with open(OUTPUT, "w", encoding="utf-8") as file:
        file.write(svg)
    print(f"Generated {OUTPUT}")


if __name__ == "__main__":
    generate_svg(fetch_github_data())
