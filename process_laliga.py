
import json
import csv
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data" / "laliga_2015_16"
LINEUPS_DIR = DATA_DIR / "lineups"

players = {}
appearances = []

for file in LINEUPS_DIR.glob("*.json"):
    match_id = file.stem

    with open(file, "r", encoding="utf-8") as f:
        teams = json.load(f)

    for team in teams:
        team_name = team.get("team_name", "Unknown")

        for player in team.get("lineup", []):
            player_id = player.get("player_id")
            player_name = player.get("player_name", "Unknown")

            if player_id is None:
                continue

            positions = []
            for pos in player.get("positions", []):
                if isinstance(pos, dict):
                    value = pos.get("position", "")
                    if isinstance(value, dict):
                        value = value.get("name", "")
                    if value:
                        positions.append(str(value))

            country = player.get("country", "")
            if isinstance(country, dict):
                country = country.get("name", "")

            players[player_id] = {
                "player_id": player_id,
                "player": player_name,
                "nation": country,
                "pos": ", ".join(positions),
                "squad": team_name,
            }

            appearances.append({
                "match_id": match_id,
                "player_id": player_id,
                "player": player_name,
                "squad": team_name,
                "starter": True,
            })

with open(DATA_DIR / "players.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(
        f,
        fieldnames=["player_id", "player", "nation", "pos", "squad"]
    )
    writer.writeheader()
    writer.writerows(players.values())

with open(DATA_DIR / "appearances.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(
        f,
        fieldnames=["match_id", "player_id", "player", "squad", "starter"]
    )
    writer.writeheader()
    writer.writerows(appearances)

print("LaLiga processing complete!")
print("Unique players:", len(players))
print("Starting appearances:", len(appearances))
print("Created players.csv and appearances.csv")
