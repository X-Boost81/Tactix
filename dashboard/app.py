
import streamlit as st
import sys
import os
import re
import unicodedata
import plotly.graph_objects as go
import pandas as pd

st.set_page_config(
    page_title="TACTIX | Football Intelligence",
    page_icon="⚽",
    layout="wide",
    initial_sidebar_state="expanded"
)

sys.path.append(os.path.abspath("src"))
from data_loader import load_bundesliga_data

data = load_bundesliga_data()

standings = data["standings"]
players = data["players"].copy()
shots = data["shots"].copy()
player_positions = data["player-positions"].copy()


# ==========================================
# CLUB AND PLAYER DATA INTEGRATION
# ==========================================

def normalize_club(name):
    if pd.isna(name):
        return ""

    name = str(name).strip().lower()
    name = unicodedata.normalize("NFKD", name)
    name = "".join(
        char for char in name
        if not unicodedata.combining(char)
    )
    name = re.sub(r"[^a-z0-9]+", " ", name)
    name = re.sub(r"\s+", " ", name).strip()

    replacements = {
        "rasenballsport leipzig": "rb leipzig",
        "borussia m gladbach": "gladbach",
        "fc heidenheim": "heidenheim",
        "fc cologne": "koln",
        "1 fc koln": "koln",
        "koln": "koln"
    }

    return replacements.get(name, name)


players["club_key"] = players["club"].apply(normalize_club)


def integrate_fbref_data(base_players, dataset, prefix, columns):
    source = dataset.copy()
    source["club_key"] = source["Squad"].apply(normalize_club)

    available = [
        column for column in columns
        if column in source.columns
    ]

    source = source[
        ["player_match_key", "club_key"] + available
    ].copy()

    source = source.drop_duplicates(
        subset=["player_match_key", "club_key"],
        keep="first"
    )

    source = source.rename(columns={
        column: f"{prefix}_{column}"
        for column in available
    })

    return base_players.merge(
        source,
        on=["player_match_key", "club_key"],
        how="left"
    )


players = integrate_fbref_data(
    players, data["goalkeeping"], "gk",
    ["Saves", "Save%", "CS", "GA", "PKsv"]
)

players = integrate_fbref_data(
    players, data["defense"], "def",
    ["Tkl", "TklW", "Int", "Clr", "Blocks"]
)

players = integrate_fbref_data(
    players, data["passing"], "pass",
    ["Cmp", "Att", "Cmp%", "PrgDist", "KP", "Ast"]
)


# ==========================================
# TACTIX THEMES
# ==========================================

themes = {
    "TACTIX ORIGINAL": {
        "bg": "#080d19", "sidebar": "#0a1120",
        "accent": "#398bff", "glow": "#246bff",
        "secondary": "#45d9ff", "card": "#111c30",
        "border": "#25334e", "text": "#e8eefc",
        "muted": "#8193b2", "subtitle": "#55d9ee"
    },
    "NEBULA": {
        "bg": "#0b0615", "sidebar": "#10091f",
        "accent": "#a855f7", "glow": "#9333ea",
        "secondary": "#d8a4ff", "card": "#1b1030",
        "border": "#49246b", "text": "#f3eaff",
        "muted": "#a58bbd", "subtitle": "#c99af5"
    },
    "INFERNO": {
        "bg": "#100707", "sidebar": "#170909",
        "accent": "#ff4545", "glow": "#dc2626",
        "secondary": "#ff7777", "card": "#241010",
        "border": "#652323", "text": "#fff0f0",
        "muted": "#b88c8c", "subtitle": "#ff8989"
    },
    "PHANTOM": {
        "bg": "#04110f", "sidebar": "#061a17",
        "accent": "#00d6ad", "glow": "#00a98a",
        "secondary": "#70ffe0", "card": "#0c2521",
        "border": "#175c4e", "text": "#e6fff8",
        "muted": "#85b7a9", "subtitle": "#72d9c4"
    }
}

if "theme" not in st.session_state:
    st.session_state.theme = "TACTIX ORIGINAL"

if "active_page" not in st.session_state:
    st.session_state.active_page = "Overview"


# ==========================================
# SIDEBAR
# ==========================================

st.sidebar.markdown("""
<div class="brand">TACTIX</div>
<div class="brand-subtitle">FOOTBALL INTELLIGENCE</div>
<div class="brand-divider"></div>
""", unsafe_allow_html=True)

st.sidebar.markdown(
    '<div class="selector-label">INTERFACE THEME</div>',
    unsafe_allow_html=True
)

selected_theme = st.sidebar.selectbox(
    "Select theme",
    list(themes.keys()),
    index=list(themes.keys()).index(st.session_state.theme),
    label_visibility="collapsed"
)

st.session_state.theme = selected_theme
T = themes[selected_theme]


# ==========================================
# DESIGN SYSTEM
# ==========================================

