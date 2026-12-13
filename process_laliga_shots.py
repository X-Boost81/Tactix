
import json
import csv
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data" / "laliga_2015_16"
EVENTS_DIR = DATA_DIR / "events"

shots = []

for file in EVENTS_DIR.glob("*.json"):
    match_id = file.stem

    with open(file, "r", encoding="utf-8") as f:
        events = json.load(f)

    for event in events:
        event_type = event.get("type", {})
        if not isinstance(event_type, dict):
            continue

        if event_type.get("name") != "Shot":
            continue

        shot = event.get("shot", {})
        if not isinstance(shot, dict):
            continue

        player = event.get("player") or {}
        team = event.get("team") or {}

        outcome = shot.get("outcome") or {}
        shot_type = shot.get("type") or {}
        body_part = shot.get("body_part") or {}

        shots.append({
            "match_id": match_id,
            "event_id": event.get("id", ""),
            "player_id": player.get("id", ""),
            "player": player.get("name", "Unknown"),
            "team": team.get("name", "Unknown"),
            "period": event.get("period", ""),
            "minute": event.get("minute", ""),
            "second": event.get("second", ""),
            "shot_type": shot_type.get("name", "") if isinstance(shot_type, dict) else "",
            "outcome": outcome.get("name", "") if isinstance(outcome, dict) else "",
            "body_part": body_part.get("name", "") if isinstance(body_part, dict) else "",
            "xg": shot.get("statsbomb_xg", ""),
            "location": json.dumps(event.get("location", [])),
            "shot_end_location": json.dumps(shot.get("end_location", [])),
        })

columns = [
    "match_id", "event_id", "player_id", "player", "team",
    "period", "minute", "second", "shot_type", "outcome",
    "body_part", "xg", "location", "shot_end_location"
]

output_file = DATA_DIR / "shots.csv"

with open(output_file, "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=columns)
    writer.writeheader()
    writer.writerows(shots)

print("\nLaLiga shooting data processed!")
print("Total shots:", len(shots))
print("Created:", output_file)
