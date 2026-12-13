
import json

with open("data/matches.json", "r", encoding="utf-8") as file:
    matches = json.load(file)

clubs = [
    "Bayer Leverkusen",
    "Borussia Dortmund",
    "Bayern Munich",
    "RB Leipzig",
    "Eintracht Frankfurt"
]

print("\nTACTIX | BUNDESLIGA DATA CHECK")
print("=" * 40)

for club in clubs:
    club_matches = [
        match for match in matches
        if match["home_team"]["home_team_name"] == club
        or match["away_team"]["away_team_name"] == club
    ]

    print(f"\n{club}: {len(club_matches)} matches")

    for match in club_matches:
        print(
            f"  ID: {match['match_id']} | "
            f"{match['home_team']['home_team_name']} "
            f"{match['home_score']}-{match['away_score']} "
            f"{match['away_team']['away_team_name']}"
        )

print("\nDATA CHECK COMPLETE!")