st.markdown(f"""
<style>
.stApp {{
    background: {T["bg"]};
    color: {T["text"]};
}}

.block-container {{
    padding-top: 1.5rem;
}}

header[data-testid="stHeader"] {{
    display: none;
}}

[data-testid="stSidebar"] {{
    background: {T["sidebar"]};
    border-right: 1px solid {T["border"]};
    min-width: 290px;
    width: 290px;
}}

.brand {{
    font-family: 'Trebuchet MS', sans-serif;
    font-size: 40px;
    font-weight: 900;
    letter-spacing: 4px;
    color: {T["text"]};
    margin-top: 12px;
    line-height: 1.2;
}}

.brand-subtitle {{
    font-family: 'Palatino Linotype', Georgia, serif;
    font-size: 12px;
    font-style: italic;
    font-weight: 700;
    letter-spacing: 2.2px;
    color: {T["subtitle"]};
    margin-top: 7px;
    margin-bottom: 22px;
}}

.brand-divider {{
    height: 1px;
    background: {T["border"]};
    margin-bottom: 23px;
}}

.selector-label, .nav-heading {{
    color: {T["muted"]};
    font-family: 'Segoe UI', sans-serif;
    font-size: 11px;
    font-weight: 800;
    letter-spacing: 2px;
    margin-bottom: 9px;
}}

.nav-heading {{
    margin-top: 26px;
    margin-bottom: 13px;
}}

[data-testid="stSidebar"] div[data-baseweb="select"] > div {{
    background: {T["card"]};
    border: 1px solid {T["border"]};
    border-radius: 9px;
    min-height: 43px;
    color: {T["text"]};
}}

[data-testid="stSidebar"] div.stButton button {{
    width: 100%;
    min-height: 66px;
    border-radius: 11px;
    background: {T["card"]};
    color: {T["text"]};
    font-family: 'Segoe UI', sans-serif;
    font-size: 16px;
    font-weight: 750;
    letter-spacing: 0.5px;
    border: 1px solid {T["border"]};
    transition: all 0.2s ease;
    margin-bottom: 7px;
}}

[data-testid="stSidebar"] div.stButton button:hover {{
    background: {T["border"]};
    color: white;
    border-color: {T["secondary"]};
    transform: translateY(-2px);
}}

h1, h2, h3 {{
    color: {T["text"]} !important;
}}

div[data-testid="stMetric"] {{
    background: {T["card"]};
    border: 1px solid {T["border"]};
    padding: 18px;
    border-radius: 12px;
}}

div[data-baseweb="select"] > div {{
    background: {T["card"]};
    border-color: {T["border"]};
}}

div[data-testid="stAlert"] {{
    background: {T["card"]};
    border-color: {T["accent"]};
}}
</style>
""", unsafe_allow_html=True)


# ==========================================
# HELPER FUNCTIONS
# ==========================================

def player_number(player, column):
    value = player.get(column, None)

    if value is None:
        return None

    try:
        if pd.isna(value):
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def display_number(value, decimals=1):
    if value is None:
        return "N/A"
    return f"{value:,.{decimals}f}"


def get_player_role(position):
    if pd.isna(position):
        return "Forward"

    codes = set(str(position).upper().split())

    if "GK" in codes or "G" in codes:
        return "Goalkeeper"
    if "D" in codes or "DF" in codes:
        return "Defender"
    if "M" in codes or "MF" in codes:
        return "Midfielder"
    if "F" in codes or "S" in codes:
        return "Forward"

    return "Forward"


def create_performance_chart(title, labels, values, theme):
    fig = go.Figure()

    fig.add_trace(go.Bar(
        x=labels,
        y=values,
        marker=dict(
            color=[theme["accent"], theme["secondary"]],
            line=dict(width=0)
        ),
        text=[round(value, 2) for value in values],
        textposition="outside",
        textfont=dict(color=theme["text"], size=12),
        hovertemplate="%{x}: %{y:.2f}<extra></extra>"
    ))

    fig.update_layout(
        title=dict(
            text=title,
            font=dict(size=17, color=theme["text"])
        ),
        paper_bgcolor=theme["bg"],
        plot_bgcolor=theme["bg"],
        font=dict(family="Arial", color=theme["text"]),
        height=330,
        margin=dict(l=15, r=15, t=60, b=45),
        showlegend=False,
        bargap=0.55,
        xaxis=dict(
            tickfont=dict(color=theme["muted"], size=11),
            showgrid=False,
            zeroline=False
        ),
        yaxis=dict(
            title="Season total",
            title_font=dict(color=theme["muted"]),
            tickfont=dict(color=theme["muted"]),
            gridcolor=theme["border"],
            rangemode="tozero"
        )
    )

    return fig


# ==========================================
# PROFESSIONAL PITCH STYLE
# ==========================================

PITCH_BASE = "#17232b"
PITCH_STRIPE = "#1b2932"
PITCH_LINE = "rgba(205,218,230,0.66)"


def add_pitch_background(fig, x_max, y_max):
    fig.add_shape(
        type="rect",
        x0=0, y0=0, x1=x_max, y1=y_max,
        fillcolor=PITCH_BASE,
        line=dict(color=PITCH_LINE, width=2),
        layer="below"
    )

    # Subtle alternating pitch sections
    for index in range(0, 10, 2):
        x0 = x_max * index / 10
        x1 = x_max * (index + 1) / 10

        fig.add_shape(
            type="rect",
            x0=x0, y0=0, x1=x1, y1=y_max,
            fillcolor=PITCH_STRIPE,
            line=dict(width=0),
            layer="below"
        )


