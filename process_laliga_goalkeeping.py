import json
import csv
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data" / "laliga_2015_16"
EVENTS_DIR = DATA_DIR / "events"

goalkeeping = []

for file in EVENTS_DIR.glob("*.json"):
    match_id = file.stem

    with open(file, "r", encoding="utf-8") as f:
        events = json.load(f)

    for event in events:
        event_type = event.get("type") or {}

        if not isinstance(event_type, dict):
            continue

        if event_type.get("name") != "Goal Keeper":
            continue

        player = event.get("player") or {}
        team = event.get("team") or {}
        detail = event.get("goalkeeper") or {}

        if not isinstance(detail, dict):
            detail = {}

        outcome = detail.get("outcome") or {}
        technique = detail.get("technique") or {}
        body_part = detail.get("body_part") or {}
        goalkeeper_type = detail.get("type") or {}

        goalkeeping.append({
            "match_id": match_id,
            "event_id": event.get("id", ""),
            "player": player.get("name", "Unknown"),
            "team": team.get("name", "Unknown"),
            "minute": event.get("minute", ""),
            "action": goalkeeper_type.get("name", "") if isinstance(goalkeeper_type, dict) else "",
            "outcome": outcome.get("name", "") if isinstance(outcome, dict) else "",
            "technique": technique.get("name", "") if isinstance(technique, dict) else "",
            "body_part": body_part.get("name", "") if isinstance(body_part, dict) else "",
            "location": json.dumps(event.get("location", [])),
        })

columns = [
    "match_id", "event_id", "player", "team", "minute",
    "action", "outcome", "technique", "body_part", "location"
]

output_file = DATA_DIR / "goalkeeping.csv"

with open(output_file, "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=columns)
    writer.writeheader()
    writer.writerows(goalkeeping)

print("\nLaLiga goalkeeping data processed!")
print("Total goalkeeping events:", len(goalkeeping))
print("Created:", output_file)