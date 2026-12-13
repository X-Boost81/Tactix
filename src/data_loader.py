
import pandas as pd
import zipfile
import os
import re
import unicodedata
import ast
from io import BytesIO

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA_FOLDER = os.path.join(PROJECT_ROOT, "data", "bundesliga_2023_24")


def normalize_player_name(name):
    if pd.isna(name):
        return ""

    name = str(name).strip()

    special_characters = {
        "ø": "o", "Ø": "O",
        "ł": "l", "Ł": "L",
        "đ": "d", "Đ": "D",
        "ð": "d", "Ð": "D",
        "þ": "th", "Þ": "Th",
        "æ": "ae", "Æ": "Ae",
        "œ": "oe", "Œ": "Oe"
    }

    name = "".join(
        special_characters.get(char, char)
        for char in name
    )

    name = unicodedata.normalize("NFKD", name)

    name = "".join(
        char for char in name
        if not unicodedata.combining(char)
    )

    name = name.lower()
    name = re.sub(r"[^a-z0-9]+", " ", name)
    name = re.sub(r"\s+", " ", name).strip()

    return name


# Verified FBref name -> Understat name aliases
PLAYER_ALIASES = {
    "junior dina ebimbe": "eric junior dina ebimbe",
    "eren dinkci": "eren sami dinkci",
    "dion drena beljo": "dion beljo",
    "elif elmas": "eljif elmas",
    "ohis felix uduokhai": "felix uduokhai",
    "jamie gittens": "jamie bynoe gittens",
    "lee jae sung": "jae sung lee",
    "paul jaeckel": "paul jackel",
    "noah mbamba": "noah mbamba muanda",
    "phillipp mwene": "philipp mwene",
    "nathan n goumou": "nathan n goumou minpol",
    "finn ole becker": "finn becker",
    "willian pacho": "william pacho",
    "matteo perez vinlof": "matteo vinlof",
    "grant ranos": "grant leon ranos",
    "gio reyna": "giovanni reyna",
    "dayot upamecano": "dayotchanculle upamecano",
    "josha vagnoman": "joshua vagnoman",
    "luca waldschmidt": "gian luca waldschmidt",
    "jeong woo yeong": "woo yeong jeong",
    "rafael borre": "santos borre",
    "silas katompa": "silas wamangituka",
    "manu kone": "kouadio kone",
    "jordan pefok": "jordan siebatcheu",
    "ridle baku": "bote baku"
}


def get_player_match_key(name):
    normalized = normalize_player_name(name)
    return PLAYER_ALIASES.get(normalized, normalized)


def load_fbref_data(filename):
    path = os.path.join(DATA_FOLDER, filename)

    if not os.path.exists(path):
        raise FileNotFoundError(
            f"FBref dataset not found: {path}"
        )

    df = pd.read_csv(path, header=1)

    df = df.drop(
        columns=["Matches", "-9999"],
        errors="ignore"
    )

    df = df.dropna(how="all")

    if "Player" in df.columns:
        df["player_match_key"] = (
            df["Player"].apply(get_player_match_key)
        )

    return df


def load_bundesliga_data():
    data = {}

    # Understat main datasets
    files = [
        "standings",
        "fixtures",
        "players",
        "shots",
        "appearances"
    ]

    for name in files:
        path = os.path.join(
            DATA_FOLDER,
            f"{name}.csv"
        )
        data[name] = pd.read_csv(path)

    # Understat player matching keys
    data["players"]["player_match_key"] = (
        data["players"]["player"].apply(
            normalize_player_name
        )
    )

    # Understat additional datasets
    zip_path = os.path.join(DATA_FOLDER, "details.zip")

    with zipfile.ZipFile(zip_path, "r") as archive:
        extra_files = [
            "team-match-logs.csv",
            "match-events.csv",
            "match-statistics.csv",
            "club-shot-breakdowns.csv",
            "player-shot-breakdowns.csv",
            "player-positions.csv",
            "player-match-histories.csv"
        ]

        for filename in extra_files:
            with archive.open(filename) as file:
                df = pd.read_csv(BytesIO(file.read()))

                key = filename.replace(".csv", "")
                data[key] = df

    # FBref datasets
    data["goalkeeping"] = load_fbref_data("goalkeeping.csv")
    data["defense"] = load_fbref_data("defense.csv")
    data["passing"] = load_fbref_data("passing.csv")

    # Optional StatsBomb event exports power genuine Bundesliga location maps.
    # The collector writes these once; the exhibition app then runs offline.
    def read_optional(name):
        path = os.path.join(DATA_FOLDER, name)
        return pd.read_csv(path, low_memory=False) if os.path.exists(path) else pd.DataFrame()

    data["map_shots"] = read_optional("statsbomb_shots.csv")
    if not data["map_shots"].empty:
        data["map_shots"]["player_match_key"] = data["map_shots"]["player"].apply(normalize_player_name)
    data["map_passing"] = read_optional("statsbomb_passing.csv")
    data["map_defense"] = read_optional("statsbomb_defense.csv")
    data["map_goalkeeping"] = read_optional("statsbomb_goalkeeping.csv")
    return data


# Historical competition configuration. LaLiga is enriched with StatsBomb
# event and lineup exports; the Premier League 2008/09 CSV remains match-level only.
HISTORICAL_LEAGUES = {
    "Premier League": {
        "folder": os.path.join(PROJECT_ROOT, "data", "premier_league_2008_09"),
        "file": "season-0809.csv",
        "season": "2008/09",
    },
    "La Liga": {
        "folder": os.path.join(PROJECT_ROOT, "data", "laliga_2015_16"),
        "file": "season-1516.csv",
        "season": "2015/16",
    },
}


def _build_standings_from_results(matches):
    """Build a standard league table from historical home/away results."""
    clubs = sorted(set(matches["HomeTeam"].dropna()) | set(matches["AwayTeam"].dropna()))
    rows = {club: {"club": club, "played": 0, "won": 0, "drawn": 0,
                   "lost": 0, "gf": 0, "ga": 0, "points": 0,
                   "xg": float("nan"), "xga": float("nan"),
                   "xpts": float("nan")} for club in clubs}

    for _, match in matches.iterrows():
        home, away = str(match["HomeTeam"]), str(match["AwayTeam"])
        hg, ag = int(match["FTHG"]), int(match["FTAG"])
        for club, scored, conceded in ((home, hg, ag), (away, ag, hg)):
            rows[club]["played"] += 1
            rows[club]["gf"] += scored
            rows[club]["ga"] += conceded
        if hg > ag:
            rows[home]["won"] += 1; rows[home]["points"] += 3
            rows[away]["lost"] += 1
        elif hg < ag:
            rows[away]["won"] += 1; rows[away]["points"] += 3
            rows[home]["lost"] += 1
        else:
            rows[home]["drawn"] += 1; rows[away]["drawn"] += 1
            rows[home]["points"] += 1; rows[away]["points"] += 1

    table = pd.DataFrame(rows.values())
    table["gd"] = table["gf"] - table["ga"]
    return table.sort_values(
        ["points", "gd", "gf", "club"],
        ascending=[False, False, False, True]
    ).reset_index(drop=True)


