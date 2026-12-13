TACTIX MULTI-LEAGUE + THEME UPDATE

LATEST DASHBOARD
- dashboard/main_compact.py is the latest full dashboard and has been updated.
- dashboard/main.py is now a small launcher that runs main_compact.py.

RUN FROM THE TACTIX PROJECT ROOT:
    streamlit run dashboard/main.py

DATA FOLDERS
- data/bundesliga_2023_24/       Existing Bundesliga 2023/24 data (preserved)
- data/premier_league_2008_09/   Premier League 2008/09 match CSV
- data/laliga_2015_16/           LaLiga 2015/16 match CSV

WHAT'S INCLUDED
- League tables calculated from the match results for all three competitions.
- Club Intelligence for all three competitions.
- Match Analysis for all three competitions, including the match statistics present in each CSV.
- PHANTOM is the default theme.
- TACTIX ORIGINAL is black and gold.
- INFERNO is black and red.
- MONOCHROME is black and white.
- NEBULA has been removed.

DATA LIMITATIONS
The Premier League and LaLiga CSVs contain match-level results/statistics (380 matches each),
not player-level season statistics, shot coordinates, xG, or event timelines. Therefore:
- Player Analysis remains available for Bundesliga 2023/24 only.
- Historical leagues show match results and available stats (shots, shots on target, fouls,
  corners, yellow cards, red cards); unavailable metrics are not fabricated.
- Historical leagues do not show shot maps or event/player-contribution timelines.

The existing Bundesliga data folder has been retained unchanged.
