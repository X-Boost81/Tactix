"""Collect the real 2008/09 Premier League event archive for TACTIX.

Run once while connected to the internet from the TACTIX project folder:
    python tools/collect_premier_league_data.py

Downloads the latest 11footy Premier League SQLite release, extracts only the
2008/09 season tables used by TACTIX, then removes the temporary database.
The resulting CSVs stay in data/premier_league_2008_09 and work offline.
"""
from __future__ import annotations

import json
import lzma
import shutil
import sqlite3
import tempfile
import time
from io import BytesIO
from urllib.parse import quote
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data" / "premier_league_2008_09"
REPO = "fm-devlab/11footy-dataset"
RELEASE_API = f"https://api.github.com/repos/{REPO}/releases/latest"
PLAYER_ARCHIVE_REPO = "imadeddine-belkat/Premier-League-Stats"
PLAYER_ARCHIVE_TREE = f"https://api.github.com/repos/{PLAYER_ARCHIVE_REPO}/git/trees/main?recursive=1"


def fetch_bytes(url: str, accept: str = "*/*") -> bytes:
    request = Request(
        url,
        headers={
            "User-Agent": "TACTIX-school-football-analytics/1.0",
            "Accept": accept,
        },
    )
    with urlopen(request, timeout=90) as response:
        return response.read()


def display_club(name: object) -> str:
    if name is None or pd.isna(name):
        return ""
    aliases = {
        "Manchester United": "Man United",
        "Manchester City": "Man City",
        "Tottenham Hotspur": "Tottenham",
        "West Bromwich Albion": "West Brom",
        "West Ham United": "West Ham",
        "Blackburn Rovers": "Blackburn",
        "Bolton Wanderers": "Bolton",
        "Newcastle United": "Newcastle",
        "Wigan Athletic": "Wigan",
        "Stoke City": "Stoke",
        "Hull City": "Hull",
    }
    value = str(name).strip()
    return aliases.get(value, value)


def read_table(connection: sqlite3.Connection, table: str, query: str) -> pd.DataFrame:
    available = {
        row[0] for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
    }
    if table not in available:
        return pd.DataFrame()
    return pd.read_sql_query(query, connection)



def collect_extended_player_archive() -> dict:
    """Optionally add the 140-metric historical player-season CSV archive."""
    manifest = {"source_repository": f"https://github.com/{PLAYER_ARCHIVE_REPO}", "files_found": 0, "files_downloaded": 0, "rows": 0, "columns": 0}
    try:
        tree = json.loads(fetch_bytes(PLAYER_ARCHIVE_TREE, "application/vnd.github+json"))
        if tree.get("truncated"):
            print("Optional detailed player archive index was truncated; skipping it.")
            return manifest
        matches = []
        for item in tree.get("tree", []):
            path = item.get("path", "")
            parts = path.split("/")
            if "pl_stats" not in parts or "players_stats" not in parts or not path.lower().endswith(".csv"):
                continue
            if Path(path).name.startswith("2008-09_players_stats"):
                matches.append(path)
        manifest["files_found"] = len(matches)
        if not matches:
            print("No optional 2008/09 detailed player-season files were found; using 11footy totals.")
            return manifest

        frames = []
        raw_folder = OUTPUT / "historical_player_archive_0809"
        raw_folder.mkdir(parents=True, exist_ok=True)
        for index, path in enumerate(sorted(matches), start=1):
            parts = path.split("/")
            club_folder = parts[parts.index("pl_stats") + 1]
            club = __import__("re").sub(r"_\d+$", "", club_folder).replace("_", " ").strip()
            raw_url = f"https://raw.githubusercontent.com/{PLAYER_ARCHIVE_REPO}/main/{quote(path, safe='/')}"
            try:
                payload = fetch_bytes(raw_url, "text/csv")
                frame = pd.read_csv(BytesIO(payload), low_memory=False)
                frame["source_club"] = club
                raw_path = raw_folder / f"{club_folder}__{Path(path).name}"
                raw_path.write_bytes(payload)
                frames.append(frame)
                manifest["files_downloaded"] += 1
                print(f"Downloaded detailed player stats: {club}")
            except Exception as exc:
                print(f"Skipped optional player file {path}: {exc}")
            time.sleep(0.10)

        if frames:
            combined = pd.concat(frames, ignore_index=True, sort=False)
            combined.to_csv(OUTPUT / "pl_player_season_stats_0809.csv", index=False)
            manifest["rows"] = int(len(combined))
            manifest["columns"] = int(len(combined.columns))
            print(f"Added {len(combined):,} detailed player-season rows from the optional archive.")
    except Exception as exc:
        print(f"Optional detailed player archive unavailable ({exc}); continuing with 11footy data.")
    return manifest

