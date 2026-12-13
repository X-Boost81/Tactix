
import json
import time
from pathlib import Path
from urllib.request import urlopen
from urllib.error import URLError, HTTPError

BASE = "https://raw.githubusercontent.com/statsbomb/open-data/master/data"

SEASON_DIR = Path(__file__).resolve().parent / "data" / "laliga_2015_16"
MATCHES_FILE = SEASON_DIR / "matches.json"

EVENTS_DIR = SEASON_DIR / "events"
LINEUPS_DIR = SEASON_DIR / "lineups"

EVENTS_DIR.mkdir(parents=True, exist_ok=True)
LINEUPS_DIR.mkdir(parents=True, exist_ok=True)

with open(MATCHES_FILE, "r", encoding="utf-8") as f:
    matches = json.load(f)

print(f"Found {len(matches)} matches.")

for index, match in enumerate(matches, start=1):
    match_id = match["match_id"]

    for data_type, folder in [
        ("events", EVENTS_DIR),
        ("lineups", LINEUPS_DIR),
    ]:
        output_file = folder / f"{match_id}.json"

        if output_file.exists() and output_file.stat().st_size > 0:
            continue

        url = f"{BASE}/{data_type}/{match_id}.json"

        try:
            with urlopen(url, timeout=30) as response:
                content = response.read()

            # Check that the downloaded file is valid JSON
            json.loads(content)

            output_file.write_bytes(content)

        except (URLError, HTTPError, TimeoutError, ValueError) as error:
            print(f"Failed: {data_type}/{match_id}.json — {error}")

    print(f"Processed {index}/{len(matches)} matches")
    time.sleep(0.1)

print("\nDownload process finished!")
print("Events:", EVENTS_DIR)
print("Lineups:", LINEUPS_DIR)
