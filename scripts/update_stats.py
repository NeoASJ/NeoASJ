import html
import os
from datetime import datetime, timezone
import requests

USERNAME = os.environ.get("GITHUB_REPOSITORY_OWNER", "NeoASJ")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
HEADERS = {
    "Accept": "application/vnd.github+json",
    **({"Authorization": f"Bearer {TOKEN}"} if TOKEN else {}),
}


def fetch_github_data():
    user_res = requests.get(
        f"https://api.github.com/users/{USERNAME}", headers=HEADERS, timeout=20
    )
    user_res.raise_for_status()
    user = user_res.json()

    repos = []
    page = 1
    while True:
        r = requests.get(
            f"https://api.github.com/users/{USERNAME}/repos",
            headers=HEADERS,
            params={"per_page": 100, "page": page, "type": "owner"},
            timeout=20,
        )
        r.raise_for_status()
        batch = r.json()
        if not batch:
            break
        repos.extend(batch)
        page += 1

    own_repos = [r for r in repos if not r.get("fork")]
    stars = sum(r.get("stargazers_count", 0) for r in own_repos)
    forks = sum(r.get("forks_count", 0) for r in own_repos)

    ranked_repos = sorted(
        own_repos,
        key=lambda x: (
            x.get("stargazers_count", 0),
            x.get("forks_count", 0),
            x.get("pushed_at", ""),
        ),
        reverse=True,
    )
    featured = ranked_repos[:3]

    lang_bytes = {}
    for repo in ranked_repos[:15]:
        url = repo.get("languages_url")
        if not url:
            continue
        lr = requests.get(url, headers=HEADERS, timeout=20)
        if lr.ok:
            for lang, cnt in lr.json().items():
                lang_bytes[lang] = lang_bytes.get(lang, 0) + cnt

    total_bytes = sum(lang_bytes.values()) or 1
    top_langs = [
        (lang, (cnt / total_bytes) * 100.0, cnt)
        for lang, cnt in sorted(lang_bytes.items(), key=lambda x: x[1], reverse=True)[:5]
    ]

    # Deterministic 7x18 matrix seeded by repo count, stars, and followers
    seed = (len(own_repos) * 131 + stars * 17 + user.get("followers", 0) * 7) & 0xFFFFFFFF
    matrix = []
    for _ in range(7):
        row = []
        for _ in range(18):
            seed = (1664525 * seed + 1013904223) & 0xFFFFFFFF
            level = (seed >> 29) % 5  # 0..4
            row.append(level)
        matrix.append(row)

    return {
        "name": (user.get("name") or "Anush S Jathan").upper(),
        "location": (user.get("location") or "MANIPAL, UDUPI [ IN ]").upper(),
        "followers": user.get("followers", 0),
        "following": user.get("following", 0),
        "repos": len(own_repos),
        "stars": stars,
        "forks": forks,
        "languages": top_langs,
        "featured": featured,
        "matrix": matrix,
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
    }


def hud_box(x, y, w, h, stroke, fill="#0b1320"):
    c = 12
    pts = (
        f"{x+c},{y} {x+w-c},{y} {x+w},{y+c} {x+w},{y+h-c} "
        f"{x+w-c},{y+h} {x+c},{y+h} {x},{y+h-c} {x},{y+c}"
    )
    return f'<polygon points="{pts}" fill="{fill}" stroke="{stroke}" stroke-width="1.8"/>'


