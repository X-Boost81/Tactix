import json
from collections import defaultdict

with open("data/events.json", "r", encoding="utf-8") as file:
    events = json.load(file)

stats = defaultdict(lambda: {
    "shots": 0,
    "goals": 0,
    "xg": 0,
    "outcomes": defaultdict(int)
})

for event in events:
    if event["type"]["name"] == "Shot":
        team = event["team"]["name"]
        shot = event["shot"]

        stats[team]["shots"] += 1
        stats[team]["xg"] += shot.get("statsbomb_xg", 0)

        outcome = shot.get("outcome", {}).get("name", "Unknown")
        stats[team]["outcomes"][outcome] += 1

        if outcome == "Goal":
            stats[team]["goals"] += 1

print("\n================================")
print("       TACTIX SHOT ANALYZER")
print("================================")

for team, data in stats.items():
    print(f"\nTEAM: {team}")
    print(f"Total shots: {data['shots']}")
    print(f"Goals: {data['goals']}")
    print(f"Expected Goals (xG): {data['xg']:.2f}")
    print("Shot outcomes:")

    for outcome, count in data["outcomes"].items():
        print(f"  {outcome}: {count}")

    print("--------------------------------")

print("\nSHOT ANALYSIS COMPLETE!")