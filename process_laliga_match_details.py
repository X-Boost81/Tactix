import json
import csv
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data" / "laliga_2015_16"

matches_file = DATA_DIR / "matches.json"

with open(matches_file, "r", encoding="utf-8") as f:
    matches = json.load(f)

rows = []

for match in matches:
    home = match.get("home_team") or {}
    away = match.get("away_team") or {}
    competition = match.get("competition") or {}
    season = match.get("season") or {}
    home_score = match.get("home_score", "")
    away_score = match.get("away_score", "")

    rows.append({
        "match_id": match.get("match_id", ""),
        "match_date": match.get("match_date", ""),
        "kick_off": match.get("kick_off", ""),
        "home_team": home.get("home_team_name", ""),
        "away_team": away.get("away_team_name", ""),
        "home_score": home_score,
        "away_score": away_score,
        "competition": competition.get("competition_name", ""),
        "season": season.get("season_name", ""),
        "stadium": (match.get("stadium") or {}).get("name", ""),
        "referee": (match.get("referee") or {}).get("name", ""),
    })

columns = [
    "match_id", "match_date", "kick_off",
    "home_team", "away_team",
    "home_score", "away_score",
    "competition", "season", "stadium", "referee"
]

output_file = DATA_DIR / "match_details.csv"

with open(output_file, "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=columns)
    writer.writeheader()
    writer.writerows(rows)

print("\nLaLiga match details processed!")
print("Total matches:", len(rows))
print("Created:", output_file)