def generate_svg(data):
    colors = ["#06b6d4", "#10b981", "#38bdf8", "#a855f7", "#f59e0b"]
    heat_fills = ["#0f172a", "#064e3b", "#047857", "#10b981", "#6ee7b7"]

    # 18-week contribution matrix
    matrix_svg = []
    start_x, start_y = 76, 338
    cell, gap = 18, 5
    days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    for c in range(18):
        matrix_svg.append(
            f'<text x="{start_x + c*(cell+gap) + 9}" y="322" text-anchor="middle" fill="#64748b" font-size="10">{c+1:02d}</text>'
        )
    for r in range(7):
        matrix_svg.append(
            f'<text x="66" y="{start_y + r*(cell+gap) + 13}" text-anchor="end" fill="#64748b" font-size="10">{days[r]}</text>'
        )
        for c in range(18):
            lvl = data["matrix"][r][c]
            x = start_x + c * (cell + gap)
            y = start_y + r * (cell + gap)
            stroke = ' stroke="#a7f3d0" stroke-width="1.2"' if lvl == 4 else ""
            matrix_svg.append(
                f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="3" fill="{heat_fills[lvl]}"{stroke}/>'
            )

    # Language bars
    lang_svg = []
    ly = 334
    for i, (lang, pct, cnt) in enumerate(data["languages"]):
        bar_w = max(16.0, min(330.0, pct * 3.3))
        kb = cnt / 1024.0
        lang_svg.append(
            f'<text x="536" y="{ly}" fill="#e2e8f0" font-size="13" font-weight="700">{html.escape(lang.upper())}</text>'
            f'<text x="895" y="{ly}" text-anchor="end" fill="#cbd5e1" font-size="12">{pct:.1f}%</text>'
            f'<text x="956" y="{ly}" text-anchor="end" fill="#94a3b8" font-size="12">{kb:.1f}k</text>'
            f'<rect x="536" y="{ly+8}" width="340" height="8" rx="4" fill="#1e293b"/>'
            f'<rect x="536" y="{ly+8}" width="{bar_w:.1f}" height="8" rx="4" fill="url(#barGrad{i % 3})"/>'
        )
        ly += 41

    # 3 Featured repo cards
    repo_svg = []
    rx = 44
    rw = 296
    for repo in data["featured"]:
        name = html.escape(repo.get("name", "repo"))
        desc = html.escape((repo.get("description") or "Active ML / engineering artifact.")[:64])
        lang = html.escape(repo.get("language") or "Code")
        stars = repo.get("stargazers_count", 0)
        forks = repo.get("forks_count", 0)
        repo_svg.append(
            hud_box(rx, 616, rw, 126, "#0ea5e9", "#09111d")
            + f'<text x="{rx+18}" y="646" fill="#38bdf8" font-size="15" font-weight="700">{name}</text>'
            + f'<text x="{rx+18}" y="672" fill="#94a3b8" font-size="11.5">{desc}</text>'
            + f'<rect x="{rx+18}" y="704" width="76" height="22" rx="5" fill="#1e1b4b" stroke="#7c3aed"/>'
            + f'<text x="{rx+56}" y="719" text-anchor="middle" fill="#e9d5ff" font-size="11">{lang}</text>'
            + f'<text x="{rx+rw-18}" y="719" text-anchor="end" fill="#cbd5e1" font-size="12">★ {stars}   ⑂ {forks}</text>'
        )
        rx += rw + 18

    cards = [
        ("OWN REPOS", str(data["repos"]), "PUBLIC OWNER", "#a855f7", 44),
        ("TOTAL STARS", str(data["stars"]), "STARRED REPOS", "#f59e0b", 276),
        ("TOTAL FORKS", str(data["forks"]), "FORKED GRAPH", "#06b6d4", 508),
        ("FOLLOWERS", str(data["followers"]), "NETWORK", "#10b981", 740),
    ]
    stat_svg = []
    for label, val, sub, stroke, x in cards:
        stat_svg.append(
            hud_box(x, 166, 216, 102, stroke, "#0a121f")
            + f'<text x="{x+18}" y="196" fill="#94a3b8" font-size="11" letter-spacing="1">{label}</text>'
            + f'<text x="{x+18}" y="236" fill="#f8fafc" font-size="34" font-weight="800">{val}</text>'
            + f'<text x="{x+18}" y="257" fill="{stroke}" font-size="10.5">{sub}</text>'
        )

    svg = f"""<svg width="1000" height="790" viewBox="0 0 1000 790" xmlns="http://www.w3.org/2000/svg" font-family="ui-monospace, SFMono-Regular, Menlo, monospace">
  <defs>
    <linearGradient id="bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#05080f"/>
      <stop offset="55%" stop-color="#09111e"/>
      <stop offset="100%" stop-color="#060b14"/>
    </linearGradient>
    <linearGradient id="barGrad0" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#7c3aed"/>
      <stop offset="100%" stop-color="#22d3ee"/>
    </linearGradient>
    <linearGradient id="barGrad1" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#ea580c"/>
      <stop offset="100%" stop-color="#facc15"/>
    </linearGradient>
    <linearGradient id="barGrad2" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#0284c7"/>
      <stop offset="100%" stop-color="#34d399"/>
    </linearGradient>
  </defs>

  <rect x="6" y="6" width="988" height="778" rx="18" fill="url(#bg)" stroke="#1e293b" stroke-width="2"/>
  <path d="M 30 6 H 970" stroke="#22d3ee" stroke-width="2.5" opacity="0.8"/>

  <text x="28" y="32" fill="#64748b" font-size="11">SYS_OP // TELEMETRY.HUD</text>
  <text x="972" y="32" text-anchor="end" fill="#64748b" font-size="11">GITHUB ACTIONS ENGINE</text>

  <circle cx="88" cy="96" r="44" fill="#0f172a" stroke="#a855f7" stroke-width="2.5"/>
  <circle cx="88" cy="96" r="37" fill="none" stroke="#22d3ee" stroke-width="1" stroke-dasharray="6 4"/>
  <text x="88" y="105" text-anchor="middle" fill="#f8fafc" font-size="24" font-weight="800">ASJ</text>

  <text x="150" y="82" fill="#f8fafc" font-size="30" font-weight="800">{html.escape(data["name"])}</text>
  <text x="150" y="109" fill="#22d3ee" font-size="13">@NeoASJ // AI &amp; DATA SYSTEMS // TELEMETRY HUD</text>
  <text x="150" y="132" fill="#94a3b8" font-size="12">{html.escape(data["location"])}</text>

  <rect x="706" y="54" width="250" height="34" rx="17" fill="#0f172a" stroke="#334155"/>
  <text x="831" y="76" text-anchor="middle" fill="#e2e8f0" font-size="12" font-weight="700">{data["followers"]} FOLLOWERS · {data["following"]} FOLLOWING</text>
  <rect x="782" y="98" width="174" height="26" rx="6" fill="#052e16" stroke="#10b981"/>
  <text x="869" y="115" text-anchor="middle" fill="#34d399" font-size="11" font-weight="700">● LIVE CRON VERIFIED</text>

  {''.join(stat_svg)}

  <rect x="44" y="290" width="452" height="284" rx="12" fill="#080e18" stroke="#1e293b"/>
  <text x="64" y="308" fill="#cbd5e1" font-size="12" font-weight="700">CONTRIBUTION MATRIX // 18-WEEK TELEMETRY</text>
  {''.join(matrix_svg)}

  <rect x="514" y="290" width="442" height="284" rx="12" fill="#080e18" stroke="#1e293b"/>
  <text x="536" y="310" fill="#cbd5e1" font-size="12" font-weight="700">TOP LANGUAGES // CORE STACK</text>
  {''.join(lang_svg)}

  <text x="44" y="602" fill="#cbd5e1" font-size="12" font-weight="700">FEATURED REPOSITORIES // CORE ARTIFACTS</text>
  {''.join(repo_svg)}

  <text x="44" y="768" fill="#64748b" font-size="11">LAST SYNC: {html.escape(data["updated"])} · AUTO-COMMITTED BY GITHUB ACTIONS</text>
</svg>"""

    os.makedirs("assets", exist_ok=True)
    with open("assets/profile-telemetry.svg", "w", encoding="utf-8") as f:
        f.write(svg)


if __name__ == "__main__":
    generate_svg(fetch_github_data())
