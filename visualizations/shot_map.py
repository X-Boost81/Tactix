
import json
import matplotlib.pyplot as plt
from mplsoccer import Pitch
from matplotlib.patches import FancyBboxPatch

# Load match data
with open("data/events.json", "r", encoding="utf-8") as f:
    events = json.load(f)

teams = {
    "Borussia Dortmund": "#A78BFA",
    "Bayer Leverkusen": "#22D3EE"
}

stats = {}

for team in teams:
    shots = [
        e for e in events
        if e["type"]["name"] == "Shot"
        and e["team"]["name"] == team
    ]

    stats[team] = {
        "shots": len(shots),
        "goals": sum(
            e["shot"]["outcome"]["name"] == "Goal"
            for e in shots
        ),
        "xg": sum(
            e["shot"].get("statsbomb_xg", 0)
            for e in shots
        ),
        "events": shots
    }

# Dashboard
fig = plt.figure(figsize=(15, 9), facecolor="#080D18")

# Header
fig.text(0.055, 0.94, "TACTIX  /  ATTACK INTELLIGENCE",
         color="#22D3EE", fontsize=10, weight="bold")

fig.text(0.055, 0.885, "SHOT MAP",
         color="white", fontsize=25, weight="bold")

fig.text(0.055, 0.845,
         "Bayer Leverkusen  vs  Borussia Dortmund  |  Bundesliga",
         color="#8492A6", fontsize=10)

# Main pitch
ax = fig.add_axes([0.055, 0.16, 0.64, 0.62])

pitch = Pitch(
    pitch_type="statsbomb",
    pitch_color="#101B2B",
    line_color="#34465D",
    linewidth=1.2
)

pitch.draw(ax=ax)

# Shot markers
for team, color in teams.items():
    shots = stats[team]["events"]

    normal = [
        e for e in shots
        if e["shot"]["outcome"]["name"] != "Goal"
    ]

    goals = [
        e for e in shots
        if e["shot"]["outcome"]["name"] == "Goal"
    ]

    if normal:
        pitch.scatter(
            [e["location"][0] for e in normal],
            [e["location"][1] for e in normal],
            s=95,
            color=color,
            edgecolors="white",
            linewidth=0.6,
            alpha=0.9,
            ax=ax,
            zorder=3
        )

    if goals:
        pitch.scatter(
            [e["location"][0] for e in goals],
            [e["location"][1] for e in goals],
            s=260,
            marker="*",
            color="#FACC15",
            edgecolors="white",
            linewidth=0.9,
            ax=ax,
            zorder=5
        )

# Right-side team panels
def panel(y, team, color):
    data = stats[team]

    card = FancyBboxPatch(
        (0.73, y), 0.235, 0.25,
        boxstyle="round,pad=0.012,rounding_size=0.018",
        transform=fig.transFigure,
        facecolor="#111C2D",
        edgecolor="#26364C",
        linewidth=1
    )
    fig.patches.append(card)

    fig.text(0.755, y + 0.205, team,
             color=color, fontsize=10, weight="bold")

    fig.text(0.755, y + 0.135, str(data["shots"]),
             color="white", fontsize=24, weight="bold")

    fig.text(0.755, y + 0.105, "TOTAL SHOTS",
             color="#8492A6", fontsize=8)

    fig.text(0.755, y + 0.045,
             f'{data["goals"]} GOALS     {data["xg"]:.2f} xG',
             color="white", fontsize=10, weight="bold")


panel(0.53, "Bayer Leverkusen", teams["Bayer Leverkusen"])
panel(0.245, "Borussia Dortmund", teams["Borussia Dortmund"])

# Legend
fig.text(0.74, 0.17, "SHOT LEGEND",
         color="#8492A6", fontsize=9, weight="bold")

fig.text(0.74, 0.13, "●  Shot     ★  Goal",
         color="white", fontsize=10)

# Footer
fig.text(0.055, 0.055,
         "DATA SOURCE: STATSBOMB OPEN DATA",
         color="#64748B", fontsize=8)

fig.text(0.86, 0.055,
         "TACTIX  •  02",
         color="#22D3EE", fontsize=9, weight="bold")

plt.savefig(
    "visualizations/shot_map.png",
    dpi=200,
    facecolor=fig.get_facecolor(),
    bbox_inches="tight"
)

plt.show()
