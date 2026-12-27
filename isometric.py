import json, os, urllib.request
from datetime import date

QUERY = """query($login:String!){user(login:$login){contributionsCollection{
contributionCalendar{weeks{contributionDays{date contributionCount contributionLevel}}}}}}"""

COLORS = {"NONE": "#ffffff", "FIRST_QUARTILE": "#9be9a8", "SECOND_QUARTILE": "#40c463",
          "THIRD_QUARTILE": "#30a14e", "FOURTH_QUARTILE": "#216e39"}
GREEN, DARK, GREY = "#00FF88", "#1f2328", "#59636e"


def fetch():
    body = json.dumps({"query": QUERY, "variables": {"login": os.environ["USERNAME"]}}).encode()
    req = urllib.request.Request("https://api.github.com/graphql", body,
                                 {"Authorization": "bearer " + os.environ["GITHUB_TOKEN"]})
    with urllib.request.urlopen(req) as res:
        data = json.load(res)
    return data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]


def shade(color, factor):
    return "#" + "".join(f"{int(int(color[i:i+2], 16) * factor):02x}" for i in (1, 3, 5))


def text(x, y, value, size=15, fill=GREY, weight=400, anchor="start"):
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" '
            f'font-weight="{weight}" text-anchor="{anchor}">{value}</text>')


def card(x, width, title):
    return (f'<rect x="{x}" y="640" width="{width}" height="140" rx="8" fill="#ffffff" stroke="#d1d9e0"/>'
            + text(x + 20, 672, title, 17, DARK, 600))


def stat(x, label, value, sub, unit=""):
    unit = f'<tspan font-size="15" font-weight="400"> {unit}</tspan>' if unit else ""
    return text(x, 703, label, 14, DARK) + text(x, 736, f"{value}{unit}", 26, GREEN, 700) + text(x, 761, sub, 13)


def nice(day):
    return date.fromisoformat(day["date"]).strftime("%b %-d")


def span(run):
    if not run:
        return "No active streak"
    return nice(run[0]) if len(run) == 1 else f"{nice(run[0])} – {nice(run[-1])}"


def faces(x, y, h, c):
    t = y - h
    return [(f"{x-16},{t} {x},{t+8.5} {x},{y+8.5} {x-16},{y}", shade(c, .9)),
            (f"{x+16},{t} {x},{t+8.5} {x},{y+8.5} {x+16},{y}", shade(c, .78)),
            (f"{x},{t-8.5} {x+16},{t} {x},{t+8.5} {x-16},{t}", c)]


def render(weeks):
    days = [d for w in weeks for d in w["contributionDays"]]
    total = sum(d["contributionCount"] for d in days)
    best = max(days, key=lambda d: d["contributionCount"])
    top = best["contributionCount"] or 1

    longest, run = [], []
    for d in days:
        run = run + [d] if d["contributionCount"] else []
        if len(run) > len(longest):
            longest = run

    # A day that isn't over yet shouldn't break the current streak
    past = days[:-1] if days[-1]["contributionCount"] == 0 else days
    current = []
    for d in reversed(past):
        if not d["contributionCount"]:
            break
        current.insert(0, d)

    this_week = weeks[-1]["contributionDays"]
    full = lambda d: date.fromisoformat(d["date"]).strftime("%b %-d, %Y")

    # Start the image just above the tallest block, so there is no empty space on top
    ys = []
    for w, wk in enumerate(weeks):
        for day in wk["contributionDays"]:
            d = (date.fromisoformat(day["date"]).weekday() + 1) % 7
            ys.append(115 + (w + d) * 8.5 - (4 + day["contributionCount"] / top * 90) - 8.5)
    crop = int(min(ys)) - 12

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 {crop} 1000 {800 - crop}" font-family="Segoe UI,Helvetica,Arial,sans-serif">',
           f'<rect y="{crop}" width="1000" height="{800 - crop}" rx="10" fill="#0d1117"/>']

    # Blocks, drawn back to front
    for w, wk in enumerate(weeks):
        for day in wk["contributionDays"]:
            d = (date.fromisoformat(day["date"]).weekday() + 1) % 7  # Sunday = 0
            x, y = 132 + (w - d) * 16, 115 + (w + d) * 8.5
            h = 4 + day["contributionCount"] / top * 90
            c = COLORS[day["contributionLevel"]]
            full_faces, flat_faces = faces(x, y, h, c), faces(x, y, 4, c)
            for (points, fill), (flat, _) in zip(full_faces, flat_faces):
                anim = ""
                if day["contributionCount"]:
                    start = 0.02 + w / len(weeks) * 0.3  # wave from left to right
                    anim = (f'<animate attributeName="points" dur="8s" repeatCount="indefinite" '
                            f'values="{flat};{flat};{points};{points};{flat}" '
                            f'keyTimes="0;{start:.3f};{start + 0.15:.3f};0.93;1"/>')
                out.append(f'<polygon points="{points}" fill="{fill}" stroke="#d1d9e0" stroke-width="0.5">{anim}</polygon>')

    out += [card(20, 600, "Contributions"),
            text(600, 672, f"{full(days[0])} – {full(days[-1])}", 14, anchor="end"),
            stat(40, "Total", f"{total:,}", f"{total / len(days):.1f} per day"),
            stat(240, "This week", sum(d["contributionCount"] for d in this_week), span(this_week)),
            stat(440, "Best day", best["contributionCount"], nice(best)),
            card(640, 340, "Streaks"),
            stat(660, "Longest", len(longest), span(longest), "days"),
            stat(820, "Current", len(current), span(current), "days"),
            "</svg>"]
    return "\n".join(out)


if __name__ == "__main__":
    with open("isometric.svg", "w", encoding="utf-8") as f:
        f.write(render(fetch()))