# ==========================================
# PLAYER SHOT MAP
# ==========================================

def create_player_shot_map(player_shots, theme):

    fig = go.Figure()

    # A realistic rectangular pitch: 105 x 68
    add_pitch_background(fig, 105, 68)

    # Halfway line
    fig.add_shape(
        type="line",
        x0=52.5, y0=0, x1=52.5, y1=68,
        line=dict(color=PITCH_LINE, width=2)
    )

    # Centre circle
    fig.add_shape(
        type="circle",
        x0=43.5, y0=25, x1=61.5, y1=43,
        line=dict(color=PITCH_LINE, width=2)
    )

    fig.add_trace(go.Scatter(
        x=[52.5], y=[34],
        mode="markers",
        marker=dict(size=4, color=PITCH_LINE),
        hoverinfo="skip",
        showlegend=False
    ))

    # Penalty areas
    for x0, x1 in [(0, 16.5), (88.5, 105)]:
        fig.add_shape(
            type="rect",
            x0=x0, y0=13.84, x1=x1, y1=54.16,
            line=dict(color=PITCH_LINE, width=2),
            fillcolor="rgba(0,0,0,0)"
        )

    # Six-yard boxes
    for x0, x1 in [(0, 5.5), (99.5, 105)]:
        fig.add_shape(
            type="rect",
            x0=x0, y0=24.84, x1=x1, y1=43.16,
            line=dict(color=PITCH_LINE, width=2),
            fillcolor="rgba(0,0,0,0)"
        )

    # Penalty spots
    fig.add_trace(go.Scatter(
        x=[11, 94],
        y=[34, 34],
        mode="markers",
        marker=dict(size=4, color=PITCH_LINE),
        hoverinfo="skip",
        showlegend=False
    ))

    result_styles = {
        "Goal": ("GOAL", "#35d07f"),
        "SavedShot": ("SAVED", "#45b8f5"),
        "BlockedShot": ("BLOCKED", "#f4ad45"),
        "MissedShots": ("MISSED", "#f06b70"),
        "ShotOnPost": ("POST", "#bd91f5")
    }

    plot_shots = player_shots.copy()

    plot_shots["x"] = pd.to_numeric(
        plot_shots["x"], errors="coerce"
    )
    plot_shots["y"] = pd.to_numeric(
        plot_shots["y"], errors="coerce"
    )
    plot_shots["understat_xg"] = pd.to_numeric(
        plot_shots["understat_xg"], errors="coerce"
    )

    plot_shots = plot_shots.dropna(subset=["x", "y"])

    plot_shots = plot_shots[
        plot_shots["x"].between(0, 1)
        & plot_shots["y"].between(0, 1)
    ]

    for result, (label, color) in result_styles.items():

        group = plot_shots[
            plot_shots["result"] == result
        ]

        if group.empty:
            continue

        xg_values = pd.to_numeric(
            group["understat_xg"], errors="coerce"
        ).fillna(0)

        sizes = (10 + xg_values * 24).clip(10, 25)

        customdata = group[
            ["minute", "understat_xg", "situation", "shot_type"]
        ].copy()

        customdata["understat_xg"] = pd.to_numeric(
            customdata["understat_xg"], errors="coerce"
        ).fillna(0)

        customdata = customdata.fillna("N/A").values

        fig.add_trace(go.Scatter(
            x=group["x"] * 105,
            y=group["y"] * 68,
            mode="markers",
            name=label,
            marker=dict(
                size=sizes,
                color=color,
                opacity=0.92,
                line=dict(color="#f1f5f9", width=1.2)
            ),
            customdata=customdata,
            hovertemplate=(
                "<b>%{fullData.name}</b><br>"
                "Minute: %{customdata[0]}'<br>"
                "xG: %{customdata[1]:.3f}<br>"
                "Situation: %{customdata[2]}<br>"
                "Shot type: %{customdata[3]}"
                "<extra></extra>"
            )
        ))

    fig.update_layout(
        title=dict(
            text="PLAYER SHOT LOCATIONS",
            font=dict(size=18, color=theme["text"])
        ),
        paper_bgcolor=theme["bg"],
        plot_bgcolor=PITCH_BASE,
        font=dict(color=theme["text"]),
        height=510,
        margin=dict(l=12, r=12, t=60, b=25),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="center",
            x=0.5,
            font=dict(color=theme["text"], size=11),
            bgcolor="rgba(0,0,0,0)"
        ),
        xaxis=dict(
            range=[-1, 106],
            visible=False,
            fixedrange=True,
            constrain="domain"
        ),
        yaxis=dict(
            range=[-1, 69],
            visible=False,
            fixedrange=True,
            scaleanchor="x",
            scaleratio=1
        )
    )

    return fig, len(plot_shots)


# ==========================================
# POSITION USAGE VISUALISATION
# ==========================================

# These are schematic locations for recorded position codes.
# They are NOT tracking coordinates or measured player locations.

