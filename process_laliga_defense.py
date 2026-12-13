
import json
import csv
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data" / "laliga_2015_16"
EVENTS_DIR = DATA_DIR / "events"

defensive_types = {
    "Duel",
    "Interception",
    "Block",
    "Clearance",
    "50/50",
    "Ball Recovery",
    "Foul Committed",
    "Goal Keeper",
}

defense = []

for file in EVENTS_DIR.glob("*.json"):
    match_id = file.stem

    with open(file, "r", encoding="utf-8") as f:
        events = json.load(f)

    for event in events:
        event_type = event.get("type") or {}
        if not isinstance(event_type, dict):
            continue

        action = event_type.get("name", "")
        if action not in defensive_types:
            continue

        player = event.get("player") or {}
        team = event.get("team") or {}

        detail = event.get(action.lower().replace(" ", "_")) or {}

        if not isinstance(detail, dict):
            detail = {}

        outcome = detail.get("outcome") or {}
        duel_type = detail.get("type") or {}

        defense.append({
            "match_id": match_id,
            "event_id": event.get("id", ""),
            "player_id": player.get("id", ""),
            "player": player.get("name", "Unknown"),
            "team": team.get("name", "Unknown"),
            "minute": event.get("minute", ""),
            "second": event.get("second", ""),
            "action": action,
            "outcome": outcome.get("name", "") if isinstance(outcome, dict) else "",
            "detail_type": duel_type.get("name", "") if isinstance(duel_type, dict) else "",
            "location": json.dumps(event.get("location", [])),
        })

columns = [
    "match_id", "event_id", "player_id", "player", "team",
    "minute", "second", "action", "outcome", "detail_type",
    "location"
]

output_file = DATA_DIR / "defense.csv"

with open(output_file, "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=columns)
    writer.writeheader()
    writer.writerows(defense)

print("\nLaLiga defensive data processed!")
print("Total defensive events:", len(defense))
print("Created:", output_file)