def _statsbomb_position(value):
    text = str(value or "").lower()
    if "goalkeeper" in text:
        return "GK"
    if any(word in text for word in ["back", "defender", "centre back", "center back"]):
        return "D"
    if "midfield" in text or "wing" in text and "back" not in text:
        return "M"
    if any(word in text for word in ["forward", "striker", "attacking"]):
        return "F"
    return ""


def _parse_statsbomb_location(value):
    try:
        parsed = ast.literal_eval(value) if isinstance(value, str) else value
        if isinstance(parsed, (list, tuple)) and len(parsed) >= 2:
            return float(parsed[0]), float(parsed[1])
    except (ValueError, SyntaxError, TypeError):
        pass
    return float("nan"), float("nan")


def _load_laliga_statsbomb(folder, fixtures):
    """Adapt the La Liga StatsBomb event exports to TACTIX's shared schemas."""
    def read(name):
        path = os.path.join(folder, name)
        return pd.read_csv(path) if os.path.exists(path) else pd.DataFrame()

    raw_shots = read("shots.csv")
    raw_passes = read("passing.csv")
    raw_defense = read("defense.csv")
    raw_gk = read("goalkeeping.csv")
    raw_players = read("players.csv")
    raw_apps = read("appearances.csv")
    team_stats = read("team_stats.csv")

    fixture_lookup = fixtures.set_index("fixture_id")[["home", "away"]].to_dict("index")

    # Standardize shot records for the existing match and player shot-map components.
    shot_rows = raw_shots.copy()
    if not shot_rows.empty:
        shot_rows["fixture_id"] = pd.to_numeric(shot_rows["match_id"], errors="coerce")
        locations = shot_rows["location"].apply(_parse_statsbomb_location)
        shot_rows["x"] = locations.apply(lambda point: point[0] / 120 if pd.notna(point[0]) else float("nan"))
        shot_rows["y"] = locations.apply(lambda point: point[1] / 80 if pd.notna(point[1]) else float("nan"))
        shot_rows["understat_xg"] = pd.to_numeric(shot_rows["xg"], errors="coerce")
        outcome_map = {
            "Goal": "Goal", "Saved": "SavedShot", "Saved Off Target": "SavedShot",
            "Saved to Post": "SavedShot", "Blocked": "BlockedShot",
            "Off T": "MissedShots", "Wayward": "MissedShots", "Post": "ShotOnPost"
        }
        shot_rows["result"] = shot_rows["outcome"].map(outcome_map).fillna("MissedShots")
        shot_rows["situation"] = shot_rows["shot_type"].fillna("Unknown")
        shot_rows["shot_type"] = shot_rows["body_part"].fillna("Unknown")
        shot_rows["side"] = shot_rows.apply(
            lambda row: "h" if fixture_lookup.get(row["fixture_id"], {}).get("home") == row.get("team")
            else ("a" if fixture_lookup.get(row["fixture_id"], {}).get("away") == row.get("team") else ""),
            axis=1
        )
        shot_rows["shot_id"] = shot_rows["event_id"]
        shot_rows = shot_rows[[
            "shot_id", "fixture_id", "player_id", "player", "team", "side",
            "x", "y", "understat_xg", "result", "minute", "situation", "shot_type"
        ]].copy()
    else:
        shot_rows = pd.DataFrame(columns=[
            "shot_id", "fixture_id", "player_id", "player", "team", "side",
            "x", "y", "understat_xg", "result", "minute", "situation", "shot_type"
        ])

    # Recalculate fixture xG from the supplied shot-event xG values.
    if not shot_rows.empty:
        xg_by_side = shot_rows.pivot_table(
            index="fixture_id", columns="side", values="understat_xg", aggfunc="sum"
        )
    else:
        xg_by_side = pd.DataFrame()
    fixtures = fixtures.copy()
    fixtures["home_xg"] = fixtures["fixture_id"].map(xg_by_side["h"] if "h" in xg_by_side else {})
    fixtures["away_xg"] = fixtures["fixture_id"].map(xg_by_side["a"] if "a" in xg_by_side else {})

    # Match-level event statistics: only values represented in the event exports are populated.
    match_stat_rows = []
    for fixture in fixtures.itertuples(index=False):
        mid = fixture.fixture_id
        row = {"fixture_id": mid}
        for side, team in [("h", fixture.home), ("a", fixture.away)]:
            subset = shot_rows[(shot_rows["fixture_id"] == mid) & (shot_rows["side"] == side)]
            row[f"{ 'home' if side == 'h' else 'away'}_shots"] = len(subset)
            row[f"{ 'home' if side == 'h' else 'away'}_shots_on_target"] = int(subset["result"].isin(["Goal", "SavedShot"]).sum())
            row[f"{ 'home' if side == 'h' else 'away'}_deep"] = float("nan")
            row[f"{ 'home' if side == 'h' else 'away'}_ppda"] = float("nan")
            if not raw_defense.empty:
                fouls = raw_defense[(raw_defense["match_id"] == mid) & (raw_defense["team"] == team) & (raw_defense["action"] == "Foul Committed")]
                row[f"{ 'home' if side == 'h' else 'away'}_fouls"] = len(fouls)
            else:
                row[f"{ 'home' if side == 'h' else 'away'}_fouls"] = float("nan")
            for metric in ["corners", "yellows", "reds"]:
                row[f"{ 'home' if side == 'h' else 'away'}_{metric}"] = float("nan")
        match_stat_rows.append(row)
    match_statistics = pd.DataFrame(match_stat_rows)

    # Enriched match metrics are precomputed from the full StatsBomb event feed.
    advanced_match_stats = read("advanced_match_stats.csv")
    if not advanced_match_stats.empty:
        advanced_match_stats["fixture_id"] = pd.to_numeric(
            advanced_match_stats["fixture_id"], errors="coerce"
        )
        match_statistics = match_statistics.drop(
            columns=[c for c in advanced_match_stats.columns
                     if c != "fixture_id" and c in match_statistics.columns],
            errors="ignore"
        ).merge(advanced_match_stats, on="fixture_id", how="left")

    # Use the complete event timeline, including goals, cards and substitutions.
    goal_events = []
    if not shot_rows.empty:
        goals = shot_rows[shot_rows["result"] == "Goal"].copy()
        for fixture_id, group in goals.groupby("fixture_id"):
            group = group.sort_values("minute")
            home_score = away_score = 0
            for _, goal in group.iterrows():
                side = goal["side"]
                if side == "h":
                    home_score += 1
                elif side == "a":
                    away_score += 1
                goal_events.append({
                    "fixture_id": fixture_id,
                    "minute": goal["minute"],
                    "event_type": "goal",
                    "team_side": "home" if side == "h" else "away",
                    "player": goal["player"],
                    "score": f"{home_score}-{away_score}"
                })
    match_events = pd.DataFrame(goal_events, columns=[
        "fixture_id", "minute", "event_type", "team_side", "player", "score"
    ])
    advanced_match_events = read("advanced_match_events.csv")
    if not advanced_match_events.empty:
        match_events = advanced_match_events

    # Build the shared player schema from the processed exports. The enriched
    # StatsBomb player file below replaces baseline gaps with values derived from
    # the full event and lineup records.
    if not raw_apps.empty and not raw_players.empty:
        player_base = raw_players.drop_duplicates("player_id", keep="last").copy()
        app_columns = ["player_id", "player", "squad"]
        apps = raw_apps[app_columns].drop_duplicates().rename(columns={"squad": "club"})
        # Baseline roster appearance counts. The enriched lineup intervals below
        # replace this with actual on-pitch appearances and recorded minutes.
        if "match_id" in raw_apps.columns:
            appearance_counts = (
                raw_apps.groupby(["player_id", "squad"])["match_id"]
                .nunique().reset_index(name="appearances")
                .rename(columns={"squad": "club"})
            )
        else:
            appearance_counts = (
                raw_apps.groupby(["player_id", "squad"]).size()
                .reset_index(name="appearances")
                .rename(columns={"squad": "club"})
            )
        apps = apps.merge(appearance_counts, on=["player_id", "club"], how="left")
        player_data = apps.merge(
            player_base[["player_id", "nation", "pos"]], on="player_id", how="left"
        )
        player_data["position"] = player_data["pos"].apply(_statsbomb_position)
        player_data["minutes"] = float("nan")
        for col in ["goals", "shots", "xg", "assists", "key_passes", "non_penalty_goals",
                    "pass_Cmp", "pass_Att", "pass_Cmp%", "pass_KP", "pass_PrgDist",
                    "def_Tkl", "def_TklW", "def_Int", "def_Clr", "def_Blocks",
                    "gk_Saves", "gk_Save%", "gk_CS", "gk_GA", "gk_PKsv"]:
            player_data[col] = float("nan")

        def aggregate_by_player(source, group_cols, values):
            if source.empty:
                return pd.DataFrame(columns=group_cols + values)
            return source.groupby(group_cols, dropna=False).agg(**{
                name: (column, operation) for name, column, operation in values
            }).reset_index()

        if not raw_shots.empty:
            rs = raw_shots.copy()
            rs["xg"] = pd.to_numeric(rs["xg"], errors="coerce").fillna(0)
            rs["is_goal"] = (rs["outcome"] == "Goal").astype(int)
            shot_agg = rs.groupby(["player_id", "team"], dropna=False).agg(
                shots=("event_id", "count"), goals=("is_goal", "sum"), xg=("xg", "sum")
            ).reset_index().rename(columns={"team": "club"})
            player_data = player_data.drop(columns=["shots", "goals", "xg"]).merge(
                shot_agg, on=["player_id", "club"], how="left"
            )

        if not raw_passes.empty:
            rp = raw_passes.copy()
            rp["completed"] = rp["outcome"].isna().astype(int)
            rp["length"] = pd.to_numeric(rp["length"], errors="coerce")
            pass_agg = rp.groupby(["player_id", "team"], dropna=False).agg(
                pass_Att=("event_id", "count"), pass_Cmp=("completed", "sum"),
                pass_PrgDist=("length", "sum")
            ).reset_index().rename(columns={"team": "club"})
            pass_agg["pass_Cmp%"] = (pass_agg["pass_Cmp"] / pass_agg["pass_Att"] * 100).round(2)
            player_data = player_data.drop(columns=["pass_Cmp", "pass_Att", "pass_Cmp%", "pass_PrgDist"]).merge(
                pass_agg, on=["player_id", "club"], how="left"
            )

        if not raw_defense.empty:
            rd = raw_defense.copy()
            rd["tackle"] = ((rd["action"] == "Duel") & (rd["detail_type"] == "Tackle")).astype(int)
            rd["tackle_won"] = ((rd["tackle"] == 1) & (rd["outcome"] == "Won")).astype(int)
            rd["interception"] = (rd["action"] == "Interception").astype(int)
            rd["clearance"] = (rd["action"] == "Clearance").astype(int)
            rd["block"] = (rd["action"] == "Block").astype(int)
            def_agg = rd.groupby(["player_id", "team"], dropna=False).agg(
                def_Tkl=("tackle", "sum"), def_TklW=("tackle_won", "sum"),
                def_Int=("interception", "sum"), def_Clr=("clearance", "sum"),
                def_Blocks=("block", "sum")
            ).reset_index().rename(columns={"team": "club"})
            player_data = player_data.drop(columns=["def_Tkl", "def_TklW", "def_Int", "def_Clr", "def_Blocks"]).merge(
                def_agg, on=["player_id", "club"], how="left"
            )

        if not raw_gk.empty:
            rg = raw_gk.copy()
            rg["save"] = rg["action"].isin(["Shot Saved", "Shot Saved Off Target", "Shot Saved to Post", "Penalty Saved", "Save"]).astype(int)
            rg["conceded"] = (rg["action"] == "Goal Conceded").astype(int)
            gk_agg = rg.groupby(["player", "team"], dropna=False).agg(
                gk_Saves=("save", "sum"), gk_GA=("conceded", "sum"),
                gk_Faced=("action", lambda values: int((values == "Shot Faced").sum()))
            ).reset_index().rename(columns={"team": "club"})
            gk_agg["gk_Save%"] = (gk_agg["gk_Saves"] / gk_agg["gk_Faced"] * 100).round(2).where(gk_agg["gk_Faced"] > 0)
            player_data = player_data.drop(columns=["gk_Saves", "gk_Save%", "gk_GA"]).merge(
                gk_agg[["player", "club", "gk_Saves", "gk_Save%", "gk_GA"]],
                on=["player", "club"], how="left"
            )
        player_data["assists"] = float("nan")
        player_data["key_passes"] = float("nan")
        player_data["gk_CS"] = float("nan")
        player_data["gk_PKsv"] = float("nan")
        player_data["non_penalty_goals"] = player_data["goals"]

        # Fill statistics that are available in the raw StatsBomb event and lineup
        # JSON files (minutes, assists, key passes, cards, clean sheets, penalty
        # saves and expected assists) without estimating unsupported metrics.
        advanced_players = read("advanced_player_stats.csv")
        if not advanced_players.empty:
            player_data["player_id"] = player_data["player_id"].astype(str)
            advanced_players["player_id"] = advanced_players["player_id"].astype(str)
            advanced_columns = [
                column for column in advanced_players.columns
                if column not in {"player_id", "player", "club"}
            ]
            player_data = player_data.drop(
                columns=[column for column in advanced_columns
                         if column in player_data.columns],
                errors="ignore"
            ).merge(
                advanced_players[["player_id", "club"] + advanced_columns],
                on=["player_id", "club"],
                how="left"
            )
        player_data["player_id"] = player_data["player_id"].astype(str)
    else:
        player_data = pd.DataFrame()

    # Season standings from the StatsBomb-derived team aggregate file.
    if not team_stats.empty:
        standings = team_stats.rename(columns={
            "team": "club", "matches_played": "played", "wins": "won",
            "draws": "drawn", "losses": "lost", "goals_for": "gf",
            "goals_against": "ga", "goal_difference": "gd"
        }).copy()
        standings["xga"] = float("nan")
        standings["xpts"] = float("nan")
        standings = standings.sort_values(
            ["points", "gd", "gf", "club"],
            ascending=[False, False, False, True]
        ).reset_index(drop=True)
    else:
        standings = pd.DataFrame()

    advanced_team_logs = read("advanced_team_match_logs.csv")
    advanced_player_positions = read("advanced_player_positions.csv")
    if not advanced_team_logs.empty:
        advanced_team_logs["fixture_id"] = pd.to_numeric(
            advanced_team_logs["fixture_id"], errors="coerce"
        )
        # xGA is recoverable by summing the opponent's StatsBomb shot xG
        # from each match. Expected points are not inferred.
        if "xGA" in advanced_team_logs.columns and not standings.empty:
            xga_by_club = advanced_team_logs.groupby("club")["xGA"].sum()
            standings["xga"] = standings["club"].map(xga_by_club)
    if not advanced_player_positions.empty:
        advanced_player_positions["player_id"] = advanced_player_positions["player_id"].astype(str)

    return {
        "standings": standings,
        "players": player_data,
        "shots": shot_rows,
        "match-statistics": match_statistics,
        "match-events": match_events,
        "team-match-logs": advanced_team_logs,
        "player-positions": advanced_player_positions,
        "goalkeeping": raw_gk,
        "defense": raw_defense,
        "passing": raw_passes,
        "team_stats": team_stats,
    }



