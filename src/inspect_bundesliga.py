
import pandas as pd
import zipfile
import os

folder = "data/bundesliga_2023_24"

files = [
    "fixtures.csv",
    "standings.csv",
    "players.csv",
    "shots.csv",
    "appearances.csv"
]

print("\n========== TACTIX DATA INSPECTOR ==========")

for filename in files:
    path = os.path.join(folder, filename)

    df = pd.read_csv(path)

    print(f"\n--- {filename.upper()} ---")
    print("Rows:", len(df))
    print("Columns:", list(df.columns))
    print("\nFirst 2 rows:")
    print(df.head(2).to_string(index=False))

zip_path = os.path.join(folder, "details.zip")

print("\n--- DETAILS.ZIP CONTENTS ---")
with zipfile.ZipFile(zip_path, "r") as archive:
    for name in archive.namelist()[:30]:
        print(name)

print("\n========== INSPECTION COMPLETE ==========")
