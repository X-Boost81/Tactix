
import json
import csv
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data" / "laliga_2015_16"
EVENTS_DIR = DATA_DIR / "events"

passes = []

for file in EVENTS_DIR.glob("*.json"):
    match_id = file.stem

    with open(file, "r", encoding="utf-8") as f:
        events = json.load(f)

    for event in events:
        event_type = event.get("type") or {}

        if not isinstance(event_type, dict):
            continue

        if event_type.get("name") != "Pass":
            continue

        passing = event.get("pass") or {}
        if not isinstance(passing, dict):
            continue

        player = event.get("player") or {}
        team = event.get("team") or {}

        recipient = passing.get("recipient") or {}
        outcome = passing.get("outcome") or {}
        pass_type = passing.get("type") or {}
        body_part = passing.get("body_part") or {}

        passes.append({
            "match_id": match_id,
            "event_id": event.get("id", ""),
            "player_id": player.get("id", ""),
            "player": player.get("name", "Unknown"),
            "team": team.get("name", "Unknown"),
            "minute": event.get("minute", ""),
            "second": event.get("second", ""),
            "recipient_id": recipient.get("id", "") if isinstance(recipient, dict) else "",
            "recipient": recipient.get("name", "") if isinstance(recipient, dict) else "",
            "outcome": outcome.get("name", "") if isinstance(outcome, dict) else "",
            "pass_type": pass_type.get("name", "") if isinstance(pass_type, dict) else "",
            "body_part": body_part.get("name", "") if isinstance(body_part, dict) else "",
            "length": passing.get("length", ""),
            "angle": passing.get("angle", ""),
            "height": (passing.get("height") or {}).get("name", "") if isinstance(passing.get("height"), dict) else "",
            "assisted_shot": bool(passing.get("assisted_shot_id")),
            "cross": passing.get("cross", False),
            "through_ball": passing.get("through_ball", False),
            "location": json.dumps(event.get("location", [])),
            "end_location": json.dumps(passing.get("end_location", [])),
        })

columns = [
    "match_id", "event_id", "player_id", "player", "team",
    "minute", "second", "recipient_id", "recipient", "outcome",
    "pass_type", "body_part", "length", "angle", "height",
    "assisted_shot", "cross", "through_ball",
    "location", "end_location"
]

output_file = DATA_DIR / "passing.csv"

with open(output_file, "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=columns)
    writer.writeheader()
    writer.writerows(passes)

completed = sum(1 for p in passes if not p["outcome"])

print("\nLaLiga passing data processed!")
print("Total passes:", len(passes))
print("Completed passes:", completed)
print("Created:", output_file)