def _pl_archive_token(value):
    """Normalize source field names for tolerant historical-stat mapping."""
    value = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", str(value))
    return re.sub(r"[^a-z0-9]+", "", value.casefold())


def _pl_archive_club_key(value):
    """Match the archive's club labels to TACTIX's 2008/09 club labels."""
    if pd.isna(value):
        return ""
    value = str(value).strip().replace("_", " ")
    value = re.sub(r"\s+\d+$", "", value)
    key = normalize_player_name(value)
    aliases = {
        "manchester united": "man united",
        "manchester city": "man city",
        "tottenham hotspur": "tottenham",
        "west bromwich albion": "west brom",
        "west ham united": "west ham",
        "blackburn rovers": "blackburn",
        "bolton wanderers": "bolton",
        "newcastle united": "newcastle",
        "wigan athletic": "wigan",
        "stoke city": "stoke",
        "hull city": "hull",
    }
    return aliases.get(key, key)




def _read_csv_if_nonempty(path, **kwargs):
    """Read an optional downloaded CSV safely; failed downloads may leave 0-byte files."""
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        return pd.DataFrame()
    try:
        return pd.read_csv(path, **kwargs)
    except pd.errors.EmptyDataError:
        return pd.DataFrame()


def _load_premier_archive_players(folder):
    """Load and normalize the downloaded 2008/09 player-season archive.

    The raw archive is retained separately. Only fields that can be matched to
    a real source column are populated; missing metrics remain NaN.
    """
    path = os.path.join(folder, "pl_player_season_stats_0809.csv")
    if not os.path.exists(path):
        return pd.DataFrame(), pd.DataFrame()

    source = _read_csv_if_nonempty(path, low_memory=False)
    if source.empty:
        return pd.DataFrame(), pd.DataFrame()

    name_candidates = ["player", "playername", "name", "fullname", "displayname"]
    club_candidates = ["club", "team", "teamname", "clubname", "squad", "sourceclub"]
    tokens = {_pl_archive_token(column): column for column in source.columns}

    name_column = next((tokens[name] for name in name_candidates if name in tokens), None)
    club_column = next((tokens[name] for name in club_candidates if name in tokens), None)
    if name_column is None:
        raise ValueError(
            "Premier League archive player file has no recognised player-name column. "
            f"Available columns: {list(source.columns)[:20]}"
        )
    if club_column is None and "source_club" in source.columns:
        club_column = "source_club"
    if club_column is None:
        raise ValueError("Premier League archive player file has no recognised club column.")

    source = source.copy()
    source["player_match_key"] = source[name_column].apply(normalize_player_name)
    source["club_key"] = source[club_column].apply(_pl_archive_club_key)

    metric_aliases = {
        "shots": ["shots", "totalshots", "shotsattempted", "totalshotsattempted"],
        "shots_on_target": ["shotsontarget", "ontargetshots", "totalshotsontarget"],
        "key_passes": ["keypasses"],
        "pass_Att": ["passes", "totalpasses", "passesattempted", "passattempts"],
        "pass_Cmp": ["accuratepasses", "passescompleted", "successfulpasses", "completedpasses"],
        "pass_Cmp%": ["passcompletion", "passaccuracy", "passcompletionpercentage", "accuratepasspercentage"],
        "pass_KP": ["keypasses"],
        "progressive_passes": ["progressivepasses", "progressivepass"],
        "pass_PrgDist": ["progressivepassdistance", "progressivepassingdistance"],
        "crosses": ["crosses", "totalcrosses"],
        "through_balls": ["throughballs"],
        "accurate_long_balls": ["accuratelongballs", "longballsaccurate"],
        "big_chances_created": ["bigchancescreated"],
        "big_chances_missed": ["bigchancesmissed"],
        "headed_goals": ["headedgoals"],
        "right_foot_goals": ["goalswithrightfoot", "rightfootgoals"],
        "left_foot_goals": ["goalswithleftfoot", "leftfootgoals"],
        "penalties_scored": ["penaltiesscored", "penalties"],
        "freekicks_scored": ["freekicksscored", "freekickgoals"],
        "hit_woodwork": ["hitwoodwork"],
        "def_Tkl": ["tackles", "tacklesmade", "totaltackles"],
        "def_TklW": ["tackleswon", "successfultackles"],
        "def_Int": ["interceptions"],
        "def_Clr": ["clearances"],
        "def_Blocks": ["blocks", "blockedshots"],
        "gk_Saves": ["saves", "goalkeepersaves"],
        "gk_Save%": ["savepercentage", "savepercent", "savepct"],
        "gk_GA": ["goalsconceded"],
        "gk_PKsv": ["penaltiessaved", "penaltysaves"],
        "fouls": ["fouls"],
        "offsides": ["offsides"],
        "recoveries": ["recoveries"],
        "duels_won": ["duelswon"],
        "aerial_battles_won": ["aerialbattleswon"],
    }

    mapped = source[["player_match_key", "club_key"]].copy()
    mapped_columns = []
    for target, aliases in metric_aliases.items():
        source_column = next((tokens[a] for a in aliases if a in tokens), None)
        if source_column is None:
            continue
        values = source[source_column]
        if values.dtype == object:
            values = values.astype(str).str.replace(",", "", regex=False).str.replace("%", "", regex=False)
        mapped[target] = pd.to_numeric(values, errors="coerce")
        mapped_columns.append(target)

    if not mapped_columns:
        return source, pd.DataFrame(columns=["player_match_key", "club_key"])

    mean_columns = {"pass_Cmp%", "gk_Save%"}
    aggregation = {
        column: ("mean" if column in mean_columns else lambda values: values.sum(min_count=1))
        for column in mapped_columns
    }
    mapped = mapped.groupby(["player_match_key", "club_key"], as_index=False).agg(aggregation)
    return source, mapped