POSITION_LOCATIONS = {
    "GK": (5, 34),
    "DL": (22, 12),
    "DCL": (22, 27),
    "DC": (22, 34),
    "DCR": (22, 41),
    "DR": (22, 56),
    "DMC": (39, 34),
    "ML": (48, 12),
    "MC": (50, 34),
    "MR": (48, 56),
    "AML": (72, 12),
    "AMC": (72, 34),
    "AMR": (72, 56),
    "FWL": (88, 22),
    "FW": (91, 34),
    "FWR": (88, 46)
}


def create_position_usage_chart(position_data, theme):

    fig = go.Figure()

    add_pitch_background(fig, 105, 68)

    # Halfway line
    fig.add_shape(
        type="line",
        x0=52.5, y0=0, x1=52.5, y1=68,
        line=dict(color=PITCH_LINE, width=2)
    )

    # Centre circle
    fig.add_shape(
        type="circle",
        x0=43.5, y0=25, x1=61.5, y1=43,
        line=dict(color=PITCH_LINE, width=2)
    )

    fig.add_trace(go.Scatter(
        x=[52.5],
        y=[34],
        mode="markers",
        marker=dict(size=4, color=PITCH_LINE),
        hoverinfo="skip",
        showlegend=False
    ))

    # Penalty areas
    for x0, x1 in [(0, 16.5), (88.5, 105)]:
        fig.add_shape(
            type="rect",
            x0=x0, y0=13.84, x1=x1, y1=54.16,
            line=dict(color=PITCH_LINE, width=2),
            fillcolor="rgba(0,0,0,0)"
        )

    # Six-yard boxes
    for x0, x1 in [(0, 5.5), (99.5, 105)]:
        fig.add_shape(
            type="rect",
            x0=x0, y0=24.84, x1=x1, y1=43.16,
            line=dict(color=PITCH_LINE, width=2),
            fillcolor="rgba(0,0,0,0)"
        )

    mapped = position_data[
        position_data["position"].isin(POSITION_LOCATIONS)
    ].copy()

    if not mapped.empty:

        mapped["pitch_x"] = mapped["position"].apply(
            lambda p: POSITION_LOCATIONS[p][0]
        )
        mapped["pitch_y"] = mapped["position"].apply(
            lambda p: POSITION_LOCATIONS[p][1]
        )

        minutes = pd.to_numeric(
            mapped["minutes_played"], errors="coerce"
        ).fillna(0)

        max_minutes = max(float(minutes.max()), 1)

        marker_sizes = 15 + (minutes / max_minutes) * 27

        customdata = mapped[
            ["position", "appearances", "minutes_played",
             "goals", "assists"]
        ].fillna(0).values

        fig.add_trace(go.Scatter(
            x=mapped["pitch_x"],
            y=mapped["pitch_y"],
            mode="markers+text",
            text=mapped["position"],
            textposition="top center",
            textfont=dict(
                color="#f1f5f9",
                size=12,
                family="Arial"
            ),
            marker=dict(
                size=marker_sizes,
                color=theme["accent"],
                opacity=0.94,
                line=dict(color="#f1f5f9", width=1.5)
            ),
            customdata=customdata,
            hovertemplate=(
                "<b>Position: %{customdata[0]}</b><br>"
                "Appearances: %{customdata[1]}<br>"
                "Minutes: %{customdata[2]}<br>"
                "Goals: %{customdata[3]}<br>"
                "Assists: %{customdata[4]}"
                "<extra></extra>"
            ),
            showlegend=False
        ))

    fig.update_layout(
        title=dict(
            text="PLAYER POSITION DISTRIBUTION",
            font=dict(size=18, color=theme["text"])
        ),
        paper_bgcolor=theme["bg"],
        plot_bgcolor=PITCH_BASE,
        font=dict(color=theme["text"]),
        height=420,
        margin=dict(l=12, r=12, t=55, b=12),
        xaxis=dict(
            range=[-1, 106],
            visible=False,
            fixedrange=True,
            constrain="domain"
        ),
        yaxis=dict(
            range=[-1, 69],
            visible=False,
            fixedrange=True,
            scaleanchor="x",
            scaleratio=1
        )
    )

    return fig, len(mapped)


# ==========================================
# POSITION-SPECIFIC METRICS
# ==========================================

ROLE_METRICS = {
    "Goalkeeper": [
        ("SAVES", "gk_Saves", 0),
        ("SAVE %", "gk_Save%", 1),
        ("CLEAN SHEETS", "gk_CS", 0),
        ("GOALS CONCEDED", "gk_GA", 0),
        ("PENALTY SAVES", "gk_PKsv", 0)
    ],
    "Defender": [
        ("TACKLES", "def_Tkl", 0),
        ("TACKLES WON", "def_TklW", 0),
        ("INTERCEPTIONS", "def_Int", 0),
        ("CLEARANCES", "def_Clr", 0),
        ("BLOCKS", "def_Blocks", 0)
    ],
    "Midfielder": [
        ("PASS ACCURACY", "pass_Cmp%", 1),
        ("KEY PASSES", "pass_KP", 0),
        ("PROGRESSIVE PASS DISTANCE", "pass_PrgDist", 0),
        ("PASSES COMPLETED", "pass_Cmp", 0),
        ("FBREF ASSISTS", "pass_Ast", 0)
    ],
    "Forward": [
        ("GOALS", "goals", 0),
        ("ASSISTS", "assists", 0),
        ("SHOTS", "shots", 0),
        ("EXPECTED GOALS", "xg", 2),
        ("KEY PASSES", "key_passes", 0)
    ]
}