def main() -> int:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    print("TACTIX | Premier League 2008/09 event-data collector")
    print("Finding the latest 11footy Premier League archive...")

    try:
        release = json.loads(fetch_bytes(RELEASE_API, "application/vnd.github+json"))
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as exc:
        print(f"Could not access the dataset release: {exc}")
        print("Check your internet connection and run this script again.")
        return 1

    assets = release.get("assets", [])
    database_asset = next(
        (asset for asset in assets if asset.get("name", "").lower() == "england.premier-league.db.xz"),
        None,
    )
    if database_asset is None:
        print("The latest release did not contain england.premier-league.db.xz.")
        print("No TACTIX data was changed.")
        return 1
    players_asset = next(
        (asset for asset in assets if asset.get("name", "").lower() == "players.db.xz"),
        None,
    )

    try:
        with tempfile.TemporaryDirectory(prefix="tactix_11footy_") as temp_dir:
            temp_dir = Path(temp_dir)
            compressed_path = temp_dir / "england.premier-league.db.xz"
            database_path = temp_dir / "england.premier-league.db"
            print(f"Downloading {database_asset.get('name')}...")
            compressed_path.write_bytes(fetch_bytes(database_asset["browser_download_url"]))
            print(f"Downloaded {compressed_path.stat().st_size / (1024 * 1024):.1f} MB compressed.")
            print("Unpacking the Premier League database...")
            with lzma.open(compressed_path, "rb") as source, database_path.open("wb") as target:
                shutil.copyfileobj(source, target, length=1024 * 1024)

            players_database_path = None
            if players_asset is not None:
                compressed_players_path = temp_dir / "players.db.xz"
                players_database_path = temp_dir / "players.db"
                print("Downloading the player-name reference database...")
                compressed_players_path.write_bytes(fetch_bytes(players_asset["browser_download_url"]))
                with lzma.open(compressed_players_path, "rb") as source, players_database_path.open("wb") as target:
                    shutil.copyfileobj(source, target, length=1024 * 1024)

            connection = sqlite3.connect(str(database_path))
            try:
                main_tables = {
                    row[0] for row in connection.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'"
                    ).fetchall()
                }
                if "players" in main_tables:
                    players_table = "players"
                elif players_database_path is not None:
                    connection.execute("ATTACH DATABASE ? AS playerdb", (str(players_database_path),))
                    players_table = "playerdb.players"
                else:
                    raise RuntimeError("The release has no players table or players.db.xz reference file.")

                # Season boundaries are used as a fallback if the release's
                # display label changes; competition names keep other cups out.
                matches = read_table(
                    connection,
                    "matches",
                    """SELECT m.*,
                              ht.name AS home_team,
                              at.name AS away_team
                       FROM matches m
                       LEFT JOIN teams ht ON ht.team_id = m.home_team_id
                       LEFT JOIN teams at ON at.team_id = m.away_team_id
                       WHERE lower(coalesce(m.competition_name, '')) LIKE '%premier league%'
                         AND m.local_date >= '2008-07-01'
                         AND m.local_date < '2009-07-01'
                       ORDER BY m.local_date, m.match_id""",
                )
                if matches.empty:
                    matches = read_table(
                        connection,
                        "matches",
                        """SELECT m.*,
                                  ht.name AS home_team,
                                  at.name AS away_team
                           FROM matches m
                           LEFT JOIN teams ht ON ht.team_id = m.home_team_id
                           LEFT JOIN teams at ON at.team_id = m.away_team_id
                           WHERE lower(coalesce(m.league_name, '')) LIKE '%premier league%'
                             AND m.local_date >= '2008-07-01'
                             AND m.local_date < '2009-07-01'
                           ORDER BY m.local_date, m.match_id""",
                    )
                if matches.empty:
                    raise RuntimeError("No Premier League matches were found for the 2008/09 date range.")

                match_ids = matches["match_id"].astype(int).tolist()
                season_ids = sorted(matches["season_id"].dropna().astype(int).unique().tolist())
                match_id_sql = ",".join(str(value) for value in match_ids)
                season_id_sql = ",".join(str(value) for value in season_ids)

                matches["home"] = matches["home_team"].apply(display_club)
                matches["away"] = matches["away_team"].apply(display_club)
                matches["fixture_id"] = matches["match_id"]
                matches["date"] = matches["local_date"]
                matches["score"] = (
                    pd.to_numeric(matches["home_goals"], errors="coerce").fillna(0).astype(int).astype(str)
                    + " - "
                    + pd.to_numeric(matches["away_goals"], errors="coerce").fillna(0).astype(int).astype(str)
                )
                matches.to_csv(OUTPUT / "pl_matches_0809.csv", index=False)

                season_totals = read_table(
                    connection,
                    "player_season_totals",
                    f"""SELECT pst.*,
                               p.name AS player_name,
                               p.short_name,
                               p.usual_position_group AS position,
                               t.name AS club
                        FROM player_season_totals pst
                        LEFT JOIN {players_table} p ON p.player_id = pst.player_id
                        LEFT JOIN teams t ON t.team_id = pst.team_id
                        WHERE pst.season_id IN ({season_id_sql})""",
                )
                if not season_totals.empty:
                    season_totals["club"] = season_totals["club"].apply(display_club)
                season_totals.to_csv(OUTPUT / "pl_player_season_totals_0809.csv", index=False)

                shots = read_table(
                    connection,
                    "shots",
                    f"""SELECT sh.*,
                               p.name AS player,
                               t.name AS club,
                               m.local_date,
                               m.home_team_id,
                               m.away_team_id,
                               CASE WHEN sh.team_id = m.home_team_id THEN 'h'
                                    WHEN sh.team_id = m.away_team_id THEN 'a'
                                    ELSE '' END AS side
                        FROM shots sh
                        JOIN matches m ON m.match_id = sh.match_id
                        LEFT JOIN {players_table} p ON p.player_id = sh.player_id
                        LEFT JOIN teams t ON t.team_id = sh.team_id
                        WHERE sh.match_id IN ({match_id_sql})
                          AND sh.layer = 'tracked'
                        ORDER BY sh.match_id, sh.minute, sh.shot_id""",
                )
                if not shots.empty:
                    shots["club"] = shots["club"].apply(display_club)
                    shots["fixture_id"] = shots["match_id"]
                    shots["x"] = pd.to_numeric(shots["x_m"], errors="coerce") / 105.0
                    shots["y"] = pd.to_numeric(shots["y_m"], errors="coerce") / 68.0
                    shots["understat_xg"] = pd.to_numeric(shots["xg"], errors="coerce")
                    result_map = {
                        "goal": "Goal", "penalty_goal": "Goal", "own_goal": "Goal",
                        "saved": "SavedShot", "saved_shot": "SavedShot", "saved by keeper": "SavedShot",
                        "blocked": "BlockedShot", "blocked_shot": "BlockedShot", "blocked shot": "BlockedShot",
                        "off_target": "MissedShots", "off target": "MissedShots", "missed": "MissedShots",
                        "woodwork": "ShotOnPost", "hit woodwork": "ShotOnPost", "post": "ShotOnPost",
                    }
                    shots["result"] = shots["result"].astype(str).str.casefold().map(result_map).fillna(shots["result"])
                    shots["situation"] = shots.get("situation", "")
                    shots["shot_type"] = shots.get("body_part", "")
                    shots.to_csv(OUTPUT / "pl_shots_0809.csv", index=False)
                else:
                    pd.DataFrame().to_csv(OUTPUT / "pl_shots_0809.csv", index=False)

                player_match_stats = read_table(
                    connection,
                    "player_match_statistics",
                    f"""SELECT pms.*, p.name AS player, t.name AS club,
                               m.local_date, m.home_team_id, m.away_team_id
                        FROM player_match_statistics pms
                        JOIN matches m ON m.match_id = pms.match_id
                        LEFT JOIN {players_table} p ON p.player_id = pms.player_id
                        LEFT JOIN teams t ON t.team_id = pms.team_id
                        WHERE pms.match_id IN ({match_id_sql})""",
                )
                if not player_match_stats.empty:
                    player_match_stats["club"] = player_match_stats["club"].apply(display_club)
                player_match_stats.to_csv(OUTPUT / "pl_player_match_statistics_0809.csv", index=False)

                team_stats = read_table(
                    connection,
                    "match_team_statistics",
                    f"""SELECT mts.*, t.name AS team,
                               m.local_date, m.home_team_id, m.away_team_id,
                               CASE WHEN mts.team_id = m.home_team_id THEN 'h'
                                    WHEN mts.team_id = m.away_team_id THEN 'a'
                                    ELSE '' END AS side
                        FROM match_team_statistics mts
                        JOIN matches m ON m.match_id = mts.match_id
                        LEFT JOIN teams t ON t.team_id = mts.team_id
                        WHERE mts.match_id IN ({match_id_sql})""",
                )
                if not team_stats.empty:
                    team_stats["team"] = team_stats["team"].apply(display_club)
                team_stats.to_csv(OUTPUT / "pl_team_match_statistics_0809.csv", index=False)

                match_players = read_table(
                    connection,
                    "match_players",
                    f"""SELECT mp.*, p.name AS player, t.name AS club,
                               m.local_date
                        FROM match_players mp
                        JOIN matches m ON m.match_id = mp.match_id
                        LEFT JOIN {players_table} p ON p.player_id = mp.player_id
                        LEFT JOIN teams t ON t.team_id = mp.team_id
                        WHERE mp.match_id IN ({match_id_sql})""",
                )
                if not match_players.empty:
                    match_players["club"] = match_players["club"].apply(display_club)
                match_players.to_csv(OUTPUT / "pl_match_players_0809.csv", index=False)

                players = pd.read_sql_query(f"SELECT * FROM {players_table}", connection)
                players.to_csv(OUTPUT / "pl_players_0809.csv", index=False)
            finally:
                connection.close()

        optional_player_archive = collect_extended_player_archive()
        manifest = {
            "source": "11footy football dataset plus optional historical player archive",
            "source_url": "https://github.com/fm-devlab/11footy-dataset",
            "credit": "11footy",
            "license": "CC BY-NC 4.0 (non-commercial use; attribution required)",
            "release_tag": release.get("tag_name"),
            "league_database_asset": database_asset.get("name"),
            "player_reference_asset": players_asset.get("name") if players_asset else None,
            "season": "2008/09",
            "matches": int(len(matches)),
            "player_season_rows": int(len(season_totals)),
            "tracked_shots": int(len(shots)),
            "player_match_rows": int(len(player_match_stats)),
            "team_match_rows": int(len(team_stats)),
            "optional_detailed_player_archive": optional_player_archive,
            "tables": [
                "matches", "player_season_totals", "players", "teams",
                "shots (tracked layer)", "player_match_statistics",
                "match_team_statistics", "match_players",
            ],
            "limitations": [
                "The published schema contains team-level passing totals and player key-pass counts, not individual pass start/end coordinates.",
                "Unknown source values remain blank; no metrics are inferred.",
            ],
        }
        (OUTPUT / "11footy_manifest_0809.json").write_text(
            json.dumps(manifest, indent=2), encoding="utf-8"
        )
        (OUTPUT / "11footy_DATA_CREDIT.txt").write_text(
            "Data source: 11footy football dataset\n"
            "Project: https://github.com/fm-devlab/11footy-dataset\n"
            "Required credit: 11footy\n"
            "License: CC BY-NC 4.0 (non-commercial use; attribution required)\n"
            "TACTIX uses the 2008/09 England Premier League subset.\n"
            "Optional detailed player-season statistics: https://github.com/imadeddine-belkat/Premier-League-Stats (MIT-licensed repository).\n",
            encoding="utf-8",
        )

    except Exception as exc:
        print(f"Collection failed: {exc}")
        print("The existing TACTIX data was left in place.")
        return 1

    print("\nCollection complete:")
    print(f"  Matches: {len(matches):,}")
    print(f"  Player-season rows: {len(season_totals):,}")
    print(f"  Tracked player shots: {len(shots):,}")
    print(f"  Player-match rows: {len(player_match_stats):,}")
    print(f"  Team-match stat rows: {len(team_stats):,}")
    print(f"  Saved to: {OUTPUT}")
    print("Restart TACTIX; the extracted CSVs are local and work offline.")
    if len(matches) != 380:
        print("NOTE: The source returned a match count other than 380; check the manifest before relying on it.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
