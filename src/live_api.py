import json
import urllib.request
import pandas as pd
import streamlit as st

LEAGUES = {
    "Premier League": "eng.1",
    "Bundesliga": "ger.1",
    "La Liga": "esp.1",
    "Serie A": "ita.1",
    "Champions League": "uefa.champions",
}

HEADERS = {
    "User-Agent": "Mozilla/5.0 (TACTIX Football Intelligence)"
}


def _fetch_json(url: str, timeout: int = 10) -> dict:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


@st.cache_data(ttl=900, show_spinner="Fetching live fixtures & scores...")
def fetch_scoreboard(league_code: str) -> tuple[list[dict], str | None]:
    url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{league_code}/scoreboard"
    try:
        data = _fetch_json(url)
    except Exception as exc:
        return [], f"Could not reach live scoreboard ({exc})."

    matches = []
    for ev in data.get("events", []):
        comps = ev.get("competitions", [])
        if not comps:
            continue
        comp = comps[0]
        competitors = comp.get("competitors", [])
        home = next((c for c in competitors if c.get("homeAway") == "home"), None)
        away = next((c for c in competitors if c.get("homeAway") == "away"), None)
        if not home or not away:
            continue
        status_info = ev.get("status", {}).get("type", {})
        matches.append({
            "Home": home.get("team", {}).get("displayName", "Home"),
            "HomeScore": home.get("score", "-"),
            "Away": away.get("team", {}).get("displayName", "Away"),
            "AwayScore": away.get("score", "-"),
            "Status": status_info.get("shortDetail") or status_info.get("description", "Scheduled"),
            "State": status_info.get("state", "pre"),
            "Date": (ev.get("date") or "")[:16].replace("T", " "),
        })
    return matches, None


@st.cache_data(ttl=900, show_spinner="Fetching live league standings...")
def fetch_standings(league_code: str) -> tuple[pd.DataFrame, str | None]:
    url = f"https://site.api.espn.com/apis/v2/sports/soccer/{league_code}/standings"
    try:
        data = _fetch_json(url)
    except Exception as exc:
        return pd.DataFrame(), f"Could not reach live standings ({exc})."

    children = data.get("children", [])
    if not children:
        return pd.DataFrame(), "No standings data returned for this competition yet."

    entries = children[0].get("standings", {}).get("entries", [])
    rows = []
    for idx, entry in enumerate(entries, start=1):
        team_name = entry.get("team", {}).get("displayName", "Team")
        stats = {
            s.get("name"): s.get("displayValue", s.get("value", ""))
            for s in entry.get("stats", [])
            if s.get("name")
        }
        rows.append({
            "Pos": stats.get("rank", idx),
            "Club": team_name,
            "MP": stats.get("gamesPlayed", "-"),
            "W": stats.get("wins", "-"),
            "D": stats.get("ties", "-"),
            "L": stats.get("losses", "-"),
            "GF": stats.get("pointsFor", "-"),
            "GA": stats.get("pointsAgainst", "-"),
            "GD": stats.get("pointDifferential", "-"),
            "Pts": stats.get("points", "-"),
        })

    df = pd.DataFrame(rows)
    if not df.empty and "Pos" in df.columns:
        df["_sort"] = pd.to_numeric(df["Pos"], errors="coerce").fillna(999)
        df = df.sort_values("_sort").drop(columns=["_sort"]).reset_index(drop=True)
    return df, None