def _load_11footy_player_totals(folder):
    """Read the local 11footy 2008/09 player-season totals, if collected."""
    path = os.path.join(folder, "pl_player_season_totals_0809.csv")
    if not os.path.exists(path):
        return pd.DataFrame()
    archive = _read_csv_if_nonempty(path, low_memory=False)
    if archive.empty or "player_name" not in archive.columns:
        return pd.DataFrame()

    archive = archive.copy()
    short_names = archive["short_name"] if "short_name" in archive.columns else pd.Series("", index=archive.index)
    archive["player"] = archive["player_name"].fillna(short_names)
    archive["club"] = archive["club"].fillna("") if "club" in archive.columns else pd.Series("", index=archive.index)
    position_values = archive["position"] if "position" in archive.columns else pd.Series("", index=archive.index)
    archive["position"] = position_values.fillna("").astype(str).str.casefold().map({
        "g": "GK", "gk": "GK", "goalkeeper": "GK",
        "d": "D", "df": "D", "defender": "D", "defence": "D", "defense": "D",
        "m": "M", "mf": "M", "midfielder": "M", "midfield": "M",
        "f": "F", "fw": "F", "forward": "F", "attacker": "F",
    }).fillna("")
    archive["player_match_key"] = archive["player"].apply(normalize_player_name)
    archive["club_key"] = archive["club"].apply(_pl_archive_club_key)
    archive["archive_player_id"] = archive.get("player_id", pd.Series(index=archive.index, dtype="object")).astype(str)

    source_to_target = {
        "shots": "shots",
        "shots_on_target": "shots_on_target",
        "key_passes": "key_passes",
        "fouls_committed": "fouls_committed",
        "fouls_suffered": "fouls_suffered",
        "yellow_cards": "yellow_cards",
        "red_cards": "red_cards",
        "saves": "gk_Saves",
        "goals_conceded": "gk_GA",
        "penalties_scored": "penalties_scored",
        "own_goals": "own_goals",
        "attempts": "attempts",
        "attempts_on_target": "attempts_on_target",
        "starts": "starts",
        "appearances": "appearances",
        "minutes": "minutes",
        "goals": "goals",
        "assists": "assists",
    }
    mapped = archive[["player_match_key", "club_key", "player", "club", "position", "archive_player_id"]].copy()
    mapped_columns = []
    for source_column, target_column in source_to_target.items():
        if source_column not in archive.columns:
            continue
        mapped[target_column] = pd.to_numeric(archive[source_column], errors="coerce")
        mapped_columns.append(target_column)

    if not mapped_columns:
        return pd.DataFrame()

    # The source has one row per player/team/season. If a duplicate exists,
    # combine count totals and retain a known position/name.
    aggregation = {column: lambda values: values.sum(min_count=1) for column in mapped_columns}
    aggregation.update({
        "player": "first", "club": "first", "position": "first",
        "archive_player_id": "first",
    })
    mapped = mapped.groupby(["player_match_key", "club_key"], as_index=False).agg(aggregation)
    return mapped


