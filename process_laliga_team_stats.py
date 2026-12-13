
import csv
from pathlib import Path
from collections import defaultdict

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data" / "laliga_2015_16"

stats = defaultdict(lambda: {
    "matches_played": 0,
    "wins": 0,
    "draws": 0,
    "losses": 0,
    "points": 0,
    "goals_for": 0,
    "goals_against": 0,
    "shots": 0,
    "shots_on_target": 0,
    "xg": 0.0,
    "passes": 0,
    "completed_passes": 0,
    "defensive_events": 0,
    "interceptions": 0,
    "clearances": 0,
    "blocks": 0,
    "ball_recoveries": 0,
    "fouls": 0,
    "goalkeeper_events": 0,
    "shots_faced": 0,
    "saves": 0,
})

def read_csv(filename):
    with open(DATA_DIR / filename, "r", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

# Match results
for match in read_csv("match_details.csv"):
    home = match["home_team"]
    away = match["away_team"]
    hg = int(match["home_score"])
    ag = int(match["away_score"])

    stats[home]["matches_played"] += 1
    stats[away]["matches_played"] += 1

    stats[home]["goals_for"] += hg
    stats[home]["goals_against"] += ag
    stats[away]["goals_for"] += ag
    stats[away]["goals_against"] += hg

    if hg > ag:
        stats[home]["wins"] += 1
        stats[home]["points"] += 3
        stats[away]["losses"] += 1
    elif ag > hg:
        stats[away]["wins"] += 1
        stats[away]["points"] += 3
        stats[home]["losses"] += 1
    else:
        stats[home]["draws"] += 1
        stats[away]["draws"] += 1
        stats[home]["points"] += 1
        stats[away]["points"] += 1

# Shots and expected goals
for row in read_csv("shots.csv"):
    team = row["team"]
    stats[team]["shots"] += 1

    outcome = row["outcome"]
    if outcome in ["Goal", "Saved", "Saved to Post"]:
        stats[team]["shots_on_target"] += 1

    try:
        stats[team]["xg"] += float(row["xg"] or 0)
    except ValueError:
        pass

# Passing
for row in read_csv("passing.csv"):
    team = row["team"]
    stats[team]["passes"] += 1

    if not row["outcome"]:
        stats[team]["completed_passes"] += 1

# Defensive actions
for row in read_csv("defense.csv"):
    team = row["team"]
    action = row["action"]

    stats[team]["defensive_events"] += 1

    if action == "Interception":
        stats[team]["interceptions"] += 1
    elif action == "Clearance":
        stats[team]["clearances"] += 1
    elif action == "Block":
        stats[team]["blocks"] += 1
    elif action == "Ball Recovery":
        stats[team]["ball_recoveries"] += 1
    elif action == "Foul Committed":
        stats[team]["fouls"] += 1

# Goalkeeping
for row in read_csv("goalkeeping.csv"):
    team = row["team"]
    action = row["action"]

    stats[team]["goalkeeper_events"] += 1

    if action == "Shot Faced":
        stats[team]["shots_faced"] += 1

    if action in ["Shot Saved", "Penalty Saved", "Save"]:
        stats[team]["saves"] += 1

# Prepare final table
columns = [
    "team", "matches_played", "wins", "draws", "losses",
    "points", "goals_for", "goals_against", "goal_difference",
    "shots", "shots_on_target", "xg",
    "passes", "completed_passes", "pass_accuracy",
    "defensive_events", "interceptions", "clearances",
    "blocks", "ball_recoveries", "fouls",
    "goalkeeper_events", "shots_faced", "saves"
]

output_rows = []

for team, data in stats.items():
    row = {"team": team, **data}
    row["goal_difference"] = data["goals_for"] - data["goals_against"]

    row["pass_accuracy"] = round(
        data["completed_passes"] / data["passes"] * 100, 2
    ) if data["passes"] else 0

    row["xg"] = round(data["xg"], 2)
    output_rows.append(row)

output_rows.sort(key=lambda r: (-r["points"], -r["goal_difference"]))

output_file = DATA_DIR / "team_stats.csv"

with open(output_file, "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=columns)
    writer.writeheader()
    writer.writerows(output_rows)

print("\nLaLiga team statistics processed!")
print("Total teams:", len(output_rows))
print("Created:", output_file)
