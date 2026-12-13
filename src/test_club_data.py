
import pandas as pd
import zipfile
from io import BytesIO

folder = "data/bundesliga_2023_24"

standings = pd.read_csv(f"{folder}/standings.csv")
players = pd.read_csv(f"{folder}/players.csv")

with zipfile.ZipFile(f"{folder}/details.zip", "r") as archive:
    with archive.open("team-match-logs.csv") as file:
        team_logs = pd.read_csv(BytesIO(file.read()))

print("\n========== TACTIX CLUB INTELLIGENCE TEST ==========")

for _, club in standings.iterrows():
    name = club["club"]

    matches = team_logs[team_logs["club"] == name]
    squad = players[players["club"] == name]

    print(f"\n{name}")
    print("-" * 40)
    print("Matches:", len(matches))
    print("Points:", club["points"])
    print("Goals:", club["gf"])
    print("Goals Against:", club["ga"])
    print("xG:", round(club["xg"], 2))
    print("xGA:", round(club["xga"], 2))
    print("Players:", len(squad))

print("\n========== TEST COMPLETE ==========")
