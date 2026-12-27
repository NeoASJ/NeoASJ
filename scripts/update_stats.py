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

    lang_bytes = {}
    for repo in sorted(own_repos, key=lambda x: x.get("stargazers_count", 0), reverse=True)[:15]:
        lang_url = repo.get("languages_url")
        if not lang_url:
            continue
        lr = requests.get(lang_url, headers=HEADERS, timeout=20)
        if lr.ok:
            for lang, count in lr.json().items():
                lang_bytes[lang] = lang_bytes.get(lang, 0) + count

    total_bytes = sum(lang_bytes.values()) or 1
    top_langs = [
        (lang, (cnt / total_bytes) * 100.0)
        for lang, cnt in sorted(lang_bytes.items(), key=lambda x: x[1], reverse=True)[:5]
    ]

    return {
        "name": user.get("name") or USERNAME,
        "followers": user.get("followers", 0),
        "following": user.get("following", 0),
        "repos": len(own_repos),
        "stars": stars,
        "forks": forks,
        "languages": top_langs,
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
    }


def generate_svg(data):
    palette = ["#a855f7", "#fb923c", "#facc15", "#38bdf8", "#34d399"]
    bars = []
    y = 335
    for idx, (lang, pct) in enumerate(data["languages"]):
        color = palette[idx % len(palette)]
        width = max(12.0, min(420.0, pct * 4.2))
        safe_lang = html.escape(lang)
        bars.append(
            f'<text x="540" y="{y}" fill="#e5e7eb" font-size="14" font-family="ui-monospace, monospace">{safe_lang}</text>'
            f'<text x="950" y="{y}" text-anchor="end" fill="#9ca3af" font-size="13" font-family="ui-monospace, monospace">{pct:.1f}%</text>'
            f'<rect x="540" y="{y + 10}" width="410" height="8" rx="4" fill="#1f2937"/>'
            f'<rect x="540" y="{y + 10}" width="{width:.1f}" height="8" rx="4" fill="{color}"/>'
        )
        y += 46

    if not bars:
        bars.append(
            '<text x="540" y="360" fill="#9ca3af" font-size="14" font-family="ui-monospace, monospace">No public language data yet</text>'
        )

    safe_name = html.escape(data["name"])
    safe_user = html.escape(USERNAME)
    safe_updated = html.escape(data["updated"])

    svg = f"""<svg width="1000" height="620" viewBox="0 0 1000 620" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <linearGradient id="bgGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#07090e"/>
      <stop offset="100%" stop-color="#0f172a"/>
    </linearGradient>
    <linearGradient id="accentGrad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#a855f7"/>
      <stop offset="50%" stop-color="#22d3ee"/>
      <stop offset="100%" stop-color="#10b981"/>
    </linearGradient>
  </defs>

  <rect x="8" y="8" width="984" height="604" rx="18" fill="url(#bgGrad)" stroke="#233044" stroke-width="2"/>
  <rect x="8" y="8" width="984" height="4" rx="2" fill="url(#accentGrad)"/>

  <circle cx="84" cy="96" r="40" fill="#111827" stroke="#a855f7" stroke-width="2.5"/>
  <text x="84" y="106" text-anchor="middle" fill="#f9fafb" font-size="24" font-weight="700" font-family="ui-monospace, monospace">ASJ</text>

  <text x="144" y="84" fill="#f9fafb" font-size="28" font-weight="700" font-family="ui-monospace, monospace">{safe_name}</text>
  <text x="144" y="112" fill="#22d3ee" font-size="14" font-family="ui-monospace, monospace">@{safe_user} // TELEMETRY HUD // GITHUB ACTIONS</text>
  <text x="950" y="84" text-anchor="end" fill="#e5e7eb" font-size="13" font-family="ui-monospace, monospace">{data["followers"]} followers · {data["following"]} following</text>
  <text x="950" y="110" text-anchor="end" fill="#34d399" font-size="12" font-family="ui-monospace, monospace">STATUS: LIVE CRON</text>

  <g font-family="ui-monospace, monospace">
    <rect x="44" y="164" width="215" height="96" rx="12" fill="#111827" stroke="#7e22ce"/>
    <text x="64" y="194" fill="#9ca3af" font-size="12">OWN REPOS</text>
    <text x="64" y="236" fill="#f9fafb" font-size="32" font-weight="700">{data["repos"]}</text>

    <rect x="279" y="164" width="215" height="96" rx="12" fill="#111827" stroke="#0891b2"/>
    <text x="299" y="194" fill="#9ca3af" font-size="12">TOTAL STARS</text>
    <text x="299" y="236" fill="#f9fafb" font-size="32" font-weight="700">{data["stars"]}</text>

    <rect x="514" y="164" width="215" height="96" rx="12" fill="#111827" stroke="#d97706"/>
    <text x="534" y="194" fill="#9ca3af" font-size="12">TOTAL FORKS</text>
    <text x="534" y="236" fill="#f9fafb" font-size="32" font-weight="700">{data["forks"]}</text>

    <rect x="749" y="164" width="207" height="96" rx="12" fill="#111827" stroke="#059669"/>
    <text x="769" y="194" fill="#9ca3af" font-size="12">FOLLOWERS</text>
    <text x="769" y="236" fill="#f9fafb" font-size="32" font-weight="700">{data["followers"]}</text>
  </g>

  <rect x="44" y="290" width="450" height="252" rx="12" fill="#0b101b" stroke="#1f2937"/>
  <text x="68" y="324" fill="#9ca3af" font-size="13" font-family="ui-monospace, monospace">PIPELINE SNAPSHOT</text>
  <text x="68" y="366" fill="#f9fafb" font-size="18" font-family="ui-monospace, monospace">Source: GitHub REST API</text>
  <text x="68" y="402" fill="#9ca3af" font-size="14" font-family="ui-monospace, monospace">Runner: ubuntu-latest (free public)</text>
  <text x="68" y="438" fill="#9ca3af" font-size="14" font-family="ui-monospace, monospace">Target: {safe_user}/README.md</text>
  <text x="68" y="496" fill="#34d399" font-size="13" font-family="ui-monospace, monospace">LAST SYNC: {safe_updated}</text>

  <rect x="514" y="290" width="442" height="252" rx="12" fill="#0b101b" stroke="#1f2937"/>
  <text x="540" y="314" fill="#9ca3af" font-size="13" font-family="ui-monospace, monospace">TOP LANGUAGES (BYTE SHARE)</text>
  {''.join(bars)}

  <text x="44" y="582" fill="#6b7280" font-size="12" font-family="ui-monospace, monospace">AUTO-GENERATED BY GITHUB ACTIONS · NO EXTERNAL HOSTING</text>
</svg>"""

    os.makedirs("assets", exist_ok=True)
    with open("assets/profile-telemetry.svg", "w", encoding="utf-8") as f:
        f.write(svg)


if __name__ == "__main__":
    stats = fetch_github_data()
    generate_svg(stats)
