
import json
import matplotlib.pyplot as plt
from collections import defaultdict
from matplotlib.patches import FancyBboxPatch
from matplotlib.patches import Wedge

with open("data/events.json", "r", encoding="utf-8") as file:
    events = json.load(file)

stats = defaultdict(lambda: {"total": 0, "completed": 0})

for event in events:
    if event["type"]["name"] == "Pass":
        team = event["team"]["name"]
        stats[team]["total"] += 1

        if not event["pass"].get("outcome"):
            stats[team]["completed"] += 1

teams = list(stats.keys())
accuracy = [
    stats[t]["completed"] / stats[t]["total"] * 100
    for t in teams
]

# Premium dark theme
fig, ax = plt.subplots(figsize=(12, 7))
fig.patch.set_facecolor("#080D18")
ax.set_facecolor("#101827")

colors = ["#8B5CF6", "#20C5F5"]
x_positions = range(len(teams))
bar_width = 0.42



# Slim pillars with fully rounded top caps
from matplotlib.path import Path
from matplotlib.patches import PathPatch

bar_width = 0.24

for x, value, color in zip(x_positions, accuracy, colors):

    left = x - bar_width / 2
    right = x + bar_width / 2
    radius = bar_width / 2
    bottom = 0
    top = value

    vertices = [
        (left, bottom),
        (left, top - radius),
        (left, top),
        (right, top),
        (right, top - radius),
        (right, bottom),
        (left, bottom)
    ]

    codes = [
        Path.MOVETO,
        Path.LINETO,
        Path.CURVE3,
        Path.CURVE3,
        Path.LINETO,
        Path.LINETO,
        Path.CLOSEPOLY
    ]

    shape = PathPatch(
        Path(vertices, codes),
        facecolor=color,
        edgecolor="none"
    )

    ax.add_patch(shape)


    # Main rectangular body (flat bottom)
    ax.add_patch(plt.Rectangle(
        (x - bar_width / 2, 0),
        bar_width,
        value - radius,
        facecolor=color,
        edgecolor="none"
    ))

    # Rounded top section
    ax.add_patch(FancyBboxPatch(
        (x - bar_width / 2, value - radius),
        bar_width,
        radius,
        boxstyle=f"round,pad=0,rounding_size={radius}",
        facecolor=color,
        edgecolor="none"
    ))

    # Cover the lower rounded corners to make the bottom flat
    ax.add_patch(plt.Rectangle(
        (x - bar_width / 2, value - radius),
        bar_width,
        radius / 2,
        facecolor=color,
        edgecolor="none"
    ))


# Titles
fig.text(0.08, 0.91, "TACTIX  /  MATCH INTELLIGENCE",
         color="#20C5F5", fontsize=11, fontweight="bold")

fig.text(0.08, 0.83, "PASS ACCURACY",
         color="white", fontsize=25, fontweight="bold")

fig.text(0.08, 0.78,
         "Bayer Leverkusen vs Borussia Dortmund  |  Bundesliga",
         color="#94A3B8", fontsize=11)

# Values
for x, value in zip(x_positions, accuracy):
    ax.text(x, value + 3, f"{value:.2f}%",
            ha="center", color="white",
            fontsize=17, fontweight="bold")

# Axis
ax.set_xlim(-0.7, len(teams) - 0.3)
ax.set_ylim(0, 110)
ax.set_xticks(list(x_positions))
ax.set_xticklabels(teams, color="white", fontsize=11)
ax.set_ylabel("PASS COMPLETION (%)",
              color="#94A3B8", labelpad=15)

ax.tick_params(axis="y", colors="#64748B")
ax.yaxis.grid(True, color="#263449", linewidth=0.8)
ax.set_axisbelow(True)

for spine in ax.spines.values():
    spine.set_visible(False)

# Footer
fig.text(0.08, 0.055,
         "DATA SOURCE: STATSBOMB OPEN DATA",
         color="#64748B", fontsize=9)

fig.text(0.82, 0.055,
         "TACTIX  •  01",
         color="#20C5F5", fontsize=9,
         fontweight="bold")

plt.subplots_adjust(
    left=0.12, right=0.95,
    top=0.68, bottom=0.18
)

plt.savefig(
    "visualizations/pass_accuracy.png",
    dpi=220,
    facecolor=fig.get_facecolor()
)

plt.show()

print("TACTIX ROUNDED GRAPH GENERATED!")