def _merge_11footy_player_totals(base_players, folder):
    """Enrich and, where needed, append player/team rows from 11footy."""
    archive = _load_11footy_player_totals(folder)
    if archive.empty:
        return base_players, False

    base = base_players.copy()
    if "player_match_key" not in base.columns:
        base["player_match_key"] = base["player"].apply(normalize_player_name)
    base["club_key"] = base["club"].apply(_pl_archive_club_key)

    keys = ["player_match_key", "club_key"]
    existing = set(zip(base["player_match_key"], base["club_key"]))
    missing = archive[
        ~archive.apply(lambda row: (row["player_match_key"], row["club_key"]) in existing, axis=1)
    ].copy()

    if not missing.empty:
        additions = pd.DataFrame(index=missing.index, columns=base.columns)
        additions["season"] = "2008–09"
        additions["player_id"] = missing["archive_player_id"].astype(str)
        additions["player"] = missing["player"]
        additions["position"] = missing["position"]
        additions["club"] = missing["club"]
        additions["player_match_key"] = missing["player_match_key"]
        additions["club_key"] = missing["club_key"]
        for column in ["appearances", "minutes", "goals", "assists", "yellow_cards", "red_cards"]:
            if column in missing.columns:
                additions[column] = missing[column]
        base = pd.concat([base, additions], ignore_index=True, sort=False)

    merge_columns = [column for column in archive.columns if column not in keys]
    base = base.merge(
        archive[keys + merge_columns],
        on=keys,
        how="left",
        suffixes=("", "_11footy"),
    )
    for column in merge_columns:
        source_column = f"{column}_11footy"
        if source_column not in base.columns:
            continue
        if column in base.columns:
            base[column] = base[column].where(base[column].notna(), base[source_column])
        else:
            base.rename(columns={source_column: column}, inplace=True)
        if source_column in base.columns:
            base.drop(columns=[source_column], inplace=True)

    # Shared interface aliases for the radar and player profile.
    if "key_passes" in base.columns:
        base["pass_KP"] = base.get("pass_KP", pd.Series(index=base.index, dtype="float64")).combine_first(base["key_passes"])
    if "shots_on_target" in base.columns:
        base["shots_on_target"] = pd.to_numeric(base["shots_on_target"], errors="coerce")
    if "penalties_scored" in base.columns and "goals" in base.columns:
        base["non_penalty_goals"] = (
            pd.to_numeric(base["goals"], errors="coerce")
            - pd.to_numeric(base["penalties_scored"], errors="coerce")
        ).clip(lower=0)
    base.drop(columns=["club_key"], errors="ignore", inplace=True)
    return base, True



def _merge_11footy_shot_totals(players, shots):
    """Add player xG and shot totals directly from tracked 11footy shots."""
    if players.empty or shots.empty or "player_match_key" not in shots.columns:
        return players
    required = {"player_match_key", "club", "understat_xg"}
    if not required.issubset(shots.columns):
        return players
    source = shots.copy()
    source["club_key"] = source["club"].apply(_pl_archive_club_key)
    source["understat_xg"] = pd.to_numeric(source["understat_xg"], errors="coerce")
    source = source[source["player_match_key"].astype(str).str.len() > 0]
    if source.empty:
        return players
    source["is_non_penalty"] = (
        pd.to_numeric(source.get("is_penalty", 0), errors="coerce").fillna(0).eq(0)
        if isinstance(source.get("is_penalty", 0), pd.Series)
        else True
    )
    if "shot_id" in source.columns:
        source["shot_count"] = source["shot_id"].notna().astype(int)
    else:
        source["shot_count"] = 1
    result = source.get("result", pd.Series("", index=source.index)).astype(str)
    source["on_target_count"] = result.isin(["Goal", "SavedShot"]).astype(int)
    source["npxg_value"] = source["understat_xg"].where(source["is_non_penalty"])
    totals = source.groupby(["player_match_key", "club_key"], as_index=False).agg(
        xg=("understat_xg", lambda values: values.sum(min_count=1)),
        npxg=("npxg_value", lambda values: values.sum(min_count=1)),
        shot_count=("shot_count", "sum"),
        on_target_count=("on_target_count", "sum"),
    )
    base = players.copy()
    base["club_key"] = base["club"].apply(_pl_archive_club_key)
    totals = totals.rename(columns={
        "xg": "xg_from_shots",
        "npxg": "npxg_from_shots",
        "shot_count": "shot_count_from_shots",
        "on_target_count": "on_target_count_from_shots",
    })
    base = base.merge(totals, on=["player_match_key", "club_key"], how="left")
    for target, source_column in [
        ("xg", "xg_from_shots"), ("npxg", "npxg_from_shots"),
        ("shots", "shot_count_from_shots"),
        ("shots_on_target", "on_target_count_from_shots"),
    ]:
        if source_column not in base.columns:
            continue
        if target in base.columns:
            base[target] = base[target].where(base[target].notna(), base[source_column])
        else:
            base[target] = base[source_column]
        base.drop(columns=[source_column], errors="ignore", inplace=True)
    base.drop(columns=["club_key"], errors="ignore", inplace=True)
    return base

