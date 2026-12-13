# TACTIX — Premier League 2008/09 data collection

Run this once while connected to the internet, from the TACTIX project folder:

```powershell
python tools/collect_premier_league_data.py
```

The collector downloads the latest 11footy England Premier League database, extracts the 2008/09 season, and saves local CSV files in this folder. It also attempts to add the optional detailed player-season archive from Premier-League-Stats. Restart Streamlit after collection. The app reads the saved CSVs locally, so the exhibition version does not need Wi-Fi.

## Data included

- Player season totals and player-match statistics
- Tracked individual shots, including pitch coordinates and the source xG value
- Match-level team statistics, including team passes, accurate passes, crosses, long balls, tackles, interceptions, clearances and saves
- Match results and player appearances/line-ups
- Optional extended player season metrics when the secondary archive is reachable

## Important coverage limits

- The 11footy source contains individual shot coordinates, so player and match shot maps can be drawn.
- It provides team-level passing totals and individual key-pass counts, but not player-level pass start/end coordinates. TACTIX therefore does not fabricate individual pass maps.
- Individual passing/defensive totals are populated only when the optional detailed player archive provides those fields.
- Unknown values stay blank. The collector does not manufacture xG, passes, tackles or saves.

## Attribution and licence

- 11footy dataset: https://github.com/fm-devlab/11footy-dataset — credit **11footy**; dataset licence **CC BY-NC 4.0** (non-commercial use with attribution).
- Optional historical player archive: https://github.com/imadeddine-belkat/Premier-League-Stats — repository distributed under MIT; underlying sports data remains subject to its source terms.

This is an educational, non-commercial school project. Keep the generated `11footy_DATA_CREDIT.txt` and `11footy_manifest_0809.json` with the collected data.