def create_player_radar(player, league_players, role, theme):

    metrics = {
        "Goalkeeper": [
            ("Saves", "gk_Saves", False),
            ("Save %", "gk_Save%", False),
            ("Clean Sheets", "gk_CS", False),
            ("Goals Conceded", "gk_GA", True),
            ("Penalty Saves", "gk_PKsv", False)
        ],
        "Defender": [
            ("Tackles Won", "def_TklW", False),
            ("Interceptions", "def_Int", False),
            ("Clearances", "def_Clr", False),
            ("Blocks", "def_Blocks", False),
            ("Pass Accuracy", "pass_Cmp%", False)
        ],
        "Midfielder": [
            ("Pass Accuracy", "pass_Cmp%", False),
            ("Key Passes", "pass_KP", False),
            ("Assists", "assists", False),
            ("Progressive Passing", "pass_PrgDist", False),
            ("Passes Completed", "pass_Cmp", False)
        ],
        "Forward": [
            ("Goals", "goals", False),
            ("Assists", "assists", False),
            ("Expected Goals", "xg", False),
            ("Shots", "shots", False),
            ("Key Passes", "key_passes", False)
        ]
    }

    role_players = league_players[
        league_players["position"].apply(get_player_role) == role
    ]

    categories = []
    scores = []
    actual_values = []

    for label, column, lower_is_better in metrics[role]:

        selected_value = player_number(player, column)

        if selected_value is None:
            continue

        values = pd.to_numeric(
            role_players[column],
            errors="coerce"
        ).dropna()

        if values.empty:
            continue

        if lower_is_better:
            percentile = (
                values.ge(selected_value).sum() / len(values) * 100
            )
        else:
            percentile = (
                values.le(selected_value).sum() / len(values) * 100
            )

        categories.append(label)
        scores.append(round(percentile, 1))
        actual_values.append(selected_value)

    if not categories:
        return None, [], [], []

    radar_categories = categories + [categories[0]]
    radar_values = scores + [scores[0]]

    fig = go.Figure()

    fig.add_trace(go.Scatterpolar(
        r=radar_values,
        theta=radar_categories,
        fill="toself",
        fillcolor=theme["accent"],
        opacity=0.35,
        line=dict(color=theme["secondary"], width=3),
        marker=dict(color=theme["secondary"], size=7),
        customdata=actual_values + [actual_values[0]],
        hovertemplate=(
            "<b>%{theta}</b><br>"
            "Role percentile: %{r:.1f}<br>"
            "Player total: %{customdata:.2f}"
            "<extra></extra>"
        )
    ))

    fig.update_layout(
        polar=dict(
            bgcolor=theme["bg"],
            radialaxis=dict(
                visible=True,
                range=[0, 100],
                tickvals=[25, 50, 75, 100],
                tickfont=dict(color=theme["muted"], size=9),
                gridcolor=theme["border"],
                linecolor=theme["border"]
            ),
            angularaxis=dict(
                tickfont=dict(color=theme["text"], size=11),
                gridcolor=theme["border"],
                linecolor=theme["border"]
            )
        ),
        paper_bgcolor=theme["bg"],
        font=dict(color=theme["text"]),
        height=440,
        margin=dict(l=55, r=55, t=35, b=35),
        showlegend=False
    )

    return fig, categories, scores, actual_values


def show_role_metrics(player, role):

    metrics = []

    for label, column, decimals in ROLE_METRICS[role]:
        value = player_number(player, column)

        if value is not None:
            metrics.append((label, value, decimals))

    if not metrics:
        st.info(
            "No verified position-specific statistics "
            "are available for this player."
        )
        return

    columns = st.columns(min(5, len(metrics)))

    for index, (label, value, decimals) in enumerate(metrics):
        columns[index % len(columns)].metric(
            label,
            display_number(value, decimals)
        )


# ==========================================
# NAVIGATION
# ==========================================

st.sidebar.markdown(
    '<div class="nav-heading">NAVIGATION</div>',
    unsafe_allow_html=True
)

pages = [
    ("◈  OVERVIEW", "Overview"),
    ("◈  CLUB INTELLIGENCE", "Club Intelligence"),
    ("◈  MATCH ANALYSIS", "Match Analysis"),
    ("◈  PLAYER ANALYSIS", "Player Analysis")
]

for label, page_name in pages:
    if st.sidebar.button(
        label,
        key=f"nav_{page_name}",
        use_container_width=True
    ):
        st.session_state.active_page = page_name

page = st.session_state.active_page

st.sidebar.divider()
st.sidebar.caption("TACTIX  •  OFFLINE ANALYTICS")


# ==========================================
# COMPETITION DATA
# ==========================================

competitions = {
    "Bundesliga": standings
}

league_options = [
    "Bundesliga",
    "Premier League",
    "La Liga"
]


# ==========================================
# MAIN DASHBOARD
# ==========================================

st.title("TACTIX")
st.caption("TACTICAL INTELLIGENCE SYSTEM")
st.divider()


# ==========================================
# OVERVIEW
# ==========================================

