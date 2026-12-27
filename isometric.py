import json, os, urllib.request
from datetime import date

QUERY = """query($login:String!){user(login:$login){contributionsCollection{
contributionCalendar{weeks{contributionDays{date contributionCount contributionLevel}}}}}}"""

COLORS = {"NONE": "#2d333b", "FIRST_QUARTILE": "#0e6b34", "SECOND_QUARTILE": "#1a8f45",
          "THIRD_QUARTILE": "#2fbf5b", "FOURTH_QUARTILE": "#56e879"}


def fetch():
    body = json.dumps({"query": QUERY, "variables": {"login": os.environ["USERNAME"]}}).encode()
    req = urllib.request.Request("https://api.github.com/graphql", body,
                                 {"Authorization": "bearer " + os.environ["GITHUB_TOKEN"]})
    with urllib.request.urlopen(req) as res:
        data = json.load(res)
    return data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]


def shade(color, factor):
    return "#" + "".join(f"{int(int(color[i:i+2], 16) * factor):02x}" for i in (1, 3, 5))


def text(x, y, value, size=14, fill="#8b949e", anchor="start"):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" text-anchor="{anchor}">{value}</text>'


def stat(x, y, value, label, sub):
    return (text(x, y, value, 34, "#3fd66b", "middle") + text(x, y + 22, label, 14, "#e6edf3", "middle")
            + text(x, y + 40, sub, 12, anchor="middle"))


def render(weeks):
    days = [d for w in weeks for d in w["contributionDays"]]
    counts = [d["contributionCount"] for d in days]
    top = max(counts) or 1
    nice = lambda s: date.fromisoformat(s).strftime("%b %d")

    longest = run = 0
    for c in counts:
        run = run + 1 if c else 0
        longest = max(longest, run)

    # A day that isn't over yet shouldn't break the current streak
    past = counts[:-1] if counts[-1] == 0 else counts
    current = 0
    for c in reversed(past):
        if not c:
            break
        current += 1

    best = max(days, key=lambda d: d["contributionCount"])
    week = sum(d["contributionCount"] for d in weeks[-1]["contributionDays"])

    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 700" font-family="Segoe UI,Helvetica,Arial,sans-serif">',
           '<rect width="1000" height="700" rx="10" fill="#0d1117"/>']

    # Blocks, drawn back to front
    for w, wk in enumerate(weeks):
        for day in wk["contributionDays"]:
            d = (date.fromisoformat(day["date"]).weekday() + 1) % 7  # Sunday = 0
            x, y = 132 + (w - d) * 16, 120 + (w + d) * 9.2
            h = 3 + day["contributionCount"] / top * 100
            c = COLORS[day["contributionLevel"]]
            t = y - h
            faces = [(f"{x-15},{t} {x},{t+8.6} {x},{y+8.6} {x-15},{y}", shade(c, .75)),
                     (f"{x+15},{t} {x},{t+8.6} {x},{y+8.6} {x+15},{y}", shade(c, .55)),
                     (f"{x},{t-8.6} {x+15},{t} {x},{t+8.6} {x-15},{t}", c)]
            out += [f'<polygon points="{p}" fill="{f}"/>' for p, f in faces]

    out += [text(690, 40, "Contributions", 18, "#e6edf3"),
            stat(720, 90, sum(counts), "Total", f'{nice(days[0]["date"])} – {nice(days[-1]["date"])}'),
            stat(830, 90, week, "This week", ""),
            stat(930, 90, best["contributionCount"], "Best day", nice(best["date"])),
            text(40, 550, "Streaks", 18, "#e6edf3"),
            stat(90, 600, f"{longest}d", "Longest", ""),
            stat(220, 600, f"{current}d", "Current", ""),
            "</svg>"]
    return "\n".join(out)


if __name__ == "__main__":
    with open("isometric.svg", "w", encoding="utf-8") as f:
        f.write(render(fetch()))