def _load_11footy_shots(folder):
    path = os.path.join(folder, "pl_shots_0809.csv")
    if not os.path.exists(path):
        return pd.DataFrame(columns=["fixture_id", "player", "side", "x", "y", "understat_xg", "result"])
    shots = _read_csv_if_nonempty(path, low_memory=False)
    if shots.empty:
        return shots
    if "player" not in shots.columns:
        shots["player"] = ""
    shots["player_match_key"] = shots["player"].apply(normalize_player_name)
    for column in ["x", "y", "understat_xg", "minute"]:
        if column in shots.columns:
            shots[column] = pd.to_numeric(shots[column], errors="coerce")
    required = ["fixture_id", "player", "side", "x", "y", "understat_xg", "result"]
    for column in required:
        if column not in shots.columns:
            shots[column] = float("nan") if column in {"fixture_id", "x", "y", "understat_xg"} else ""
    return shots


def _load_11footy_fixtures(folder, shots):
    path = os.path.join(folder, "pl_matches_0809.csv")
    if not os.path.exists(path):
        return pd.DataFrame()
    source = _read_csv_if_nonempty(path, low_memory=False)
    if source.empty:
        return pd.DataFrame()
    fixtures = pd.DataFrame({
        "fixture_id": pd.to_numeric(source["fixture_id"], errors="coerce"),
        "date": source.get("date", source.get("local_date")),
        "home": source.get("home", source.get("home_team")),
        "away": source.get("away", source.get("away_team")),
        "score": source.get("score"),
        "home_xg": float("nan"),
        "away_xg": float("nan"),
    })
    if not shots.empty and {"fixture_id", "side", "understat_xg"}.issubset(shots.columns):
        shot_totals = shots.groupby(["fixture_id", "side"])["understat_xg"].sum(min_count=1).unstack("side")
        if "h" in shot_totals.columns:
            fixtures["home_xg"] = fixtures["fixture_id"].map(shot_totals["h"])
        if "a" in shot_totals.columns:
            fixtures["away_xg"] = fixtures["fixture_id"].map(shot_totals["a"])
    return fixtures


def _load_11footy_match_stats(folder):
    path = os.path.join(folder, "pl_team_match_statistics_0809.csv")
    if not os.path.exists(path):
        return pd.DataFrame(), pd.DataFrame()
    source = _read_csv_if_nonempty(path, low_memory=False)
    if source.empty:
        return pd.DataFrame(), pd.DataFrame()

    text_columns = {"layer", "team", "side", "local_date"}
    for column in source.columns:
        if column not in text_columns:
            converted = pd.to_numeric(source[column], errors="coerce")
            if converted.notna().any() or source[column].isna().all():
                source[column] = converted
    feed = source[source.get("layer", pd.Series("", index=source.index)).astype(str).str.casefold() == "feed"].copy()
    report = source[source.get("layer", pd.Series("", index=source.index)).astype(str).str.casefold() == "report"].copy()
    if feed.empty:
        feed = source.copy()
    keys = ["match_id", "side"]
    feed_columns = [column for column in [
        "passes", "accurate_passes", "possession_percent", "crosses", "accurate_crosses",
        "long_balls", "accurate_long_balls", "tackles", "effective_tackles",
        "interceptions", "clearances", "effective_clearances", "saves", "offsides"
    ] if column in feed.columns]
    report_columns = [column for column in [
        "shots", "shots_on_target", "fouls", "corners", "yellow_cards", "red_cards"
    ] if column in report.columns]
    feed = feed.drop_duplicates(keys, keep="first")
    report = report.drop_duplicates(keys, keep="first")
    # Keep every match represented in either source layer. The feed layer
    # contains passing/defensive totals for 374 fixtures, while the report
    # layer contains match reports for all 380 fixtures. A left join silently
    # discarded the six report-only matches from Match Analysis.
    combined = feed[keys + feed_columns].merge(
        report[keys + report_columns], on=keys, how="outer", suffixes=("", "_report")
    )
    for column in report_columns:
        if column not in combined.columns:
            report_fallback = report[keys + [column]].drop_duplicates(keys)
            combined = combined.merge(report_fallback, on=keys, how="left")

    match_ids = sorted(pd.to_numeric(combined["match_id"], errors="coerce").dropna().astype(int).unique())
    rows = []
    for match_id in match_ids:
        match_rows = combined[pd.to_numeric(combined["match_id"], errors="coerce") == match_id]
        row = {"fixture_id": match_id}
        for side, prefix in (("h", "home"), ("a", "away")):
            side_row = match_rows[match_rows["side"].astype(str).str.lower() == side]
            record = side_row.iloc[0] if not side_row.empty else None
            for column in feed_columns + report_columns:
                value = record.get(column) if record is not None and column in record.index else None
                row[f"{prefix}_{column}"] = pd.to_numeric(value, errors="coerce") if value is not None else float("nan")
            passes = row.get(f"{prefix}_passes")
            accurate = row.get(f"{prefix}_accurate_passes")
            row[f"{prefix}_pass_accuracy"] = (
                accurate / passes * 100
                if pd.notna(passes) and passes > 0 and pd.notna(accurate)
                else float("nan")
            )
        rows.append(row)

    match_stats = pd.DataFrame(rows)
    team_logs = feed.copy()
    team_logs["fixture_id"] = pd.to_numeric(team_logs["match_id"], errors="coerce")
    return match_stats, team_logs