if page == "Overview":

    st.subheader("Command Centre")
    st.write("Your football intelligence dashboard.")

    col1, col2, col3 = st.columns(3)

    col1.metric("LEAGUES", "03")
    col2.metric("CLUBS TARGETED", "15")
    col3.metric("MATCHES LOADED", "01")

    st.divider()
    st.subheader("Explore Competitions")

    league = st.selectbox(
        "Select Competition",
        list(competitions.keys()),
        key="overview_league"
    )

    selected_standings = competitions[league]

    display_table = selected_standings[
        ["club", "played", "points", "gf", "ga", "xg", "xga"]
    ].copy()

    display_table.columns = [
        "CLUB", "PLAYED", "POINTS",
        "GF", "GA", "xG", "xGA"
    ]

    display_table.insert(
        0, "NO.", range(1, len(display_table) + 1)
    )

    st.dataframe(
        display_table,
        hide_index=True,
        use_container_width=True
    )


# ==========================================
# CLUB INTELLIGENCE
# ==========================================

elif page == "Club Intelligence":

    st.subheader("Club Intelligence")
    st.write("Club profiles and team performance analysis.")

    league = st.selectbox(
        "Select Competition",
        list(competitions.keys()),
        key="club_league"
    )

    selected_standings = competitions[league]

    selected_club = st.selectbox(
        "Select Club",
        selected_standings["club"].tolist(),
        key="club_select"
    )

    club = selected_standings[
        selected_standings["club"] == selected_club
    ].iloc[0]

    st.divider()
    st.subheader(selected_club.upper())
    st.caption(f"{league} | 2023/24 SEASON")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("POINTS", int(club["points"]))
    col2.metric("GOALS", int(club["gf"]))
    col3.metric("GOALS AGAINST", int(club["ga"]))
    col4.metric("EXPECTED GOALS", round(club["xg"], 2))

    st.divider()
    st.subheader("Performance Intelligence")

    col1, col2, col3 = st.columns(3)

    col1.metric("WINS", int(club["won"]))
    col2.metric("DRAWS", int(club["drawn"]))
    col3.metric("LOSSES", int(club["lost"]))

    col1, col2, col3 = st.columns(3)

    col1.metric("EXPECTED GOALS (xG)", round(club["xg"], 2))
    col2.metric("EXPECTED GOALS AGAINST (xGA)", round(club["xga"], 2))
    col3.metric("EXPECTED POINTS (xPTS)", round(club["xpts"], 2))

    st.divider()
    st.subheader("Attacking Efficiency")

    goal_difference = int(club["gf"]) - int(club["ga"])
    xg_difference = round(club["xg"] - club["xga"], 2)
    finishing_difference = round(club["gf"] - club["xg"], 2)

    col1, col2, col3 = st.columns(3)

    col1.metric("GOAL DIFFERENCE", goal_difference)
    col2.metric("xG DIFFERENCE", xg_difference)
    col3.metric("GOALS − xG", finishing_difference)

    st.divider()
    st.subheader("ATTACKING vs DEFENSIVE PROFILE")

    st.caption(
        "Actual performance compared with expected goals "
        "across the 2023/24 Bundesliga season."
    )

    attack_col, defence_col = st.columns(2)

    with attack_col:
        st.markdown("#### ATTACKING OUTPUT")

        attack_chart = create_performance_chart(
            "Goals Scored vs Expected Goals",
            ["Actual Goals", "Expected Goals"],
            [float(club["gf"]), float(club["xg"])],
            T
        )

        st.plotly_chart(
            attack_chart,
            use_container_width=True
        )

    with defence_col:
        st.markdown("#### DEFENSIVE RECORD")

        defence_chart = create_performance_chart(
            "Goals Conceded vs Expected",
            ["Goals Against", "Expected Goals Against"],
            [float(club["ga"]), float(club["xga"])],
            T
        )

        st.plotly_chart(
            defence_chart,
            use_container_width=True
        )

    st.caption("DATA SOURCE: UNDERSTAT • BUNDESLIGA 2023/24")


# ==========================================
# MATCH ANALYSIS
# ==========================================

elif page == "Match Analysis":

    st.subheader("Match Analysis")
    st.write("Detailed match statistics, passing and shooting analysis.")


# ==========================================
# PLAYER ANALYSIS
# ==========================================