def load_historical_league(league_name):
    """Load a historical season's match CSV into TACTIX's common schema."""
    config = HISTORICAL_LEAGUES[league_name]
    path = os.path.join(config["folder"], config["file"])
    if not os.path.exists(path):
        raise FileNotFoundError(f"{league_name} dataset not found: {path}")

    raw = pd.read_csv(path)
    required = {"Date", "HomeTeam", "AwayTeam", "FTHG", "FTAG", "FTR"}
    missing = required - set(raw.columns)
    if missing:
        raise ValueError(f"{league_name} CSV is missing columns: {sorted(missing)}")

    for col in ["FTHG", "FTAG", "HS", "AS", "HST", "AST", "HF", "AF",
                "HC", "AC", "HY", "AY", "HR", "AR"]:
        if col in raw.columns:
            raw[col] = pd.to_numeric(raw[col], errors="coerce")

    fixtures = pd.DataFrame({
        "fixture_id": range(1, len(raw) + 1),
        "date": raw["Date"],
        "home": raw["HomeTeam"],
        "away": raw["AwayTeam"],
        "score": raw["FTHG"].astype(int).astype(str) + " - " + raw["FTAG"].astype(int).astype(str),
        "home_xg": float("nan"),
        "away_xg": float("nan"),
    })

    stats = pd.DataFrame({
        "fixture_id": fixtures["fixture_id"],
        "home_shots": raw["HS"] if "HS" in raw else float("nan"),
        "away_shots": raw["AS"] if "AS" in raw else float("nan"),
        "home_shots_on_target": raw["HST"] if "HST" in raw else float("nan"),
        "away_shots_on_target": raw["AST"] if "AST" in raw else float("nan"),
        "home_deep": float("nan"), "away_deep": float("nan"),
        "home_ppda": float("nan"), "away_ppda": float("nan"),
        "home_fouls": raw["HF"] if "HF" in raw else float("nan"),
        "away_fouls": raw["AF"] if "AF" in raw else float("nan"),
        "home_corners": raw["HC"] if "HC" in raw else float("nan"),
        "away_corners": raw["AC"] if "AC" in raw else float("nan"),
        "home_yellows": raw["HY"] if "HY" in raw else float("nan"),
        "away_yellows": raw["AY"] if "AY" in raw else float("nan"),
        "home_reds": raw["HR"] if "HR" in raw else float("nan"),
        "away_reds": raw["AR"] if "AR" in raw else float("nan"),
    })

    if league_name == "La Liga":
        details_path = os.path.join(config["folder"], "match_details.csv")
        if os.path.exists(details_path):
            details = pd.read_csv(details_path)
            details["fixture_id"] = pd.to_numeric(details["match_id"], errors="coerce")
            fixtures = pd.DataFrame({
                "fixture_id": details["fixture_id"],
                "date": details["match_date"],
                "home": details["home_team"],
                "away": details["away_team"],
                "score": details["home_score"].astype(int).astype(str) + " - " + details["away_score"].astype(int).astype(str),
                "home_xg": float("nan"),
                "away_xg": float("nan"),
            })
        event_data = _load_laliga_statsbomb(config["folder"], fixtures)
        fixtures = event_data.get("fixtures", fixtures)
        return {
            "season": config["season"],
            **event_data,
            "fixtures": fixtures,
            "raw_matches": raw,
            "player_data_available": not event_data["players"].empty,
            "event_data_available": True,
        }

    # Premier League 2008/09 base player-season records. The local 11footy
    # event archive and optional extended player archive enrich this shared schema.
    premier_players = pd.DataFrame()
    if league_name == "Premier League":
        player_path = os.path.join(config["folder"], "player_seasons_0809.csv")
        if os.path.exists(player_path):
            premier_players = pd.read_csv(player_path)
            premier_players = premier_players[
                premier_players["season"].astype(str).str.replace("–", "-", regex=False)
                .str.contains(r"2008-09", regex=False)
            ].copy()
            premier_players = premier_players.rename(columns={
                "player": "player", "club": "club",
                "appearances": "appearances", "goals": "goals",
                "assists": "assists", "minutes": "minutes",
                "clean_sheets": "gk_CS"
            })
            premier_players["player_id"] = premier_players["player_id"].astype(str)
            # Match the historical archive's full club names to the labels used
            # by the Premier League table and club selector.
            premier_club_aliases = {
                "Manchester United": "Man United",
                "Manchester City": "Man City",
                "Tottenham Hotspur": "Tottenham",
                "West Bromwich Albion": "West Brom",
                "West Ham United": "West Ham",
                "Blackburn Rovers": "Blackburn",
                "Bolton Wanderers": "Bolton",
                "Hull City": "Hull",
                "Newcastle United": "Newcastle",
                "Wigan Athletic": "Wigan",
                "Stoke City": "Stoke",
            }
            premier_players["club"] = premier_players["club"].replace(
                premier_club_aliases
            )
            premier_players["position"] = (
                premier_players["position"].fillna("").astype(str).str.strip().str.casefold()
                .map({
                    "goalkeeper": "GK", "defender": "D",
                    "midfielder": "M", "forward": "F"
                }).fillna("")
            )
            # Preserve the role labels used by the shared TACTIX player interface.
            for column in [
                "shots", "xg", "npxg", "xa", "key_passes", "non_penalty_goals",
                "pass_Cmp", "pass_Att", "pass_Cmp%", "pass_KP", "pass_PrgDist",
                "pass_Ast", "def_Tkl", "def_TklW", "def_Int", "def_Clr",
                "def_Blocks", "gk_Saves", "gk_Save%", "gk_GA", "gk_PKsv"
            ]:
                premier_players[column] = float("nan")
            premier_players["gk_CS"] = pd.to_numeric(
                premier_players["gk_CS"], errors="coerce"
            )
            premier_players["yellow_cards"] = pd.to_numeric(
                premier_players["yellow_cards"], errors="coerce"
            )
            premier_players["red_cards"] = pd.to_numeric(
                premier_players["red_cards"], errors="coerce"
            )
            premier_players["player_match_key"] = (
                premier_players["player"].apply(normalize_player_name)
            )
            premier_players["club_key"] = premier_players["club"].apply(_pl_archive_club_key)

            # Enrich the supplied player list with verified attacking, passing,
            # defensive and goalkeeper totals from the historical PL archive.
            archive_raw, archive_metrics = _load_premier_archive_players(config["folder"])
            if not archive_metrics.empty:
                premier_players = premier_players.merge(
                    archive_metrics,
                    on=["player_match_key", "club_key"],
                    how="left",
                    suffixes=("", "_archive"),
                )
                # The initial shared schema contains blank placeholders. Replace
                # those only when the archive supplies a real value.
                for metric_column in archive_metrics.columns:
                    if metric_column in {"player_match_key", "club_key"}:
                        continue
                    archive_column = f"{metric_column}_archive"
                    if archive_column in premier_players.columns:
                        if metric_column in premier_players.columns:
                            premier_players[metric_column] = premier_players[metric_column].combine_first(
                                premier_players[archive_column]
                            )
                        else:
                            premier_players.rename(
                                columns={archive_column: metric_column}, inplace=True
                            )
                        if archive_column in premier_players.columns:
                            premier_players.drop(columns=[archive_column], inplace=True)
            premier_players.drop(columns=["club_key"], errors="ignore", inplace=True)
        else:
            archive_raw, archive_metrics = pd.DataFrame(), pd.DataFrame()
    else:
        archive_raw, archive_metrics = pd.DataFrame(), pd.DataFrame()

    empty_shots = pd.DataFrame(columns=["fixture_id", "player", "side", "x", "y", "understat_xg", "result"])
    if league_name == "Premier League":
        premier_players, elevenfooty_players_available = _merge_11footy_player_totals(
            premier_players, config["folder"]
        )
        # Prefer the canonical 11footy export (pl_shots_0809.csv), which is
        # also the filename consumed by _load_11footy_shots. Older location
        # collector builds wrote pl_shot_locations_0809.csv; keep it as a
        # compatibility fallback, not as the preferred source.
        elevenfooty_shots = _load_11footy_shots(config["folder"])
        tracked_path = os.path.join(config["folder"], "pl_shot_locations_0809.csv")
        tracked_shots = pd.read_csv(tracked_path, low_memory=False) if os.path.exists(tracked_path) else pd.DataFrame()
        if not elevenfooty_shots.empty:
            empty_shots = elevenfooty_shots
        elif not tracked_shots.empty:
            tracked_shots["fixture_id"] = pd.to_numeric(tracked_shots.get("match_id"), errors="coerce")
            tracked_shots["side"] = tracked_shots.get("side", "")
            tracked_shots["player_match_key"] = tracked_shots["player"].apply(normalize_player_name)
            for column in ["x", "y", "understat_xg", "minute"]:
                if column in tracked_shots.columns:
                    tracked_shots[column] = pd.to_numeric(tracked_shots[column], errors="coerce")
            empty_shots = tracked_shots
        if not elevenfooty_shots.empty:
            premier_players = _merge_11footy_shot_totals(
                premier_players, elevenfooty_shots
            )
        elevenfooty_fixtures = _load_11footy_fixtures(config["folder"], empty_shots)
        if not elevenfooty_fixtures.empty:
            fixtures = elevenfooty_fixtures
        elevenfooty_match_stats, elevenfooty_team_logs = _load_11footy_match_stats(
            config["folder"]
        )
        if not elevenfooty_match_stats.empty:
            stats = elevenfooty_match_stats
    else:
        elevenfooty_players_available = False
        elevenfooty_team_logs = pd.DataFrame()

    # Aggregate verified match-report fields into club-season profiles.
    # No player-level, passing, possession, tackle or interception data is inferred.
    team_rows = []
    if league_name == "Premier League":
        metric_pairs = {
            "shots": ("HS", "AS"),
            "shots_on_target": ("HST", "AST"),
            "fouls": ("HF", "AF"),
            "corners": ("HC", "AC"),
            "yellows": ("HY", "AY"),
            "reds": ("HR", "AR"),
        }
        clubs = sorted(set(raw["HomeTeam"].dropna()) | set(raw["AwayTeam"].dropna()))
        for club_name in clubs:
            home = raw[raw["HomeTeam"] == club_name]
            away = raw[raw["AwayTeam"] == club_name]
            row = {"team": club_name, "matches": int(len(home) + len(away))}
            for metric, (home_col, away_col) in metric_pairs.items():
                home_total = home[home_col].sum() if home_col in home else 0
                away_total = away[away_col].sum() if away_col in away else 0
                row[metric] = int(home_total + away_total)

            # Goals, opponent shot volume and clean sheets are directly
            # calculated from the same recorded match reports.
            row["goals"] = int(home["FTHG"].sum() + away["FTAG"].sum())
            row["goals_conceded"] = int(home["FTAG"].sum() + away["FTHG"].sum())
            row["shots_faced"] = int(home["AS"].sum() + away["HS"].sum())
            row["shots_on_target_faced"] = int(home["AST"].sum() + away["HST"].sum())
            row["clean_sheets"] = int((home["FTAG"] == 0).sum() + (away["FTHG"] == 0).sum())
            row["shot_accuracy"] = round(100 * row["shots_on_target"] / row["shots"], 1) if row["shots"] else 0.0
            row["shot_conversion"] = round(100 * row["goals"] / row["shots"], 1) if row["shots"] else 0.0
            row["goals_per_match"] = round(row["goals"] / row["matches"], 2) if row["matches"] else 0.0
            row["goals_conceded_per_match"] = round(row["goals_conceded"] / row["matches"], 2) if row["matches"] else 0.0

            for venue, venue_matches, goals_for_col, goals_against_col in (
                ("home", home, "FTHG", "FTAG"),
                ("away", away, "FTAG", "FTHG"),
            ):
                row[f"{venue}_wins"] = int((venue_matches["FTR"] == ("H" if venue == "home" else "A")).sum())
                row[f"{venue}_draws"] = int((venue_matches["FTR"] == "D").sum())
                row[f"{venue}_losses"] = int((venue_matches["FTR"] == ("A" if venue == "home" else "H")).sum())
                row[f"{venue}_goals"] = int(venue_matches[goals_for_col].sum())
                row[f"{venue}_goals_conceded"] = int(venue_matches[goals_against_col].sum())
            team_rows.append(row)
    team_stats = pd.DataFrame(team_rows)
    if league_name == "Premier League" and not elevenfooty_team_logs.empty and not team_stats.empty:
        event_columns = [
            "passes", "accurate_passes", "crosses", "accurate_crosses",
            "long_balls", "accurate_long_balls", "tackles", "effective_tackles",
            "interceptions", "clearances", "effective_clearances", "saves",
        ]
        available_event_columns = [
            column for column in event_columns if column in elevenfooty_team_logs.columns
        ]
        if available_event_columns and "team" in elevenfooty_team_logs.columns:
            event_totals = elevenfooty_team_logs.groupby("team")[available_event_columns].sum(min_count=1).reset_index()
            event_totals["club_key"] = event_totals["team"].apply(_pl_archive_club_key)
            team_stats["club_key"] = team_stats["team"].apply(_pl_archive_club_key)
            team_stats = team_stats.merge(
                event_totals.drop(columns=["team"]),
                on="club_key", how="left"
            )
            team_stats.drop(columns=["club_key"], errors="ignore", inplace=True)
            if {"passes", "accurate_passes"}.issubset(team_stats.columns):
                team_stats["pass_accuracy"] = (
                    pd.to_numeric(team_stats["accurate_passes"], errors="coerce")
                    .div(pd.to_numeric(team_stats["passes"], errors="coerce"))
                    .mul(100)
                )
            if {"crosses", "accurate_crosses"}.issubset(team_stats.columns):
                team_stats["cross_accuracy"] = (
                    pd.to_numeric(team_stats["accurate_crosses"], errors="coerce")
                    .div(pd.to_numeric(team_stats["crosses"], errors="coerce"))
                    .mul(100)
                )
    player_match_stats_path = os.path.join(
        config["folder"], "pl_player_match_statistics_0809.csv"
    )
    player_match_stats = (
        pd.read_csv(player_match_stats_path, low_memory=False)
        if league_name == "Premier League" and os.path.exists(player_match_stats_path)
        else pd.DataFrame()
    )
    team_event_stats_path = os.path.join(
        config["folder"], "pl_team_match_statistics_0809.csv"
    )
    team_event_stats = (
        pd.read_csv(team_event_stats_path, low_memory=False)
        if league_name == "Premier League" and os.path.exists(team_event_stats_path)
        else pd.DataFrame()
    )

    return {
        "season": config["season"],
        "standings": _build_standings_from_results(raw),
        "team_stats": team_stats,
        "fixtures": fixtures,
        "players": premier_players,
        "shots": empty_shots,
        "map_shots": empty_shots,
        "match-statistics": stats,
        "match-events": pd.DataFrame(columns=["fixture_id"]),
        "team-match-logs": elevenfooty_team_logs if league_name == "Premier League" else pd.DataFrame(columns=["fixture_id", "side"]),
        "player-positions": pd.DataFrame(),
        "goalkeeping": pd.DataFrame(),
        "defense": pd.DataFrame(),
        "passing": pd.DataFrame(),
        "player-match-stats": player_match_stats,
        "team-event-stats": team_event_stats,
        "premier-archive-player-stats": archive_raw,
        "elevenfooty-player-totals": pd.read_csv(os.path.join(config["folder"], "pl_player_season_totals_0809.csv"), low_memory=False) if league_name == "Premier League" and os.path.exists(os.path.join(config["folder"], "pl_player_season_totals_0809.csv")) else pd.DataFrame(),
        "raw_matches": raw,
        "player_data_available": not premier_players.empty,
        "player_match_data_available": not player_match_stats.empty,
        "archive_data_available": bool(elevenfooty_players_available or not archive_raw.empty),
        "event_data_available": not empty_shots.empty,
    }


def load_all_competitions(bundesliga_data=None):
    """Return all three competitions, preserving the existing Bundesliga loader."""
    bundesliga_data = bundesliga_data or load_bundesliga_data()
    all_data = {
        "Bundesliga": {**bundesliga_data, "season": "2023/24", "player_data_available": True}
    }
    for league_name in HISTORICAL_LEAGUES:
        all_data[league_name] = load_historical_league(league_name)
    return all_data