elif page == "Player Analysis":

    st.subheader("Player Intelligence")

    st.write(
        "Explore player profiles and position-specific performance."
    )

    st.divider()
    st.markdown("### PLAYER SELECTION")

    selected_league = st.selectbox(
        "01  |  SELECT LEAGUE",
        league_options,
        key="player_league"
    )

    if selected_league not in competitions:

        st.info(
            f"{selected_league} data has not been added yet. "
            "This competition will become available when its "
            "dataset is integrated into TACTIX."
        )

    else:

        league_standings = competitions[selected_league]

        selected_club = st.selectbox(
            "02  |  SELECT CLUB",
            league_standings["club"].tolist(),
            key="player_club"
        )

        club_players = players[
            players["club"] == selected_club
        ].copy()

        if club_players.empty:

            st.warning(
                "No player records were found for this club."
            )

        else:

            club_players = club_players.sort_values(
                by="goals",
                ascending=False
            )

            player_names = sorted(
                club_players["player"].dropna().unique().tolist()
            )

            selected_player = st.selectbox(
                "03  |  SELECT PLAYER",
                player_names,
                key="player_select"
            )

            player = club_players[
                club_players["player"] == selected_player
            ].iloc[0]

            position = player.get("position", "Not recorded")

            if position is None or str(position).strip() == "":
                position = "Not recorded"

            role = get_player_role(position)

            # ==================================
            # PLAYER PROFILE
            # ==================================

            st.divider()
            st.subheader(selected_player.upper())

            st.caption(
                f"{selected_club}  |  "
                f"{selected_league}  |  2023/24 SEASON"
            )

            role_col1, role_col2 = st.columns(2)

            role_col1.metric(
                "RECORDED POSITION",
                str(position)
            )

            role_col2.metric(
                "PLAYER ROLE",
                role.upper()
            )

            # ==================================
            # PERFORMANCE OVERVIEW
            # ==================================

            st.divider()
            st.markdown("### PERFORMANCE OVERVIEW")

            if role == "Goalkeeper":
                overview = [
                    ("MINUTES PLAYED", "minutes", 0),
                    ("SAVES", "gk_Saves", 0),
                    ("SAVE %", "gk_Save%", 1),
                    ("CLEAN SHEETS", "gk_CS", 0)
                ]
            else:
                overview = [
                    ("MINUTES PLAYED", "minutes", 0),
                    ("GOALS", "goals", 0),
                    ("ASSISTS", "assists", 0),
                    ("SHOTS", "shots", 0)
                ]

            overview_columns = st.columns(4)

            for index, (label, column, decimals) in enumerate(overview):
                value = player_number(player, column)

                overview_columns[index].metric(
                    label,
                    display_number(value, decimals)
                )

            # ==================================
            # POSITION-SPECIFIC INTELLIGENCE
            # ==================================

            st.divider()
            st.markdown(f"### {role.upper()} INTELLIGENCE")

            st.caption(
                f"Verified {role.lower()} performance statistics "
                "from the 2023/24 season."
            )

            show_role_metrics(player, role)

            # ==================================
            # ADVANCED ATTACKING METRICS
            # ==================================

            if role in ["Forward", "Midfielder"]:

                st.divider()
                st.markdown("### ADVANCED ATTACKING METRICS")

                attacking_metrics = [
                    ("EXPECTED GOALS", "xg", 2),
                    ("EXPECTED ASSISTS", "xa", 2),
                    ("KEY PASSES", "key_passes", 0),
                    ("NON-PENALTY GOALS", "non_penalty_goals", 0)
                ]

                attacking_columns = st.columns(4)

                for index, (label, column, decimals) in enumerate(
                    attacking_metrics
                ):
                    value = player_number(player, column)

                    attacking_columns[index].metric(
                        label,
                        display_number(value, decimals)
                    )

            # ==================================
            # PERFORMANCE RADAR
            # ==================================

            st.divider()
            st.markdown("### POSITION-SPECIFIC PERFORMANCE RADAR")

            st.caption(
                f"Comparison with other {role.lower()} players "
                "in the loaded Bundesliga dataset."
            )

            radar_chart, radar_labels, radar_scores, actual_values = (
                create_player_radar(
                    player,
                    players,
                    role,
                    T
                )
            )

            if radar_chart is None:

                st.info(
                    "There are not enough verified statistics "
                    "to generate this player's radar chart."
                )

            else:

                radar_col, info_col = st.columns([1.5, 1])

                with radar_col:
                    st.plotly_chart(
                        radar_chart,
                        use_container_width=True,
                        config={"displayModeBar": True}
                    )

                with info_col:
                    st.markdown("#### PLAYER PROFILE")

                    for label, score, actual in zip(
                        radar_labels,
                        radar_scores,
                        actual_values
                    ):
                        st.markdown(f"**{label}**")

                        st.progress(
                            int(max(0, min(100, score)))
                        )

                        st.caption(
                            f"{actual:g} recorded | "
                            f"{score:.0f}th percentile"
                        )

                    st.caption(
                        "Percentiles compare season totals with "
                        "players in the same role. They are not "
                        "per-90 or position-adjusted performance scores."
                    )

            # ==================================
            # PLAYER SHOT MAP
            # ==================================

            st.divider()
            st.markdown("### PLAYER SHOT MAP")

            st.caption(
                "Shot locations and outcomes from the "
                "2023/24 Bundesliga season."
            )

            player_shots = shots[
                shots["player"].astype(str).str.strip()
                == str(selected_player).strip()
            ].copy()

            if player_shots.empty:

                st.info(
                    "No shot-location records are available "
                    "for this player in the loaded dataset."
                )

            else:

                player_shots["understat_xg"] = pd.to_numeric(
                    player_shots["understat_xg"],
                    errors="coerce"
                )

                total_shots = len(player_shots)

                goals_scored = (
                    player_shots["result"] == "Goal"
                ).sum()

                total_shot_xg = player_shots[
                    "understat_xg"
                ].sum()

                shot_col1, shot_col2, shot_col3 = st.columns(3)

                shot_col1.metric("TOTAL SHOTS", total_shots)
                shot_col2.metric("GOALS", int(goals_scored))
                shot_col3.metric(
                    "SHOT xG",
                    display_number(float(total_shot_xg), 2)
                )

                shot_map, plotted_shots = create_player_shot_map(
                    player_shots,
                    T
                )

                if plotted_shots == 0:

                    st.warning(
                        "Shot records exist, but valid coordinates "
                        "are not available for plotting."
                    )

                else:

                    st.plotly_chart(
                        shot_map,
                        use_container_width=True,
                        config={
                            "displayModeBar": True,
                            "scrollZoom": False
                        }
                    )

                    st.caption(
                        "Marker size represents shot xG. "
                        "Hover over a marker for shot details. "
                        "Coordinates are taken directly from Understat."
                    )

            # ==================================
            # POSITION & HEATMAP
            # ==================================

            st.divider()
            st.markdown("### POSITION & HEATMAP")

            st.caption(
                "Recorded positions and playing time across "
                "the 2023/24 Bundesliga season."
            )

            if (
                "player_id" in player.index
                and pd.notna(player["player_id"])
                and "player_id" in player_positions.columns
            ):
                position_records = player_positions[
                    player_positions["player_id"].astype(str)
                    == str(player["player_id"])
                ].copy()

            else:
                position_records = player_positions[
                    player_positions["player"].astype(str).str.strip()
                    == str(selected_player).strip()
                ].copy()

            if "competition" in position_records.columns:
                position_records = position_records[
                    position_records["competition"].astype(str).str.lower()
                    == "bundesliga"
                ]

            if "season" in position_records.columns:
                position_records = position_records[
                    pd.to_numeric(
                        position_records["season"],
                        errors="coerce"
                    ) == 2023
                ]

            if position_records.empty:

                st.info(
                    "No recorded position history is available "
                    "for this player."
                )

            else:

                position_records["appearances"] = pd.to_numeric(
                    position_records["appearances"],
                    errors="coerce"
                ).fillna(0)

                position_records["minutes_played"] = pd.to_numeric(
                    position_records["minutes_played"],
                    errors="coerce"
                ).fillna(0)

                position_records["position"] = (
                    position_records["position"]
                    .astype(str)
                    .str.upper()
                    .str.strip()
                )

                position_summary = (
                    position_records
                    .groupby("position", as_index=False)
                    .agg({
                        "appearances": "sum",
                        "minutes_played": "sum",
                        "goals": "sum",
                        "assists": "sum"
                    })
                )

                total_position_minutes = (
                    position_summary["minutes_played"].sum()
                )

                total_position_appearances = (
                    position_summary["appearances"].sum()
                )

                position_col1, position_col2, position_col3 = (
                    st.columns(3)
                )

                position_col1.metric(
                    "RECORDED APPEARANCES",
                    int(total_position_appearances)
                )

                position_col2.metric(
                    "RECORDED MINUTES",
                    f"{total_position_minutes:,.0f}"
                )

                position_col3.metric(
                    "POSITIONS PLAYED",
                    int(
                        (position_summary["position"] != "SUB").sum()
                    )
                )

                position_chart, mapped_count = (
                    create_position_usage_chart(
                        position_summary,
                        T
                    )
                )

                if mapped_count > 0:

                    st.plotly_chart(
                        position_chart,
                        use_container_width=True,
                        config={
                            "displayModeBar": False
                        }
                    )

                st.caption(
                    "Schematic positional layout. Marker size represents "
                    "recorded minutes in each position. It does not "
                    "represent player tracking or movement coordinates."
                )

                st.markdown("#### POSITION STATISTICS")

                position_table = position_summary.copy()

                position_table["minutes_share"] = (
                    position_table["minutes_played"]
                    / total_position_minutes * 100
                    if total_position_minutes > 0
                    else 0
                )

                position_table = position_table.sort_values(
                    "minutes_played",
                    ascending=False
                )

                position_table = position_table.rename(columns={
                    "position": "POSITION",
                    "appearances": "APPEARANCES",
                    "minutes_played": "MINUTES",
                    "minutes_share": "MINUTES SHARE %",
                    "goals": "GOALS",
                    "assists": "ASSISTS"
                })

                position_table["MINUTES SHARE %"] = (
                    position_table["MINUTES SHARE %"].round(1)
                )

                st.dataframe(
                    position_table[
                        [
                            "POSITION",
                            "APPEARANCES",
                            "MINUTES",
                            "MINUTES SHARE %",
                            "GOALS",
                            "ASSISTS"
                        ]
                    ],
                    hide_index=True,
                    use_container_width=True
                )

                if mapped_count < len(position_summary):
                    st.caption(
                        "Some recorded positions, including substitute "
                        "entries or uncommon codes, appear in the table "
                        "but do not have a mapped pitch location."
                    )

            # ==================================
            # DATA SOURCES
            # ==================================

            st.divider()

            st.caption(
                "PLAYER DATA: UNDERSTAT AND FBREF • BUNDESLIGA 2023/24"
            )

            st.info(
                "Player statistics are matched using player names "
                "and club records. Unavailable statistics are left "
                "blank rather than treated as zero."
            )
