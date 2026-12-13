import streamlit as st
import sys
import os
import re
import ast
import unicodedata
import plotly.graph_objects as go
import pandas as pd
st.set_page_config(
    page_title="TACTIX | Football Intelligence",
    page_icon="⚽",
    layout="wide",
    initial_sidebar_state="expanded"
)
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(PROJECT_ROOT, "src"))
from data_loader import load_bundesliga_data, load_all_competitions, normalize_player_name
from live_api import LEAGUES as LIVE_LEAGUES, fetch_scoreboard, fetch_standings

# Cache the full competition load so Streamlit interactions do not reload
# every CSV, unzip Bundesliga details, and rebuild the historical datasets.
@st.cache_data(show_spinner="Loading TACTIX competitions...")
def load_tactix_data():
    bundesliga = load_bundesliga_data()
    competitions = load_all_competitions(bundesliga)
    return bundesliga, competitions

data, all_competition_data = load_tactix_data()
standings = data["standings"]
players = data["players"].copy()
shots = data["shots"].copy()
player_positions = data["player-positions"].copy()
fixtures = data["fixtures"].copy()
match_statistics = data["match-statistics"].copy()
match_events = data["match-events"].copy()
team_match_logs = data["team-match-logs"].copy()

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
        "borussia monchengladbach": "gladbach",
        "fc heidenheim": "heidenheim",
        "1 fc heidenheim 1846": "heidenheim",
        "fc cologne": "koln",
        "1 fc koln": "koln",
        "koln": "koln",
        "frankfurt": "eintracht frankfurt",
        "bayer 04 leverkusen": "bayer leverkusen",
        "leverkusen": "bayer leverkusen",
        "dortmund": "borussia dortmund",
        "bayern munchen": "bayern munich",
        "fc bayern munchen": "bayern munich",
        "stuttgart": "vfb stuttgart",
        "darmstadt 98": "darmstadt",
        "sv darmstadt 98": "darmstadt",
        "freiburg": "sc freiburg",
        "hoffenheim": "tsg hoffenheim",
        "augsburg": "fc augsburg",
        "wolfsburg": "vfl wolfsburg"
    }
    return replacements.get(name, name)
players["club_key"] = players["club"].apply(normalize_club)

def integrate_fbref_data(base_players, dataset, prefix, columns):
    """Join FBref rows, including players who represented multiple clubs."""
    source = dataset.copy()
    source["club_key"] = source["Squad"].apply(normalize_club)
    available = [column for column in columns if column in source.columns]
    source = source[["player_match_key", "club_key"] + available].copy()
    source = source.drop_duplicates(
        subset=["player_match_key", "club_key"], keep="first"
    )

    base = base_players.copy().reset_index(drop=True)
    base["_base_row"] = range(len(base))
    expanded = base[["_base_row", "player_match_key", "club"]].copy()
    expanded["club_key"] = expanded["club"].fillna("").astype(str).apply(
        lambda value: [normalize_club(part) for part in value.split(",") if part.strip()]
    )
    expanded = expanded.explode("club_key")
    expanded = expanded[expanded["club_key"].astype(str).str.len() > 0]

    matched = expanded.merge(
        source, on=["player_match_key", "club_key"], how="left"
    )
    aggregate = {}
    for column in available:
        matched[column] = pd.to_numeric(matched[column], errors="coerce")
        # Percentages are averaged across the player's club stints; counting
        # statistics and distances are summed across those same stints.
        aggregate[column] = (
            "mean" if column in {"Save%", "Cmp%"}
            else lambda values: values.sum(min_count=1)
        )
    if aggregate:
        grouped = matched.groupby("_base_row").agg(aggregate).rename(
            columns={column: f"{prefix}_{column}" for column in available}
        )
        base = base.merge(grouped, left_on="_base_row", right_index=True, how="left")
    return base.drop(columns=["_base_row"])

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

themes = {
    "PHANTOM": {
        "bg": "#04110f", "sidebar": "#061a17", "accent": "#00d6ad",
        "glow": "#00a98a", "secondary": "#70ffe0", "card": "#0c2521",
        "border": "#175c4e", "text": "#e6fff8", "muted": "#85b7a9",
        "subtitle": "#72d9c4"
    },
    "TACTIX ORIGINAL": {
        "bg": "#080d19", "sidebar": "#0a1120", "accent": "#398bff",
        "glow": "#246bff", "secondary": "#45d9ff", "card": "#111c30",
        "border": "#25334e", "text": "#e8eefc", "muted": "#8193b2",
        "subtitle": "#55d9ee"
    },
    "BLACK & GOLD": {
        "bg": "#090909", "sidebar": "#101010", "accent": "#d6ad55",
        "glow": "#b8862b", "secondary": "#f4d98b", "card": "#191714",
        "border": "#514226", "text": "#fff8e8", "muted": "#b5a989",
        "subtitle": "#e4c777"
    },
    "BLACK & RED": {
        "bg": "#100707", "sidebar": "#170909", "accent": "#ff4545",
        "glow": "#dc2626", "secondary": "#ff7777", "card": "#241010",
        "border": "#652323", "text": "#fff0f0", "muted": "#b88c8c",
        "subtitle": "#ff8989"
    },
}
if st.session_state.get("theme") not in themes:
    st.session_state.theme = "PHANTOM"
if "active_page" not in st.session_state:
    st.session_state.active_page = "Home"
st.sidebar.markdown("""
<div class="brand">
    <span class="brand-symbol">T</span>
    <span>TACTIX</span>
</div>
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
st.markdown(f"""
<style>
/* GLOBAL */
:root {{
    --tactix-bg: {T["bg"]};
    --tactix-sidebar: {T["sidebar"]};
    --tactix-card: {T["card"]};
    --tactix-border: {T["border"]};
    --tactix-accent: {T["accent"]};
    --tactix-secondary: {T["secondary"]};
    --tactix-text: {T["text"]};
    --tactix-muted: {T["muted"]};
}}
.stApp {{
    background:
        radial-gradient(
            ellipse at 75% -15%,
            {T["glow"]}18 0%,
            transparent 42%
        ),
        {T["bg"]};
    color: {T["text"]};
    font-family: "Segoe UI", Arial, sans-serif;
}}
.block-container {{
    max-width: 1500px;
    padding-top: 2rem;
    padding-bottom: 3rem;
    padding-left: 3rem;
    padding-right: 3rem;
}}
header[data-testid="stHeader"] {{
    background: transparent;
}}
    visibility: hidden;
}}
footer {{
    visibility: hidden;
}}
/* SIDEBAR */
[data-testid="stSidebar"] {{
    background: {T["sidebar"]};
    border-right: 1px solid {T["border"]};
    min-width: 275px;
    width: 275px;
}}
[data-testid="stSidebar"] > div:first-child {{
    padding-top: 1.2rem;
}}
.brand {{
    display: flex;
    align-items: center;
    gap: 12px;
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 34px;
    font-weight: 900;
    letter-spacing: 4px;
    color: {T["text"]};
    margin-top: 8px;
    line-height: 1.2;
}}
.brand-symbol {{
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 43px;
    height: 43px;
    border-radius: 11px;
    background: {T["accent"]};
    color: #ffffff;
    font-size: 25px;
    font-weight: 900;
    letter-spacing: 0;
    box-shadow: 0 0 24px {T["glow"]}55;
}}
.brand-subtitle {{
    font-family: "Segoe UI", sans-serif;
    font-size: 10px;
    font-weight: 750;
    letter-spacing: 2.7px;
    color: {T["subtitle"]};
    margin-top: 12px;
    margin-bottom: 24px;
}}
.brand-divider {{
    height: 1px;
    background: {T["border"]};
    margin-bottom: 24px;
}}
.selector-label,
.nav-heading {{
    color: {T["muted"]};
    font-family: "Segoe UI", sans-serif;
    font-size: 10px;
    font-weight: 800;
    letter-spacing: 2px;
    margin-bottom: 10px;
}}
.nav-heading {{
    margin-top: 28px;
    margin-bottom: 12px;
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
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] {{
    color: {T["muted"]};
    font-size: 10px;
    letter-spacing: 1px;
}}
/* TYPOGRAPHY */
h1, h2, h3, h4 {{
    color: {T["text"]} !important;
    font-family: "Segoe UI", Arial, sans-serif !important;
    letter-spacing: -0.4px;
}}
h1 {{
    font-size: 36px !important;
    font-weight: 850 !important;
}}
h2 {{
    font-size: 25px !important;
    font-weight: 800 !important;
}}
h3 {{
    font-size: 19px !important;
    font-weight: 750 !important;
}}
h4 {{
    font-size: 14px !important;
    font-weight: 800 !important;
    letter-spacing: 0.7px !important;
}}
p, label {{
    color: {T["text"]};
}}
[data-testid="stCaptionContainer"] {{
    color: {T["muted"]};
    font-size: 12px;
}}
.stMarkdown {{
    color: {T["text"]};
}}
/* METRIC CARDS */
div[data-testid="stMetric"] {{
    background: linear-gradient(
        145deg,
        {T["card"]},
        {T["bg"]} 150%
    );
    border: 1px solid {T["border"]};
    border-radius: 12px;
    padding: 19px 20px;
    min-height: 112px;
    box-shadow: 0 7px 22px rgba(0,0,0,0.12);
    transition: border-color 0.2s ease, transform 0.2s ease;
}}
div[data-testid="stMetric"]:hover {{
    border-color: {T["accent"]}88;
    transform: translateY(-2px);
}}
div[data-testid="stMetricLabel"] {{
    color: {T["muted"]} !important;
    font-size: 10px !important;
    font-weight: 800 !important;
    letter-spacing: 1.2px !important;
    text-transform: uppercase;
}}
div[data-testid="stMetricValue"] {{
    color: {T["text"]} !important;
    font-size: 27px !important;
    font-weight: 850 !important;
}}
div[data-testid="stMetricDelta"] {{
    font-size: 11px !important;
}}
/* SELECTBOXES AND INPUTS */
div[data-baseweb="select"] > div {{
    background: {T["card"]};
    border: 1px solid {T["border"]};
    border-radius: 9px;
    color: {T["text"]};
}}
div[data-baseweb="select"] > div:hover {{
    border-color: {T["accent"]};
}}
div[data-testid="stTextInput"] input {{
    background: {T["card"]};
    color: {T["text"]};
    border-color: {T["border"]};
    border-radius: 9px;
}}
[data-testid="stRadio"] label {{
    color: {T["text"]};
}}
/* BUTTONS */
.stButton > button {{
    border: 1px solid {T["border"]};
    border-radius: 9px;
    background: {T["card"]};
    color: {T["text"]};
    font-weight: 700;
    transition: all 0.2s ease;
}}
.stButton > button:hover {{
    border-color: {T["accent"]};
    color: {T["text"]};
    background: {T["card"]};
}}
/* TABLES */
[data-testid="stDataFrame"] {{
    border: 1px solid {T["border"]};
    border-radius: 10px;
    overflow: hidden;
}}
[data-testid="stTable"] {{
    border: 1px solid {T["border"]};
    border-radius: 10px;
}}
/* ALERTS */
div[data-testid="stAlert"] {{
    background: {T["card"]};
    border: 1px solid {T["border"]};
    border-radius: 10px;
    color: {T["text"]};
}}
/* DIVIDERS */
hr {{
    border-color: {T["border"]} !important;
    opacity: 0.8;
}}
/* PROGRESS BARS */
div[data-testid="stProgress"] > div > div {{
    background-color: {T["border"]};
    border-radius: 20px;
}}
div[data-testid="stProgress"] > div > div > div {{
    background-color: {T["accent"]};
    border-radius: 20px;
}}
/* CUSTOM HEADER ELEMENTS */
.tactix-topline {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 15px;
    padding: 15px 19px;
    margin-bottom: 24px;
    background: {T["card"]}aa;
    border: 1px solid {T["border"]};
    border-radius: 12px;
}}
.tactix-topline-left {{
    display: flex;
    flex-direction: column;
    gap: 4px;
}}
.tactix-topline-title {{
    color: {T["text"]};
    font-size: 17px;
    font-weight: 850;
    letter-spacing: 1px;
}}
.tactix-topline-subtitle {{
    color: {T["muted"]};
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1.7px;
}}
.tactix-status {{
    display: inline-flex;
    align-items: center;
    gap: 8px;
    color: {T["secondary"]};
    border: 1px solid {T["border"]};
    background: {T["bg"]};
    padding: 8px 12px;
    border-radius: 30px;
    font-size: 10px;
    font-weight: 800;
    letter-spacing: 1px;
    white-space: nowrap;
}}
.tactix-status-dot {{
    width: 7px;
    height: 7px;
    background: {T["secondary"]};
    border-radius: 50%;
    box-shadow: 0 0 10px {T["secondary"]};
}}
.tactix-section-label {{
    color: {T["accent"]};
    font-size: 10px;
    font-weight: 850;
    letter-spacing: 2px;
    margin-bottom: 7px;
}}
.tactix-section-description {{
    color: {T["muted"]};
    font-size: 13px;
    line-height: 1.6;
    margin-bottom: 16px;
}}
.tactix-panel {{
    background: linear-gradient(
        145deg,
        {T["card"]},
        {T["bg"]} 150%
    );
    border: 1px solid {T["border"]};
    border-radius: 13px;
    padding: 19px;
}}
.tactix-panel-title {{
    color: {T["text"]};
    font-size: 13px;
    font-weight: 850;
    letter-spacing: 1px;
    margin-bottom: 7px;
}}
.tactix-panel-subtitle {{
    color: {T["muted"]};
    font-size: 11px;
    line-height: 1.5;
}}
@media (max-width: 900px) {{
    .block-container {{
        padding-left: 1rem;
        padding-right: 1rem;
    }}
    .tactix-topline {{
        align-items: flex-start;
        flex-direction: column;
    }}
}}

/* HOME LANDING PAGE */
.home-hero {{
    position: relative; overflow: hidden; padding: 48px 42px;
    border: 1px solid {T["border"]}; border-radius: 20px;
    background: radial-gradient(ellipse at 82% 18%, {T["glow"]}35 0%, transparent 42%),
                linear-gradient(125deg, {T["card"]} 0%, {T["bg"]} 78%);
    box-shadow: 0 18px 55px rgba(0,0,0,0.22); margin: 10px 0 26px 0;
}}
.home-kicker {{ color: {T["secondary"]}; font-size: 11px; font-weight: 850;
    letter-spacing: 3px; margin-bottom: 17px; }}
.home-title {{ color: {T["text"]}; font-size: clamp(38px, 5vw, 66px);
    line-height: 1.02; font-weight: 950; letter-spacing: -2px; margin: 0; }}
.home-title span {{ color: {T["accent"]}; }}
.home-description {{ max-width: 650px; color: {T["muted"]}; font-size: 15px;
    line-height: 1.8; margin-top: 18px; }}
.home-orbit {{ position: absolute; right: 7%; top: 12%; width: 210px; height: 210px;
    border: 1px solid {T["secondary"]}55; border-radius: 50%;
    box-shadow: 0 0 55px {T["glow"]}22, inset 0 0 45px {T["glow"]}12; }}
.home-orbit:before, .home-orbit:after {{ content: ""; position: absolute;
    border: 1px solid {T["accent"]}55; border-radius: 50%; }}
.home-orbit:before {{ inset: 25px; }}
.home-orbit:after {{ inset: 57px; }}
.home-feature {{ min-height: 150px; padding: 20px; border: 1px solid {T["border"]};
    border-radius: 14px; background: linear-gradient(145deg, {T["card"]}, {T["bg"]}); }}
.home-feature-icon {{ font-size: 23px; margin-bottom: 13px; }}
.home-feature-title {{ color: {T["text"]}; font-size: 14px; font-weight: 850;
    letter-spacing: .7px; margin-bottom: 7px; }}
.home-feature-copy {{ color: {T["muted"]}; font-size: 12px; line-height: 1.6; }}
@media (max-width: 750px) {{
    .home-hero {{ padding: 34px 24px; }}
    .home-orbit {{ opacity: .25; right: -65px; top: 10%; }}
}}


/* Keep pitch visualizations clean and edge-to-edge without the extra card frame. */
.stPlotlyChart, [data-testid="stPlotlyChart"] {{
    background: transparent !important;
    border: 0 !important;
    box-shadow: none !important;
    padding: 0 !important;
}}
.stPlotlyChart > div, [data-testid="stPlotlyChart"] > div {{
    background: transparent !important;
    border: 0 !important;
    box-shadow: none !important;
}}
</style>
""", unsafe_allow_html=True)

PLAYER_DISPLAY_ALIASES = {
    "neymar da silva santos junior": "Neymar Jr.",
    "daniel alves da silva": "Dani Alves",
    "claudio andres bravo munoz": "Claudio Bravo",
    "sergio busquets i burgos": "Sergio Busquets",
    "gerard pique bernabeu": "Gerard Piqué",
    "andres iniesta lujan": "Andrés Iniesta",
    "luis alberto suarez diaz": "Luis Suárez",
    "lionel andres messi cuccittini": "Lionel Messi",
    "javier alejandro mascherano": "Javier Mascherano",
    "sergi roberto carnicer": "Sergi Roberto",
    "cristiano ronaldo dos santos aveiro": "Cristiano Ronaldo",
    "gareth frank bale": "Gareth Bale",
    "francisco roman alarcon suarez": "Isco",
    "danilo luiz da silva": "Danilo",
    "marcelo vieira da silva junior": "Marcelo",
    "james david rodriguez rubio": "James Rodríguez",
    "daniel carvajal ramos": "Dani Carvajal",
    "keylor navas gamboa": "Keylor Navas",
    "kleper laveran lima ferreira": "Pepe",
    "jorge resurreccion merodio": "Koke",
    "diego roberto godin leal": "Diego Godín",
    "juan francisco torres belen": "Juanfran",
    "saul niguez esclapez": "Saúl Ñíguez",
    "fernando jose torres sanz": "Fernando Torres",
    "marco asensio willemsen": "Marco Asensio",
    "lucas perez martinez": "Lucas Pérez",
    "iago aspas juncal": "Iago Aspas",
    "jorge andujar moreno": "Coke",
    "victor machin perez": "Vitolo",
    "vicente iborra de la fuente": "Vicente Iborra",
    "steven n kemboanza mike christopher nzonzi": "Steven Nzonzi",
    "sergio escudero palomo": "Sergio Escudero",
    "sergio rico gonzalez": "Sergio Rico",
    "daniel filipe martins carrico": "Daniel Carriço",
    "jose antonio reyes calderon": "José Antonio Reyes",
    "antoine griezmann": "Antoine Griezmann",
    "yannick ferreira carrasco": "Yannick Carrasco",
    "jan oblak": "Jan Oblak",
    "luciano vietto": "Luciano Vietto",
    "jackson arley martinez valencia": "Jackson Martínez",
    "edwin van der sar": "Edwin van der Sar",
    "adnane tighadouini": "Adnane Tighadouini",
    "francisco guillermo ochoa magana": "Guillermo Ochoa",
    "sergio enrich ametller": "Sergi Enrich",
    "adrian gonzalez morales": "Adrián González",
    "jose luis morales nogales": "José Luis Morales",
    "jose antonio garcia rabasco": "Verza",
    "jefferson andres lerma solis": "Jefferson Lerma",
    "faycal fajr": "Fayçal Fajr",
    "celso borges mora": "Celso Borges",
    "lucas perez martinez": "Lucas Pérez",
    "daniel parejo munoz": "Dani Parejo",
    "francisco alcacer garcia": "Paco Alcácer",
    "santiago mina lorenzo": "Santi Mina",
    "joao pedro cavaco cancelo": "João Cancelo",
    "andre filipe tavares gomes": "André Gomes",
    "gareth frank bale": "Gareth Bale",
    "rodrigo moreno machado": "Rodrigo",
    "jose maria gimenez de vargas": "José Giménez",
    "jorge resurreccion merodio": "Koke",
    "angel martin correa": "Ángel Correa",
    "felipe luis kasmirski": "Filipe Luís",
    "victor sanchez mata": "Víctor Sánchez",
    "gerard moreno balaguero": "Gerard Moreno",
    "roque mesa quevedo": "Roque Mesa",
    "jonathan viera ramos": "Jonathan Viera",
    "pablo for nals malla": "Pablo Fornals",
    "sergio ramos garcia": "Sergio Ramos",
    "jordi alba ramos": "Jordi Alba",
    "manuel agudo duran": "Nolito",
    "carlos henrique casimiro": "Casemiro",
    "marcelo vieira da silva junior": "Marcelo",
    "james david rodriguez rubio": "James Rodríguez",
    "karim benzema": "Karim Benzema",
    "luka modric": "Luka Modrić",
    "raphael varane": "Raphaël Varane",
    "toni kroos": "Toni Kroos",
    "isco": "Isco",
    "marco asensio willemsen": "Marco Asensio",
    "joseba zaldua bengoetxea": "Joseba Zaldúa",
    "mikel oyarzabal ugarte": "Mikel Oyarzabal",
    "gerard moreno balaguero": "Gerard Moreno",
    "alvaro negredo sanchez": "Álvaro Negredo",
    "daniel parejo munoz": "Dani Parejo",
    "rodrigo moreno machado": "Rodrigo",
    "victor sanchez mata": "Víctor Sánchez",
    "francisco medina luna": "Piti",
    "jose antonio garcia rabasco": "Verza",
    "juan carlos martin corral": "Juan Carlos",
    "francisco jose perdomo borges": "Momo",
    "raul garcia escudero": "Raúl García",
    "aritz aduriz zubeldia": "Aritz Aduriz",
    "inaki williams arthuer": "Iñaki Williams",
    "iker muniain goni": "Iker Muniain",
    "juan dominguez lamas": "Juan Domínguez",
    "lucas perez martinez": "Lucas Pérez",
    "adrian lopez alvarez": "Adrián López",
    "denis suarez fernandez": "Denis Suárez",
    "bruno soriano llido": "Bruno Soriano",
    "samuel castillejo azuaga": "Samu Castillejo",
    "cedric bakambu": "Cédric Bakambu",
    "roberto soldado rillo": "Roberto Soldado",
    "jonathan dos santos ramirez": "Jonathan dos Santos",
    "willian jose da silva": "Willian José",
    "jose luis morales nogales": "José Luis Morales",
    "juan francisco garcia garcia": "Juanfran García",
    "adnane tighadouini": "Adnane Tighadouini",
    "charles dias barbosa de oliveira": "Charles",
    "sergio darder moll": "Sergi Darder",
    "roque luis santa cruz cantero": "Roque Santa Cruz",
    "faycal fajr": "Fayçal Fajr",
    "alvaro medran just": "Álvaro Medrán",
    "pablo sarabia garcia": "Pablo Sarabia",
    "marco asensio willemsen": "Marco Asensio",
    "alvaro vazquez garcia": "Álvaro Vázquez",
    "oscar de marcos arana": "Óscar de Marcos",
    "gonzalo castro irizabal": "Gonzalo Castro",
    "pablo hernandez dominguez": "Pablo Hernández",
    "rafael alcantara do nascimento": "Rafinha",
    "juan francisco moreno fuertes": "Juanfran Moreno",
    "juan francisco garcia garcia": "Juanfran",
    "jose luis garcia del pozo": "José Luis García",
    "juan pablo anor acosta": "Juanpi",
    "jose luis morales nogales": "José Luis Morales",
    "victor ruiz torre": "Víctor Ruiz",
    "sergio asenjo andres": "Sergio Asenjo",
    "manu tr igueros munoz": "Manu Trigueros",
    "manuel trigueros munoz": "Manu Trigueros",
    "samuel castillejo azuaga": "Samu Castillejo",
    "jose antonio dorado ramirez": "Chechu Dorado",
    "francisco medina luna": "Piti",
    "antonio garcia aranda": "Toño",
    "antonio latorre grueso": "Lato",
    "francisco rom an alarcon suarez": "Isco",
}

def display_player_name(name):
    """Return a familiar presentation name without changing source identifiers."""
    if name is None or pd.isna(name):
        return "Unknown player"
    original = str(name).strip()
    normalized = unicodedata.normalize("NFKD", original)
    normalized = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    normalized = re.sub(r"[^a-zA-Z0-9]+", " ", normalized).strip().casefold()
    if normalized in PLAYER_DISPLAY_ALIASES:
        return PLAYER_DISPLAY_ALIASES[normalized]
    # StatsBomb often stores several given names and surnames. A first-name
    # + first-surname fallback is much more readable than the full legal name.
    parts = original.split()
    if len(parts) >= 3:
        particles = {"de", "del", "da", "dos", "di", "el", "van", "von"}
        if parts[1].casefold() in particles and len(parts) >= 3:
            return f"{parts[0]} {parts[1]} {parts[2]}"
        return f"{parts[0]} {parts[1]}"
    return original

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
    if pd.isna(position) or str(position).strip().casefold() in {"", "not recorded", "unknown", "nan"}:
        return "Unclassified"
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
            font=dict(size=16, color=theme["text"])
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

def section_heading(title, description=None):
    st.markdown(
        f'<div class="tactix-section-label">{title.upper()}</div>',
        unsafe_allow_html=True
    )
    if description:
        st.markdown(
            f'<div class="tactix-section-description">'
            f'{description}</div>',
            unsafe_allow_html=True
        )

def panel_heading(title, subtitle=None):
    st.markdown(
        f'<div class="tactix-panel">'
        f'<div class="tactix-panel-title">{title}</div>'
        f'<div class="tactix-panel-subtitle">'
        f'{subtitle or ""}</div></div>',
        unsafe_allow_html=True
    )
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


def parse_statsbomb_location(value):
    """Convert a StatsBomb [x, y] location into scaled pitch coordinates."""
    if isinstance(value, (list, tuple)) and len(value) >= 2:
        parts = value
    else:
        try:
            parts = ast.literal_eval(str(value))
        except (ValueError, SyntaxError, TypeError):
            return None, None
    try:
        x = float(parts[0]) * (105.0 / 120.0)
        y = float(parts[1]) * (68.0 / 80.0)
    except (ValueError, TypeError, IndexError):
        return None, None
    if not (0 <= x <= 105 and 0 <= y <= 68):
        return None, None
    return x, y

def create_event_location_map(events, location_column="location", end_column=None, title="Event locations", max_events=250):
    """Draw real StatsBomb event coordinates on a pitch; never infer missing positions."""
    if events is None or events.empty or location_column not in events.columns:
        return None, 0
    plotted = events.copy()
    if len(plotted) > max_events:
        # Sample evenly across the full season instead of taking only the
        # earliest rows, which can over-represent a small run of matches.
        sample_positions = [
            round(index * (len(plotted) - 1) / (max_events - 1))
            for index in range(max_events)
        ] if max_events > 1 else [0]
        plotted = plotted.iloc[sample_positions].copy()
    coords = plotted[location_column].apply(parse_statsbomb_location)
    plotted["_x"] = coords.apply(lambda item: item[0])
    plotted["_y"] = coords.apply(lambda item: item[1])
    plotted = plotted.dropna(subset=["_x", "_y"])
    if plotted.empty:
        return None, 0
    fig = go.Figure()
    add_pitch_background(fig, 105, 68)
    fig.add_shape(type="line", x0=52.5, y0=0, x1=52.5, y1=68, line=dict(color=PITCH_LINE, width=2))
    fig.add_shape(type="circle", x0=43.5, y0=25, x1=61.5, y1=43, line=dict(color=PITCH_LINE, width=2))
    for x0, x1 in [(0, 16.5), (88.5, 105)]:
        fig.add_shape(type="rect", x0=x0, y0=13.84, x1=x1, y1=54.16, line=dict(color=PITCH_LINE, width=2), fillcolor="rgba(0,0,0,0)")
    is_pass_map = bool(end_column and end_column in plotted.columns)
    if is_pass_map:
        line_groups = {
            "Completed": ([], [], "#35c98a"),
            "Incomplete": ([], [], "#f06b73"),
        }
        for _, row in plotted.iterrows():
            ex, ey = parse_statsbomb_location(row[end_column])
            if ex is not None and ey is not None:
                outcome = str(row.get("outcome", "")).strip().lower()
                label = "Incomplete" if outcome and outcome not in {"nan", "none"} else "Completed"
                lx, ly, _ = line_groups[label]
                lx.extend([row["_x"], ex, None])
                ly.extend([row["_y"], ey, None])
        for label, (line_x, line_y, line_color) in line_groups.items():
            if line_x:
                fig.add_trace(go.Scatter(
                    x=line_x, y=line_y, mode="lines",
                    line=dict(color=line_color, width=1.25), opacity=0.62,
                    hoverinfo="skip", name=label
                ))
    else:
        fig.add_trace(go.Histogram2dContour(
            x=plotted["_x"], y=plotted["_y"], ncontours=8,
            colorscale=[[0, "rgba(0,0,0,0)"], [0.25, "rgba(69,184,245,0.12)"], [0.65, "rgba(69,184,245,0.48)"], [1, "rgba(255,190,80,0.82)"]],
            showscale=False, contours=dict(showlines=False), hoverinfo="skip", name="Event density"
        ))
    fig.add_trace(go.Scatter(
        x=plotted["_x"], y=plotted["_y"], mode="markers",
        marker=dict(size=5, color="#f5f7fa", opacity=0.55),
        text=plotted.get("player", pd.Series("Event", index=plotted.index)).astype(str),
        hovertemplate="%{text}<extra></extra>", showlegend=False
    ))
    fig.update_layout(title=dict(text=title.upper(), font=dict(size=14)), height=370,
                      margin=dict(l=2, r=2, t=34, b=2),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor=PITCH_BASE,
                      showlegend=is_pass_map, legend=dict(orientation="h", yanchor="bottom", y=1.01, x=0.5, xanchor="center"),
                      xaxis=dict(range=[0,105], visible=False, fixedrange=True),
                      yaxis=dict(range=[68,0], visible=False, fixedrange=True, scaleanchor="x", scaleratio=1))
    return fig, len(plotted)

def create_player_shot_map(player_shots, theme):
    fig = go.Figure()
    add_pitch_background(fig, 105, 68)
    fig.add_shape(
        type="line",
        x0=52.5, y0=0, x1=52.5, y1=68,
        line=dict(color=PITCH_LINE, width=2)
    )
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
    for x0, x1 in [(0, 16.5), (88.5, 105)]:
        fig.add_shape(
            type="rect",
            x0=x0, y0=13.84, x1=x1, y1=54.16,
            line=dict(color=PITCH_LINE, width=2),
            fillcolor="rgba(0,0,0,0)"
        )
    for x0, x1 in [(0, 5.5), (99.5, 105)]:
        fig.add_shape(
            type="rect",
            x0=x0, y0=24.84, x1=x1, y1=43.16,
            line=dict(color=PITCH_LINE, width=2),
            fillcolor="rgba(0,0,0,0)"
        )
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
        customdata = customdata.fillna("").values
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
            font=dict(size=17, color=theme["text"])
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


def create_match_shot_map(match_shots, home_name, away_name, theme):
    """Plot match shots, using color for team and marker shape for outcome."""
    fig = go.Figure()
    add_pitch_background(fig, 105, 68)

    # Pitch markings.
    fig.add_shape(
        type="line", x0=52.5, y0=0, x1=52.5, y1=68,
        line=dict(color=PITCH_LINE, width=2)
    )
    fig.add_shape(
        type="circle", x0=43.5, y0=25, x1=61.5, y1=43,
        line=dict(color=PITCH_LINE, width=2)
    )
    fig.add_trace(go.Scatter(
        x=[52.5], y=[34], mode="markers",
        marker=dict(size=4, color=PITCH_LINE),
        hoverinfo="skip", showlegend=False
    ))
    for x0, x1 in [(0, 16.5), (88.5, 105)]:
        fig.add_shape(
            type="rect", x0=x0, y0=13.84, x1=x1, y1=54.16,
            line=dict(color=PITCH_LINE, width=2),
            fillcolor="rgba(0,0,0,0)"
        )
    for x0, x1 in [(0, 5.5), (99.5, 105)]:
        fig.add_shape(
            type="rect", x0=x0, y0=24.84, x1=x1, y1=43.16,
            line=dict(color=PITCH_LINE, width=2),
            fillcolor="rgba(0,0,0,0)"
        )

    plot_shots = match_shots.copy()
    for column in ["x", "y", "understat_xg", "minute"]:
        plot_shots[column] = pd.to_numeric(
            plot_shots[column], errors="coerce"
        )
    plot_shots = plot_shots.dropna(subset=["x", "y"])
    plot_shots = plot_shots[
        plot_shots["x"].between(0, 1)
        & plot_shots["y"].between(0, 1)
    ].copy()

    result_symbols = {
        "Goal": "star",
        "SavedShot": "circle",
        "BlockedShot": "x",
        "MissedShots": "diamond",
        "ShotOnPost": "triangle-up"
    }
    team_styles = {
        "h": (home_name, theme["accent"]),
        "a": (away_name, theme["secondary"])
    }

    for side, (team_name, team_color) in team_styles.items():
        group = plot_shots[plot_shots["side"].astype(str).str.lower() == side]
        if group.empty:
            continue

        xg_values = group["understat_xg"].fillna(0).clip(lower=0)
        marker_sizes = (10 + xg_values * 24).clip(10, 25)
        symbols = [
            result_symbols.get(str(result), "circle")
            for result in group["result"]
        ]
        customdata = group[
            ["minute", "player", "result", "understat_xg",
             "situation", "shot_type"]
        ].copy()
        customdata["understat_xg"] = pd.to_numeric(
            customdata["understat_xg"], errors="coerce"
        ).fillna(0)
        customdata = customdata.fillna("").values

        fig.add_trace(go.Scatter(
            x=group["x"] * 105,
            y=group["y"] * 68,
            mode="markers",
            name=team_name,
            marker=dict(
                size=marker_sizes,
                color=team_color,
                symbol=symbols,
                opacity=0.92,
                line=dict(color="#f1f5f9", width=1.1)
            ),
            customdata=customdata,
            hovertemplate=(
                "<b>" + team_name + "</b><br>"
                "%{customdata[1]}<br>"
                "Minute: %{customdata[0]}'<br>"
                "Outcome: %{customdata[2]}<br>"
                "Shot xG: %{customdata[3]:.3f}<br>"
                "Situation: %{customdata[4]}<br>"
                "Shot type: %{customdata[5]}"
                "<extra></extra>"
            )
        ))

    fig.update_layout(
        title=dict(
            text="MATCH SHOT MAP",
            font=dict(size=17, color=theme["text"])
        ),
        paper_bgcolor=theme["bg"],
        plot_bgcolor=PITCH_BASE,
        font=dict(color=theme["text"]),
        height=510,
        margin=dict(l=12, r=12, t=60, b=25),
        legend=dict(
            orientation="h", yanchor="bottom", y=1.02,
            xanchor="center", x=0.5,
            font=dict(color=theme["text"], size=11),
            bgcolor="rgba(0,0,0,0)"
        ),
        xaxis=dict(
            range=[-1, 106], visible=False, fixedrange=True,
            constrain="domain"
        ),
        yaxis=dict(
            range=[-1, 69], visible=False, fixedrange=True,
            scaleanchor="x", scaleratio=1
        )
    )
    return fig, len(plot_shots)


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
    fig.add_shape(
        type="line",
        x0=52.5, y0=0, x1=52.5, y1=68,
        line=dict(color=PITCH_LINE, width=2)
    )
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
    for x0, x1 in [(0, 16.5), (88.5, 105)]:
        fig.add_shape(
            type="rect",
            x0=x0, y0=13.84, x1=x1, y1=54.16,
            line=dict(color=PITCH_LINE, width=2),
            fillcolor="rgba(0,0,0,0)"
        )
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
            font=dict(size=17, color=theme["text"])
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

def create_player_radar(player, league_players, role, theme, competition=None):
    """Build a radar from verified fields available for this player and cohort."""
    role_metrics = {
        "Goalkeeper": [
            ("Saves", "gk_Saves", False),
            ("Save %", "gk_Save%", False),
            ("Clean Sheets", "gk_CS", False),
            ("Goals Conceded", "gk_GA", True),
            ("Penalty Saves", "gk_PKsv", False),
        ],
        "Defender": [
            ("Tackles Won", "def_TklW", False),
            ("Interceptions", "def_Int", False),
            ("Clearances", "def_Clr", False),
            ("Blocks", "def_Blocks", False),
            ("Pass Accuracy", "pass_Cmp%", False),
        ],
        "Midfielder": [
            ("Pass Accuracy", "pass_Cmp%", False),
            ("Key Passes", "pass_KP", False),
            ("Assists", "assists", False),
            (("Total Pass Distance" if competition == "La Liga" else "Progressive Passing"), "pass_PrgDist", False),
            ("Passes Completed", "pass_Cmp", False),
        ],
        "Forward": [
            ("Goals", "goals", False),
            ("Assists", "assists", False),
            ("Expected Goals", "xg", False),
            ("Shots", "shots", False),
            ("Key Passes", "key_passes", False),
        ],
    }

    # The supplied 2008/09 Premier League archive contains season totals, not
    # event-level metrics. Use those real fields so every player can be compared.
    premier_metrics = {
        "Goalkeeper": [
            ("Appearances", "appearances", False),
            ("Minutes", "minutes", False),
            ("Saves", "gk_Saves", False),
            ("Save %", "gk_Save%", False),
            ("Clean Sheets", "gk_CS", False),
            ("Goals Conceded", "gk_GA", True),
            ("Penalty Saves", "gk_PKsv", False),
        ],
        "Defender": [
            ("Appearances", "appearances", False),
            ("Minutes", "minutes", False),
            ("Tackles", "def_Tkl", False),
            ("Interceptions", "def_Int", False),
            ("Clearances", "def_Clr", False),
            ("Blocks", "def_Blocks", False),
            ("Pass Accuracy", "pass_Cmp%", False),
            ("Goals", "goals", False),
        ],
        "Midfielder": [
            ("Appearances", "appearances", False),
            ("Minutes", "minutes", False),
            ("Goals", "goals", False),
            ("Assists", "assists", False),
            ("Key Passes", "pass_KP", False),
            ("Expected Goals", "xg", False),
            ("Non-Penalty xG", "npxg", False),
            ("Passes Completed", "pass_Cmp", False),
            ("Pass Accuracy", "pass_Cmp%", False),
            ("Tackles", "def_Tkl", False),
        ],
        "Forward": [
            ("Appearances", "appearances", False),
            ("Minutes", "minutes", False),
            ("Goals", "goals", False),
            ("Assists", "assists", False),
            ("Shots", "shots", False),
            ("Shots on Target", "shots_on_target", False),
            ("Expected Goals", "xg", False),
            ("Non-Penalty xG", "npxg", False),
            ("Key Passes", "key_passes", False),
            ("Pass Accuracy", "pass_Cmp%", False),
        ],
    }

    if competition == "Premier League":
        candidate_metrics = premier_metrics.get(role, [])
    else:
        candidate_metrics = list(role_metrics.get(role, []))
        # FBref event tables do not cover every Bundesliga player/club pairing.
        # Supplement missing role-specific fields with real season totals from
        # the Understat player table, rather than dropping the whole radar.
        if role == "Goalkeeper":
            fallback_metrics = [
                ("Appearances", "appearances", False),
                ("Minutes", "minutes", False),
                ("Goals", "goals", False),
            ]
        else:
            fallback_metrics = [
                ("Goals", "goals", False),
                ("Assists", "assists", False),
                ("Shots", "shots", False),
                ("Expected Goals", "xg", False),
                ("Expected Assists", "xa", False),
                ("Key Passes", "key_passes", False),
                ("Minutes", "minutes", False),
                ("Appearances", "appearances", False),
            ]
        existing_columns = {metric[1] for metric in candidate_metrics}
        candidate_metrics.extend(
            metric for metric in fallback_metrics
            if metric[1] not in existing_columns
        )

    # Players without a recorded position still get a useful radar based only
    # on fields that exist in their own row; their comparison cohort is all
    # players with valid values for each metric, not a guessed position group.
    if role == "Unclassified":
        candidate_metrics = [
            ("Goals", "goals", False),
            ("Assists", "assists", False),
            ("Shots", "shots", False),
            ("Expected Goals", "xg", False),
            ("Passes Completed", "pass_Cmp", False),
            ("Tackles", "def_Tkl", False),
            ("Interceptions", "def_Int", False),
        ]
        cohort = league_players.copy()
    else:
        if "position" not in league_players.columns:
            return None, [], [], []
        cohort = league_players[
            league_players["position"].apply(get_player_role) == role
        ].copy()

    # Exclude records with no recorded participation when that field exists.
    if "appearances" in cohort.columns:
        played = pd.to_numeric(cohort["appearances"], errors="coerce")
        cohort = cohort[played.gt(0)]

    categories, scores, actual_values = [], [], []
    for label, column, lower_is_better in candidate_metrics:
        if len(categories) >= 6:
            break
        selected_value = player_number(player, column)
        if selected_value is None or column not in cohort.columns:
            continue
        values = pd.to_numeric(cohort[column], errors="coerce").dropna()
        if len(values) < 2:
            continue

        # Mid-rank percentile handles ties consistently, including zero totals.
        equal_count = int(values.eq(selected_value).sum())
        if lower_is_better:
            percentile = (int(values.gt(selected_value).sum()) + equal_count * 0.5) / len(values) * 100
        else:
            percentile = (int(values.lt(selected_value).sum()) + equal_count * 0.5) / len(values) * 100

        categories.append(label)
        scores.append(round(float(percentile), 1))
        actual_values.append(selected_value)

    # A radar with only one or two spokes is misleading; show it only when at
    # least three verified comparisons can be made for this player.
    if len(categories) < 3:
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
            "Player total: %{customdata:.2f}<extra></extra>"
        ),
    ))
    fig.update_layout(
        polar=dict(
            bgcolor=theme["bg"],
            radialaxis=dict(
                visible=True, range=[0, 100], tickvals=[25, 50, 75, 100],
                tickfont=dict(color=theme["muted"], size=9),
                gridcolor=theme["border"], linecolor=theme["border"],
            ),
            angularaxis=dict(
                tickfont=dict(color=theme["text"], size=11),
                gridcolor=theme["border"], linecolor=theme["border"],
            ),
        ),
        paper_bgcolor=theme["bg"],
        font=dict(color=theme["text"]),
        height=440,
        margin=dict(l=55, r=55, t=35, b=35),
        showlegend=False,
    )
    return fig, categories, scores, actual_values

def show_role_metrics(player, role):
    if role not in ROLE_METRICS:
        st.info("A verified playing position is not available, so role-specific metrics are not assigned.")
        return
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
st.sidebar.markdown(
    '<div class="nav-heading">WORKSPACE</div>',
    unsafe_allow_html=True
)
pages = [
    ("⌂  HOME", "Home"),
    ("⚡  LIVE MATCHDAY", "Live Matchday"),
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
st.sidebar.caption("TACTIX  •  LIVE + ANALYTICS")
st.sidebar.caption("3 HISTORICAL COMPETITIONS LOADED")

competitions = {
    league_name: league_data["standings"]
    for league_name, league_data in all_competition_data.items()
}

league_options = list(competitions.keys())
league_seasons = {
    league_name: league_data["season"]
    for league_name, league_data in all_competition_data.items()
}
st.markdown(f"""
<div class="tactix-topline">
    <div class="tactix-topline-left">
        <div class="tactix-topline-title">
            TACTIX <span style="color:{T["accent"]}">/</span>
            FOOTBALL INTELLIGENCE
        </div>
        <div class="tactix-topline-subtitle">
            DATA-DRIVEN FOOTBALL PERFORMANCE PLATFORM
        </div>
    </div>
    <div class="tactix-status">
        <span class="tactix-status-dot"></span>
        LIVE + ANALYTICS MODE
    </div>
</div>
""", unsafe_allow_html=True)

if page == "Home":
    st.markdown(
        f"""
        <div class="home-hero">
            <div class="home-orbit"></div>
            <div class="home-kicker">3 COMPETITIONS  /  FOOTBALL DATA PLATFORM</div>
            <div class="home-title">SEE THE GAME.<br><span>READ THE DATA.</span></div>
            <div class="home-description">
                Welcome to TACTIX — your football intelligence workspace.
                Explore club performance, break down matches and discover
                player insights through data.
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )

    home_stat1, home_stat2, home_stat3, home_stat4 = st.columns(4)
    home_stat1.metric("CLUBS TRACKED", f"{sum(len(v['standings']) for v in all_competition_data.values())}")
    total_player_records = len(players) + sum(
        len(v.get("players", [])) for name, v in all_competition_data.items()
        if name != "Bundesliga" and isinstance(v.get("players"), pd.DataFrame)
    )
    total_shot_records = len(shots) + sum(
        len(v.get("shots", [])) for name, v in all_competition_data.items()
        if name != "Bundesliga" and isinstance(v.get("shots"), pd.DataFrame)
    )
    home_stat2.metric("PLAYER RECORDS*", f"{total_player_records:,}")
    home_stat3.metric("MATCHES", f"{sum(len(v['fixtures']) for v in all_competition_data.values()):,}")
    home_stat4.metric("SHOT RECORDS*", f"{total_shot_records:,}")

    st.markdown("### EXPLORE TACTIX")
    st.caption("Player-season records are available across all three competitions. Shot maps and event-level metrics depend on each season's source data.")

    feature_cols = st.columns(4)
    feature_data = [
        ("📊", "OVERVIEW", "League standings and a snapshot of the available dataset.", "Overview"),
        ("🏟️", "CLUB INTELLIGENCE", "Club profiles, season performance and expected-goal indicators.", "Club Intelligence"),
        ("⚽", "MATCH ANALYSIS", "Match statistics, shot maps, events and player contributions.", "Match Analysis"),
        ("👤", "PLAYER ANALYSIS", "Player profiles, role-based metrics and player comparison.", "Player Analysis")
    ]
    for feature_col, (feature_icon, feature_title, feature_copy, target_page) in zip(feature_cols, feature_data):
        with feature_col:
            st.markdown(
                f'<div class="home-feature">'
                f'<div class="home-feature-icon">{feature_icon}</div>'
                f'<div class="home-feature-title">{feature_title}</div>'
                f'<div class="home-feature-copy">{feature_copy}</div>'
                f'</div>',
                unsafe_allow_html=True
            )
            if st.button(
                f"OPEN {feature_title}",
                key=f"home_open_{target_page}",
                use_container_width=True
            ):
                st.session_state.active_page = target_page
                st.rerun()

    st.divider()
    st.markdown(
        f"""
        <div style="display:flex;justify-content:space-between;gap:15px;flex-wrap:wrap;
                    color:{T['muted']};font-size:11px;letter-spacing:1.2px;">
            <span>TACTIX  /  FOOTBALL INTELLIGENCE</span>
            <span>LOCAL DATA MODE  •  3 COMPETITIONS</span>
        </div>
        """,
        unsafe_allow_html=True
    )

elif page == "Live Matchday":
    st.markdown("## ⚡ Live Matchday & Standings")
    st.caption("Real-time scores, upcoming fixtures, and live league tables (cached 15 min, no API key required).")

    col_sel, col_btn = st.columns([3, 1], vertical_alignment="bottom")
    with col_sel:
        live_league_name = st.selectbox("Select Live Competition", list(LIVE_LEAGUES.keys()), key="live_league_sel")
    with col_btn:
        if st.button("↻ Refresh Live Data", use_container_width=True):
            fetch_scoreboard.clear()
            fetch_standings.clear()
            st.rerun()

    league_code = LIVE_LEAGUES[live_league_name]
    matches, m_err = fetch_scoreboard(league_code)
    standings_df, s_err = fetch_standings(league_code)

    tab_scores, tab_table = st.tabs(["Scores & Fixtures", "Live League Table"])
    with tab_scores:
        if m_err:
            st.warning(m_err)
        elif not matches:
            st.info("No fixtures scheduled in the current scoreboard window.")
        else:
            for m in matches:
                c1, c2, c3 = st.columns([2.5, 1.2, 2.5])
                c1.markdown(f"**{m['Home']}**")
                if m["State"] == "pre":
                    c2.markdown(f"<div style='text-align:center;color:#94A3B8;font-weight:700;'>vs<br><small>{m['Status']}</small></div>", unsafe_allow_html=True)
                else:
                    c2.markdown(f"<div style='text-align:center;font-size:1.15rem;font-weight:800;'>{m['HomeScore']} - {m['AwayScore']}<br><small style='font-size:0.75rem;color:#38BDF8;'>{m['Status']}</small></div>", unsafe_allow_html=True)
                c3.markdown(f"**{m['Away']}**")
                st.divider()

    with tab_table:
        if s_err:
            st.warning(s_err)
        elif standings_df.empty:
            st.info("Standings are not available for this competition right now.")
        else:
            st.dataframe(standings_df, use_container_width=True, hide_index=True)

elif page == "Overview":
    st.title("Command Centre")
    st.caption(
        "A central view of competition data, clubs and player intelligence."
    )
    st.divider()
    section_heading(
        "Dataset overview",
        "A snapshot of the football data currently available in TACTIX."
    )
    col1, col2, col3 = st.columns(3)
    col1.metric(
        "COMPETITIONS AVAILABLE",
        len(competitions)
    )
    col2.metric(
        "CLUBS TRACKED",
        sum(len(v["standings"]) for v in all_competition_data.values())
    )
    col3.metric(
        "PLAYER RECORDS",
        len(players) + sum(
            len(v.get("players", [])) for name, v in all_competition_data.items()
            if name != "Bundesliga" and isinstance(v.get("players"), pd.DataFrame)
        )
    )
    st.divider()
    section_heading(
        "Competition intelligence",
        "Explore the current league standings and team performance."
    )
    league = st.selectbox(
        "SELECT COMPETITION",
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
    st.caption("SEASONS: BUNDESLIGA 2023/24  •  PREMIER LEAGUE 2008/09  •  LA LIGA 2015/16")

elif page == "Club Intelligence":
    st.title("Club Intelligence")
    st.caption(
        "Club profiles, performance indicators and team-level analysis."
    )
    st.divider()
    section_heading(
        "Club selection",
        "Choose a club from any of the three loaded historical competitions."
    )
    league = st.selectbox(
        "SELECT COMPETITION",
        list(competitions.keys()),
        key="club_league"
    )
    selected_standings = competitions[league]
    selected_club = st.selectbox(
        "SELECT CLUB",
        selected_standings["club"].tolist(),
        key="club_select"
    )
    club = selected_standings[
        selected_standings["club"] == selected_club
    ].iloc[0]
    st.divider()
    st.subheader(selected_club.upper())
    st.caption(f"{league}  /  {league_seasons[league]} SEASON")
    club_top_metrics = [
        ("POINTS", int(club["points"])),
        ("GOALS", int(club["gf"])),
        ("GOALS AGAINST", int(club["ga"])),
    ]
    if pd.notna(club.get("xg")):
        club_top_metrics.append(("EXPECTED GOALS", round(float(club["xg"]), 2)))
    club_top_cols = st.columns(len(club_top_metrics))
    for metric_col, (metric_label, metric_value) in zip(club_top_cols, club_top_metrics):
        metric_col.metric(metric_label, metric_value)
    if league == "La Liga":
        team_row = all_competition_data[league]["team_stats"]
        team_row = team_row[team_row["team"] == selected_club]
        if not team_row.empty:
            team_row = team_row.iloc[0]
            st.divider()
            section_heading(
                "Event-data performance",
                "Additional team totals derived from the La Liga 2015/16 StatsBomb event files."
            )
            extra_cols = st.columns(4)
            extra_cols[0].metric("SHOTS", f"{int(team_row['shots']):,}")
            extra_cols[1].metric("SHOTS ON TARGET", f"{int(team_row['shots_on_target']):,}")
            extra_cols[2].metric("PASSES COMPLETED", f"{int(team_row['completed_passes']):,}")
            extra_cols[3].metric("PASS ACCURACY", f"{float(team_row['pass_accuracy']):.1f}%")
            extra_cols2 = st.columns(4)
            extra_cols2[0].metric("INTERCEPTIONS", f"{int(team_row['interceptions']):,}")
            extra_cols2[1].metric("CLEARANCES", f"{int(team_row['clearances']):,}")
            extra_cols2[2].metric("BLOCKS", f"{int(team_row['blocks']):,}")
            extra_cols2[3].metric("BALL RECOVERIES", f"{int(team_row['ball_recoveries']):,}")
            st.caption("These are totals from the available event feed; they are not per-90 rates. Defensive-event totals include several event categories.")
    elif league == "Premier League":
        team_row = all_competition_data[league].get("team_stats", pd.DataFrame())
        team_row = team_row[team_row["team"] == selected_club] if not team_row.empty else team_row
        if not team_row.empty:
            team_row = team_row.iloc[0]
            st.divider()
            section_heading(
                "Attacking analysis",
                "Season output calculated from the 380 recorded league match reports."
            )
            attack_cols = st.columns(4)
            attack_cols[0].metric("SHOTS", f"{int(team_row['shots']):,}")
            attack_cols[1].metric("SHOTS ON TARGET", f"{int(team_row['shots_on_target']):,}")
            attack_cols[2].metric("SHOT ACCURACY", f"{float(team_row['shot_accuracy']):.1f}%")
            attack_cols[3].metric("GOALS / MATCH", f"{float(team_row['goals_per_match']):.2f}")
            attack_cols2 = st.columns(3)
            attack_cols2[0].metric("GOALS SCORED", f"{int(team_row['goals']):,}")
            attack_cols2[1].metric("SHOT CONVERSION", f"{float(team_row['shot_conversion']):.1f}%")
            attack_cols2[2].metric("CORNERS", f"{int(team_row['corners']):,}")

            st.divider()
            section_heading(
                "Defensive analysis",
                "Opponent scoring and shooting totals recorded across the season."
            )
            defence_cols = st.columns(4)
            defence_cols[0].metric("GOALS CONCEDED", f"{int(team_row['goals_conceded']):,}")
            defence_cols[1].metric("CLEAN SHEETS", int(team_row["clean_sheets"]))
            defence_cols[2].metric("SHOTS FACED", f"{int(team_row['shots_faced']):,}")
            defence_cols[3].metric("SHOTS ON TARGET FACED", f"{int(team_row['shots_on_target_faced']):,}")
            st.caption(f"Goals conceded per match: {float(team_row['goals_conceded_per_match']):.2f}")

            passing_defensive_specs = [
                ("PASSES", "passes", 0),
                ("ACCURATE PASSES", "accurate_passes", 0),
                ("PASS ACCURACY", "pass_accuracy", 1),
                ("CROSSES", "crosses", 0),
                ("TACKLES", "tackles", 0),
                ("INTERCEPTIONS", "interceptions", 0),
                ("CLEARANCES", "clearances", 0),
                ("SAVES", "saves", 0),
            ]
            available_passing_defensive = [
                (label, pd.to_numeric(pd.Series([team_row.get(column)]), errors="coerce").iloc[0], decimals)
                for label, column, decimals in passing_defensive_specs
                if pd.notna(pd.to_numeric(pd.Series([team_row.get(column)]), errors="coerce").iloc[0])
            ]
            if available_passing_defensive:
                st.divider()
                section_heading(
                    "Passing and defensive analysis",
                    "Additional team totals from the 11footy historical match-feed archive."
                )
                passing_defence_cols = st.columns(4)
                for metric_index, (label, value, decimals) in enumerate(available_passing_defensive):
                    passing_defence_cols[metric_index % 4].metric(
                        label, display_number(float(value), decimals)
                    )

            st.divider()
            section_heading(
                "Home and away record",
                "Compare results and goals by venue."
            )
            home_col, away_col = st.columns(2)
            with home_col:
                st.markdown("#### HOME")
                st.metric("W – D – L", f"{int(team_row['home_wins'])} – {int(team_row['home_draws'])} – {int(team_row['home_losses'])}")
                st.caption(f"Goals: {int(team_row['home_goals'])} scored · {int(team_row['home_goals_conceded'])} conceded")
            with away_col:
                st.markdown("#### AWAY")
                st.metric("W – D – L", f"{int(team_row['away_wins'])} – {int(team_row['away_draws'])} – {int(team_row['away_losses'])}")
                st.caption(f"Goals: {int(team_row['away_goals'])} scored · {int(team_row['away_goals_conceded'])} conceded")

            st.divider()
            section_heading(
                "Discipline and match activity",
                "Cards, fouls and set-piece opportunities from match reports."
            )
            discipline_cols = st.columns(4)
            discipline_cols[0].metric("YELLOW CARDS", f"{int(team_row['yellows']):,}")
            discipline_cols[1].metric("RED CARDS", f"{int(team_row['reds']):,}")
            discipline_cols[2].metric("FOULS", f"{int(team_row['fouls']):,}")
            discipline_cols[3].metric("MATCHES", int(team_row["matches"]))
            st.caption("Source: Premier League 2008/09 match records. Passing, possession, tackles, interceptions and goalkeeper saves are not present in this CSV, so they are not displayed as invented values.")
    st.divider()
    section_heading(
        "Season performance",
        "Results and expected-performance indicators."
    )
    col1, col2, col3 = st.columns(3)
    col1.metric("WINS", int(club["won"]))
    col2.metric("DRAWS", int(club["drawn"]))
    col3.metric("LOSSES", int(club["lost"]))
    if pd.notna(club["xg"]) and pd.notna(club["xga"]):
        expected_metrics = [
            ("EXPECTED GOALS (xG)", round(float(club["xg"]), 2)),
            ("EXPECTED GOALS AGAINST (xGA)", round(float(club["xga"]), 2)),
        ]
        if pd.notna(club.get("xpts")):
            expected_metrics.append(("EXPECTED POINTS (xPTS)", round(float(club["xpts"]), 2)))
        expected_cols = st.columns(len(expected_metrics))
        for metric_col, (metric_label, metric_value) in zip(expected_cols, expected_metrics):
            metric_col.metric(metric_label, metric_value)
        st.divider()
        section_heading(
            "Attacking efficiency",
            "Compare actual scoring output with expected performance."
        )
        goal_difference = int(club["gf"]) - int(club["ga"])
        xg_difference = round(club["xg"] - club["xga"], 2)
        finishing_difference = round(club["gf"] - club["xg"], 2)
        col1, col2, col3 = st.columns(3)
        col1.metric("GOAL DIFFERENCE", goal_difference)
        col2.metric("xG DIFFERENCE", xg_difference)
        col3.metric("GOALS − xG", finishing_difference)
        st.divider()
        section_heading(
            "Attacking and defensive profile",
            "Actual goals compared with expected goals across the season."
        )
        attack_col, defence_col = st.columns(2)
        with attack_col:
            st.markdown("#### ATTACKING OUTPUT")
            attack_chart = create_performance_chart(
                "Goals Scored vs Expected Goals",
                ["Actual Goals", "Expected Goals"],
                [float(club["gf"]), float(club["xg"])], T
            )
            st.plotly_chart(attack_chart, use_container_width=True)
        with defence_col:
            st.markdown("#### DEFENSIVE RECORD")
            defence_chart = create_performance_chart(
                "Goals Conceded vs Expected",
                ["Goals Against", "Expected Goals Against"],
                [float(club["ga"]), float(club["xga"])], T
            )
            st.plotly_chart(defence_chart, use_container_width=True)
    else:
        st.info(
            "Expected-goals (xG), xGA and xPTS data are not included in this "
            "historical match-results CSV. TACTIX is showing verified results-based "
            "performance instead of estimating those metrics."
        )
        goal_difference = int(club["gf"]) - int(club["ga"])
        col1, col2, col3 = st.columns(3)
        col1.metric("GOAL DIFFERENCE", goal_difference)
        col2.metric("GOALS SCORED", int(club["gf"]))
        col3.metric("GOALS CONCEDED", int(club["ga"]))
        if league == "Premier League":
            st.caption("DATA SOURCE: HISTORICAL MATCH REPORTS + 11FOOTY EVENT ARCHIVE  •  CREDIT: 11FOOTY")
        else:
            st.caption("DATA SOURCE: HISTORICAL MATCH RESULTS  •  " + league + " " + league_seasons[league])

elif page == "Match Analysis":
    st.title("Match Analysis")
    st.caption(
        "Match-level statistics, shot locations, event timeline "
        "and player contributions."
    )
    st.divider()
    match_league = st.selectbox(
        "SELECT COMPETITION",
        league_options,
        key="match_league"
    )
    match_data = all_competition_data[match_league]
    match_season = match_data["season"]
    fixtures = match_data["fixtures"].copy()
    match_statistics = match_data["match-statistics"].copy()
    shots = match_data["shots"].copy()
    match_events = match_data["match-events"].copy()
    team_match_logs = match_data["team-match-logs"].copy()
    # La Liga keeps its original StatsBomb event exports for richer match breakdowns.
    raw_passing_events = match_data.get("passing", pd.DataFrame())
    raw_defensive_events = match_data.get("defense", pd.DataFrame())
    raw_goalkeeping_events = match_data.get("goalkeeping", pd.DataFrame())
    # Premier League 2008/09 has match-level team and player reports, but no
    # event coordinates. Keep those verified reports available to Match Analysis.
    pl_player_match_stats = match_data.get("player-match-stats", pd.DataFrame()).copy()
    pl_team_event_stats = match_data.get("team-event-stats", pd.DataFrame()).copy()

    # Keep fixture IDs numeric and use them as the common match key.
    match_fixtures = fixtures.copy()
    match_fixtures["fixture_id"] = pd.to_numeric(
        match_fixtures["fixture_id"], errors="coerce"
    )
    match_fixtures = match_fixtures.dropna(subset=["fixture_id"]).copy()
    match_fixtures["date_sort"] = pd.to_datetime(
        match_fixtures["date"], errors="coerce"
    )
    match_fixtures = match_fixtures.sort_values(
        ["date_sort", "fixture_id"], ascending=[False, False]
    )

    if match_fixtures.empty:
        st.warning("No match fixtures are available in the loaded dataset.")
    else:
        def match_label(row):
            date_value = (
                row["date_sort"].strftime("%d %b %Y")
                if pd.notna(row["date_sort"])
                else str(row.get("date", "Date unavailable"))
            )
            return (
                f'{date_value}  |  {row["home"]} vs {row["away"]}  '
                f'|  {row["score"]}'
            )

        match_fixtures["match_label"] = match_fixtures.apply(
            match_label, axis=1
        )
        match_options = match_fixtures["match_label"].tolist()
        selected_match_label = st.selectbox(
            f"SELECT {match_league.upper()} MATCH",
            match_options,
            key="match_fixture_select"
        )
        selected_fixture = match_fixtures[
            match_fixtures["match_label"] == selected_match_label
        ].iloc[0]
        fixture_id = int(selected_fixture["fixture_id"])
        home_name = str(selected_fixture["home"])
        away_name = str(selected_fixture["away"])
        score_text = str(selected_fixture["score"])
        match_date = (
            selected_fixture["date_sort"].strftime("%d %B %Y")
            if pd.notna(selected_fixture["date_sort"])
            else str(selected_fixture.get("date", "Date unavailable"))
        )

        score_parts = re.split(r"\s*[-:]\s*", score_text, maxsplit=1)
        try:
            home_goals = int(float(score_parts[0]))
            away_goals = int(float(score_parts[1]))
        except (ValueError, IndexError):
            home_goals = None
            away_goals = None

        st.divider()
        section_heading(
            "Match centre",
            f"{match_date}  /  {match_league} {match_season}  /  Fixture ID {fixture_id}"
        )
        score_col1, score_col2, score_col3 = st.columns([2, 1, 2])
        with score_col1:
            st.markdown(
                f"<div style='text-align:center;padding:18px 8px;"
                f"background:{T['card']};border:1px solid {T['border']};"
                f"border-radius:12px;'>"
                f"<div style='font-size:11px;color:{T['muted']};"
                f"letter-spacing:1.5px;font-weight:800;'>HOME</div>"
                f"<div style='font-size:22px;font-weight:850;"
                f"color:{T['text']};margin-top:8px;'>{home_name}</div>"
                f"</div>",
                unsafe_allow_html=True
            )
        with score_col2:
            st.markdown(
                f"<div style='text-align:center;padding:18px 8px;"
                f"background:{T['bg']};border:1px solid {T['border']};"
                f"border-radius:12px;'>"
                f"<div style='font-size:10px;color:{T['muted']};"
                f"letter-spacing:1.5px;font-weight:800;'>FULL TIME</div>"
                f"<div style='font-size:30px;font-weight:900;"
                f"color:{T['accent']};margin-top:5px;'>{score_text}</div>"
                f"</div>",
                unsafe_allow_html=True
            )
        with score_col3:
            st.markdown(
                f"<div style='text-align:center;padding:18px 8px;"
                f"background:{T['card']};border:1px solid {T['border']};"
                f"border-radius:12px;'>"
                f"<div style='font-size:11px;color:{T['muted']};"
                f"letter-spacing:1.5px;font-weight:800;'>AWAY</div>"
                f"<div style='font-size:22px;font-weight:850;"
                f"color:{T['text']};margin-top:8px;'>{away_name}</div>"
                f"</div>",
                unsafe_allow_html=True
            )

        # Match-specific records are selected by the shared fixture_id.
        fixture_stats = match_statistics.copy()
        fixture_stats["fixture_id"] = pd.to_numeric(
            fixture_stats["fixture_id"], errors="coerce"
        )
        stats_rows = fixture_stats[
            fixture_stats["fixture_id"] == fixture_id
        ]
        stats_row = stats_rows.iloc[0] if not stats_rows.empty else None

        match_shots = shots.copy()
        match_shots["fixture_id"] = pd.to_numeric(
            match_shots["fixture_id"], errors="coerce"
        )
        match_shots = match_shots[
            match_shots["fixture_id"] == fixture_id
        ].copy()

        match_events_for_fixture = match_events.copy()
        match_events_for_fixture["fixture_id"] = pd.to_numeric(
            match_events_for_fixture["fixture_id"], errors="coerce"
        )
        match_events_for_fixture = match_events_for_fixture[
            match_events_for_fixture["fixture_id"] == fixture_id
        ].copy()

        logs = team_match_logs.copy()
        logs["fixture_id"] = pd.to_numeric(
            logs["fixture_id"], errors="coerce"
        )
        logs = logs[logs["fixture_id"] == fixture_id].copy()

        pl_players_for_fixture = pd.DataFrame()
        if match_league == "Premier League" and not pl_player_match_stats.empty:
            if "match_id" in pl_player_match_stats.columns:
                pl_player_match_stats["match_id"] = pd.to_numeric(
                    pl_player_match_stats["match_id"], errors="coerce"
                )
                pl_players_for_fixture = pl_player_match_stats[
                    pl_player_match_stats["match_id"] == fixture_id
                ].copy()

        home_log = logs[
            logs["side"].astype(str).str.lower() == "h"
        ]
        away_log = logs[
            logs["side"].astype(str).str.lower() == "a"
        ]
        home_log = home_log.iloc[0] if not home_log.empty else None
        away_log = away_log.iloc[0] if not away_log.empty else None

        def numeric_value(record, column, default=None):
            if record is None or column not in record.index:
                return default
            value = pd.to_numeric(record[column], errors="coerce")
            return default if pd.isna(value) else float(value)

        home_xg = pd.to_numeric(
            selected_fixture.get("home_xg"), errors="coerce"
        )
        away_xg = pd.to_numeric(
            selected_fixture.get("away_xg"), errors="coerce"
        )
        home_xg = None if pd.isna(home_xg) else float(home_xg)
        away_xg = None if pd.isna(away_xg) else float(away_xg)

        st.divider()
        section_heading(
            "Match statistics",
            "Recorded match statistics for both teams. xG is taken from "
            "the fixture dataset; shots, shots on target, deep completions "
            "and PPDA are taken from the match-statistics dataset."
        )

        if stats_row is None:
            st.info(
                "The selected fixture has no matching match-statistics row."
            )
        else:
            stat_rows = [
                ("Expected goals (xG)", home_xg, away_xg, 2),
                (
                    "Shots",
                    numeric_value(stats_row, "home_shots"),
                    numeric_value(stats_row, "away_shots"),
                    0
                ),
                (
                    "Shots on target",
                    numeric_value(stats_row, "home_shots_on_target"),
                    numeric_value(stats_row, "away_shots_on_target"),
                    0
                ),
                (
                    "Deep completions",
                    numeric_value(stats_row, "home_deep"),
                    numeric_value(stats_row, "away_deep"),
                    0
                ),
                (
                    "PPDA",
                    numeric_value(stats_row, "home_ppda"),
                    numeric_value(stats_row, "away_ppda"),
                    2
                ),
                ("Fouls", numeric_value(stats_row, "home_fouls"), numeric_value(stats_row, "away_fouls"), 0),
                ("Corners", numeric_value(stats_row, "home_corners"), numeric_value(stats_row, "away_corners"), 0),
                ("Passes", numeric_value(stats_row, "home_passes"), numeric_value(stats_row, "away_passes"), 0),
                ("Accurate passes", numeric_value(stats_row, "home_accurate_passes"), numeric_value(stats_row, "away_accurate_passes"), 0),
                ("Pass accuracy %", numeric_value(stats_row, "home_pass_accuracy"), numeric_value(stats_row, "away_pass_accuracy"), 1),
                ("Crosses", numeric_value(stats_row, "home_crosses"), numeric_value(stats_row, "away_crosses"), 0),
                ("Accurate long balls", numeric_value(stats_row, "home_accurate_long_balls"), numeric_value(stats_row, "away_accurate_long_balls"), 0),
                ("Tackles", numeric_value(stats_row, "home_tackles"), numeric_value(stats_row, "away_tackles"), 0),
                ("Interceptions", numeric_value(stats_row, "home_interceptions"), numeric_value(stats_row, "away_interceptions"), 0),
                ("Clearances", numeric_value(stats_row, "home_clearances"), numeric_value(stats_row, "away_clearances"), 0),
                ("Saves", numeric_value(stats_row, "home_saves"), numeric_value(stats_row, "away_saves"), 0),
                ("Yellow cards", numeric_value(stats_row, "home_yellow_cards", numeric_value(stats_row, "home_yellows")), numeric_value(stats_row, "away_yellow_cards", numeric_value(stats_row, "away_yellows")), 0),
                ("Red cards", numeric_value(stats_row, "home_red_cards", numeric_value(stats_row, "home_reds")), numeric_value(stats_row, "away_red_cards", numeric_value(stats_row, "away_reds")), 0)
            ]
            available_stat_rows = [
                (label, home_value, away_value, decimals)
                for label, home_value, away_value, decimals in stat_rows
                if home_value is not None and away_value is not None
            ]
            if available_stat_rows:
                stat_table = pd.DataFrame([
                    {
                        "METRIC": label,
                        home_name.upper(): f"{home_value:.{decimals}f}",
                        away_name.upper(): f"{away_value:.{decimals}f}"
                    }
                    for label, home_value, away_value, decimals in available_stat_rows
                ])
                st.dataframe(
                    stat_table,
                    hide_index=True,
                    use_container_width=True
                )

            match_summary_metrics = [
                ("TOTAL SHOTS", f"{numeric_value(stats_row, 'home_shots', 0) + numeric_value(stats_row, 'away_shots', 0):.0f}"),
                ("SHOTS ON TARGET", f"{numeric_value(stats_row, 'home_shots_on_target', 0) + numeric_value(stats_row, 'away_shots_on_target', 0):.0f}"),
                ("SHOT RECORDS", f"{len(match_shots):,}"),
            ]
            if home_xg is not None and away_xg is not None:
                match_summary_metrics.insert(2, ("TOTAL xG", f"{home_xg + away_xg:.2f}"))
            metric_cols = st.columns(len(match_summary_metrics))
            for metric_col, (metric_label, metric_value) in zip(metric_cols, match_summary_metrics):
                metric_col.metric(metric_label, metric_value)

        # StatsBomb exports contain more team-level event detail than the
        # shared match-statistics schema. Show those verified La Liga values here.
        if match_league == "La Liga":
            st.divider()
            section_heading(
                "La Liga event breakdown",
                "Additional team totals calculated directly from the available "
                "2015/16 StatsBomb passing, defensive and goalkeeper event exports."
            )
            event_team_rows = {
                home_name: {"PASSES": 0, "COMPLETED": 0, "PASS ACC.": None,
                            "TACKLES": 0, "INTERCEPTIONS": 0, "CLEARANCES": 0,
                            "BLOCKS": 0, "FOULS": 0, "SAVES": 0},
                away_name: {"PASSES": 0, "COMPLETED": 0, "PASS ACC.": None,
                            "TACKLES": 0, "INTERCEPTIONS": 0, "CLEARANCES": 0,
                            "BLOCKS": 0, "FOULS": 0, "SAVES": 0}
            }

            def fixture_event_rows(frame):
                if frame is None or frame.empty or "match_id" not in frame.columns:
                    return pd.DataFrame()
                ids = pd.to_numeric(frame["match_id"], errors="coerce")
                return frame.loc[ids == fixture_id].copy()

            pass_events_match = fixture_event_rows(raw_passing_events)
            if not pass_events_match.empty and {"team", "outcome"}.issubset(pass_events_match.columns):
                pass_events_match["completed_event"] = pass_events_match["outcome"].isna().astype(int)
                pass_summary = pass_events_match.groupby("team").agg(
                    passes=("event_id", "count"),
                    completed=("completed_event", "sum")
                )
                for team, values in pass_summary.iterrows():
                    if team in event_team_rows:
                        event_team_rows[team]["PASSES"] = int(values["passes"])
                        event_team_rows[team]["COMPLETED"] = int(values["completed"])
                        event_team_rows[team]["PASS ACC."] = (
                            round(values["completed"] / values["passes"] * 100, 1)
                            if values["passes"] else None
                        )

            defense_events_match = fixture_event_rows(raw_defensive_events)
            if not defense_events_match.empty and "team" in defense_events_match.columns:
                for team, group in defense_events_match.groupby("team"):
                    if team not in event_team_rows:
                        continue
                    action = group.get("action", pd.Series("", index=group.index)).astype(str)
                    detail = group.get("detail_type", pd.Series("", index=group.index)).astype(str)
                    event_team_rows[team]["TACKLES"] = int(((action == "Duel") & (detail == "Tackle")).sum())
                    event_team_rows[team]["INTERCEPTIONS"] = int((action == "Interception").sum())
                    event_team_rows[team]["CLEARANCES"] = int((action == "Clearance").sum())
                    event_team_rows[team]["BLOCKS"] = int((action == "Block").sum())
                    event_team_rows[team]["FOULS"] = int((action == "Foul Committed").sum())

            gk_events_match = fixture_event_rows(raw_goalkeeping_events)
            if not gk_events_match.empty and "team" in gk_events_match.columns:
                save_actions = {
                    "Shot Saved", "Shot Saved Off Target", "Shot Saved to Post",
                    "Penalty Saved", "Save"
                }
                for team, group in gk_events_match.groupby("team"):
                    if team in event_team_rows and "action" in group.columns:
                        event_team_rows[team]["SAVES"] = int(group["action"].isin(save_actions).sum())

            event_breakdown = pd.DataFrame([
                {"TEAM": team, **values} for team, values in event_team_rows.items()
            ])
            st.dataframe(event_breakdown, hide_index=True, use_container_width=True)
            st.caption(
                "Pass completion is calculated from passes with no recorded failure outcome. "
                "Defensive actions and saves are event counts, not official provider totals. "
                "Missing event categories remain unavailable rather than being estimated."
            )

            if not pass_events_match.empty:
                st.markdown("**Passing map**")
                pass_map, pass_count = create_event_location_map(
                    pass_events_match, location_column="location", end_column="end_location",
                    title="Recorded pass origins and destinations", max_events=260
                )
                if pass_map is not None:
                    st.plotly_chart(pass_map, use_container_width=True, config={"displayModeBar": False})
                    st.caption(f"Showing {pass_count:,} recorded pass locations from this match (capped for performance).")

            if not defense_events_match.empty:
                st.markdown("**Defensive activity map**")
                defense_map, defense_count = create_event_location_map(
                    defense_events_match, location_column="location",
                    title="Recorded defensive action locations", max_events=260
                )
                if defense_map is not None:
                    st.plotly_chart(defense_map, use_container_width=True, config={"displayModeBar": False})
                    st.caption(f"Showing {defense_count:,} recorded defensive-action locations. These are event locations, not player-tracking heatmaps.")

            if not gk_events_match.empty:
                st.markdown("**Goalkeeper action map**")
                gk_map, gk_count = create_event_location_map(
                    gk_events_match, location_column="location",
                    title="Recorded goalkeeper action locations", max_events=180
                )
                if gk_map is not None:
                    st.plotly_chart(gk_map, use_container_width=True, config={"displayModeBar": False})
                    st.caption(f"Showing {gk_count:,} recorded goalkeeper-action locations.")

        # The 2008/09 archive contains team match reports with passing,
        # possession and defensive totals. These are useful match analytics,
        # but they are not event coordinates and must not be drawn as heatmaps.
        if match_league == "Premier League" and stats_row is not None:
            st.divider()
            section_heading(
                "Team performance analysis",
                "Verified 2008/09 match-report totals. These are team aggregates, not player tracking data."
            )
            comparison_groups = [
                ("Passing", [
                    ("Passes", "home_passes", "away_passes"),
                    ("Accurate passes", "home_accurate_passes", "away_accurate_passes"),
                    ("Crosses", "home_crosses", "away_crosses"),
                    ("Accurate crosses", "home_accurate_crosses", "away_accurate_crosses"),
                    ("Long balls", "home_long_balls", "away_long_balls"),
                    ("Accurate long balls", "home_accurate_long_balls", "away_accurate_long_balls"),
                ]),
                ("Defensive work", [
                    ("Tackles", "home_tackles", "away_tackles"),
                    ("Effective tackles", "home_effective_tackles", "away_effective_tackles"),
                    ("Interceptions", "home_interceptions", "away_interceptions"),
                    ("Clearances", "home_clearances", "away_clearances"),
                    ("Effective clearances", "home_effective_clearances", "away_effective_clearances"),
                    ("Saves", "home_saves", "away_saves"),
                ])
            ]
            for group_title, metric_specs in comparison_groups:
                chart_rows = []
                for label, home_col, away_col in metric_specs:
                    h_value = numeric_value(stats_row, home_col)
                    a_value = numeric_value(stats_row, away_col)
                    if h_value is not None and a_value is not None:
                        chart_rows.append({"METRIC": label, home_name: h_value, away_name: a_value})
                if chart_rows:
                    st.markdown(f"**{group_title}**")
                    chart_frame = pd.DataFrame(chart_rows).set_index("METRIC")
                    st.bar_chart(chart_frame, use_container_width=True)
                else:
                    st.caption(f"No {group_title.lower()} totals were recorded for this fixture.")
            possession_home = numeric_value(stats_row, "home_possession_percent")
            possession_away = numeric_value(stats_row, "away_possession_percent")
            if possession_home is not None and possession_away is not None:
                possession_cols = st.columns(2)
                possession_cols[0].metric(f"{home_name} possession", f"{possession_home:.1f}%")
                possession_cols[1].metric(f"{away_name} possession", f"{possession_away:.1f}%")
            st.caption("Source: 11footy team match reports, 2008/09. Team totals are shown as supplied; no player-level locations are inferred.")

        st.divider()
        section_heading(
            "Shot analysis",
            "Each marker represents a recorded shot. Marker color identifies "
            "the team, marker shape identifies the outcome, and marker size "
            "scales with the available shot xG value."
        )
        if match_shots.empty:
            st.info("No shot-location records were found for this fixture.")
        else:
            shot_map, plotted_match_shots = create_match_shot_map(
                match_shots,
                home_name,
                away_name,
                T
            )
            if plotted_match_shots:
                st.plotly_chart(
                    shot_map,
                    use_container_width=True,
                    config={
                        "displayModeBar": True,
                        "displaylogo": False,
                        "scrollZoom": False
                    }
                )
            else:
                st.warning(
                    "Shot records exist, but valid shot coordinates "
                    "are not available for this match."
                )
            if match_league == "La Liga":
                st.caption(
                    "Shot locations and individual shot xG are from the available StatsBomb event files. "
                    "The xG totals are sums of the recorded shot events."
                )
            elif match_league == "Premier League":
                st.caption(
                    "Premier League 2008/09 shot coordinates and individual shot xG are not available in the current local dataset. "
                    "The team shot totals above come from historical match reports. Credit: 11footy for archived match-report data."
                )
            else:
                st.caption(
                    "Shot locations and individual shot xG are from Understat. "
                    "The fixture-level xG figures above are retained from the "
                    "fixtures dataset and may not exactly equal the sum of "
                    "the displayed shot records."
                )

        st.divider()
        section_heading(
            "Player contributions",
            "Players with at least one recorded shot in this match."
        )
        if match_league == "Premier League" and not pl_players_for_fixture.empty:
            contribution_columns = {
                "player": "PLAYER", "club": "TEAM", "minutes_played": "MINUTES",
                "goals": "GOALS", "assists": "ASSISTS", "shots": "SHOTS",
                "shots_on_target": "SHOTS ON TARGET", "key_passes": "KEY PASSES",
                "fouls_committed": "FOULS", "yellow_cards": "YELLOW CARDS",
                "red_cards": "RED CARDS", "saves": "SAVES"
            }
            available_columns = [
                column for column in contribution_columns
                if column in pl_players_for_fixture.columns
            ]
            contributions = pl_players_for_fixture[
                (pd.to_numeric(pl_players_for_fixture.get("appeared", 1), errors="coerce").fillna(0) == 1)
                | (pd.to_numeric(pl_players_for_fixture.get("minutes_played", 0), errors="coerce").fillna(0) > 0)
            ][available_columns].copy()
            contributions.rename(columns=contribution_columns, inplace=True)
            if "PLAYER" in contributions.columns:
                contributions["PLAYER"] = contributions["PLAYER"].apply(display_player_name)
            sort_columns = [c for c in ["GOALS", "ASSISTS", "SHOTS", "MINUTES"] if c in contributions.columns]
            if sort_columns:
                contributions.sort_values(sort_columns, ascending=[False] * len(sort_columns), inplace=True)
            st.dataframe(contributions, hide_index=True, use_container_width=True)
            st.caption("Source: 11footy 2008/09 player match reports. Only players recorded as appearing are displayed.")
        elif match_shots.empty:
            st.info("No player shot contributions are available.")
        else:
            player_shot_rows = match_shots.copy()
            player_shot_rows["understat_xg"] = pd.to_numeric(
                player_shot_rows["understat_xg"], errors="coerce"
            ).fillna(0)
            player_shot_rows["is_goal"] = (
                player_shot_rows["result"].astype(str) == "Goal"
            ).astype(int)
            player_shot_rows["side_label"] = player_shot_rows["side"].map({
                "h": home_name,
                "a": away_name
            }).fillna("Unknown")
            player_contributions = (
                player_shot_rows.groupby(
                    ["player", "side_label"], dropna=False, as_index=False
                )
                .agg(
                    SHOTS=("shot_id", "count"),
                    GOALS=("is_goal", "sum"),
                    **{"SHOT xG": ("understat_xg", "sum")}
                )
                .sort_values(
                    ["GOALS", "SHOT xG", "SHOTS"],
                    ascending=[False, False, False]
                )
            )
            player_contributions["SHOT xG"] = (
                player_contributions["SHOT xG"].round(2)
            )
            player_contributions = player_contributions.rename(columns={
                "player": "PLAYER",
                "side_label": "TEAM"
            })
            player_contributions["PLAYER"] = player_contributions["PLAYER"].apply(display_player_name)
            st.dataframe(
                player_contributions,
                hide_index=True,
                use_container_width=True
            )
            st.caption(
                "This table summarizes players with recorded shots in the match. "
                "Full appearance, passing and assist totals are calculated from "
                "the season event and lineup records."
            )

        st.divider()
        section_heading(
            "Match timeline",
            (
                "Goals, cards and substitutions from the full StatsBomb event and lineup records."
                if match_league == "La Liga"
                else "Recorded match events. Premier League 2008/09 event minutes are unavailable."
                if match_league == "Premier League"
                else "Goals, cards and substitutions recorded for the selected fixture."
            )
        )
        if match_league == "Premier League" and not pl_players_for_fixture.empty:
            pl_event_rows = []
            for _, player_row in pl_players_for_fixture.iterrows():
                player_label = display_player_name(player_row.get("player", "Unknown player"))
                team_label = str(player_row.get("club", "Unknown"))
                goals_value = pd.to_numeric(player_row.get("goals", 0), errors="coerce")
                yellow_value = pd.to_numeric(player_row.get("yellow_cards", 0), errors="coerce")
                red_value = pd.to_numeric(player_row.get("red_cards", 0), errors="coerce")
                if pd.notna(goals_value) and goals_value > 0:
                    pl_event_rows.append({"MINUTE": "—", "EVENT": "GOAL", "TEAM": team_label,
                                          "DETAIL": f"{player_label} ({int(goals_value)})"})
                if pd.notna(yellow_value) and yellow_value > 0:
                    pl_event_rows.append({"MINUTE": "—", "EVENT": "YELLOW CARD", "TEAM": team_label,
                                          "DETAIL": player_label})
                if pd.notna(red_value) and red_value > 0:
                    pl_event_rows.append({"MINUTE": "—", "EVENT": "RED CARD", "TEAM": team_label,
                                          "DETAIL": player_label})
            if pl_event_rows:
                st.dataframe(pd.DataFrame(pl_event_rows), hide_index=True, use_container_width=True)
                st.caption("Player match reports record goals and cards, but do not provide event minutes. Substitutions and exact timings are therefore omitted.")
            else:
                st.info("No goal or card events were recorded in the available player match reports.")
        elif match_events_for_fixture.empty:
            st.info("No event records were found for this fixture.")
        else:
            timeline = match_events_for_fixture.copy()
            timeline["minute_sort"] = pd.to_numeric(
                timeline["minute"], errors="coerce"
            )
            timeline = timeline.sort_values(
                ["minute_sort", "event_type"], na_position="last"
            )
            timeline_rows = []
            for _, event in timeline.iterrows():
                event_type = str(event.get("event_type", "")).lower()
                side = str(event.get("team_side", "")).lower()
                team_name = (
                    home_name if side == "home"
                    else away_name if side == "away"
                    else "Unknown"
                )
                minute_value = event.get("minute", "")
                minute_text = (
                    f"{int(float(minute_value))}'"
                    if pd.notna(minute_value)
                    and str(minute_value).strip() != ""
                    else "—"
                )
                player_name = (
                    display_player_name(event.get("player"))
                    if pd.notna(event.get("player"))
                    else "Unknown player"
                )
                if event_type == "goal":
                    event_label = "GOAL"
                    score_value = event.get("score")
                    detail = (
                        f"{player_name}  •  {score_value}"
                        if pd.notna(score_value)
                        else player_name
                    )
                elif event_type == "card":
                    card_type = str(event.get("card_type", "card")).replace(" Card", "").upper()
                    event_label = f"{card_type} CARD"
                    detail = player_name
                elif event_type == "substitution":
                    event_label = "SUBSTITUTION"
                    player_off = event.get("player_off")
                    if pd.notna(player_off):
                        detail = f"{player_name} on  /  {player_off} off"
                    else:
                        detail = player_name
                else:
                    event_label = event_type.upper() or "EVENT"
                    detail = player_name

                timeline_rows.append({
                    "MINUTE": minute_text,
                    "EVENT": event_label,
                    "TEAM": team_name,
                    "DETAIL": detail
                })

            st.dataframe(
                pd.DataFrame(timeline_rows),
                hide_index=True,
                use_container_width=True
            )

        st.divider()
        section_heading(
            "Match insights",
            "A quick comparison generated from the recorded match figures."
        )
        insight_messages = []
        if home_xg is not None and away_xg is not None:
            xg_gap = abs(home_xg - away_xg)
            if xg_gap < 0.10:
                insight_messages.append(
                    f"Expected goals were close: {home_name} "
                    f"{home_xg:.2f} and {away_name} {away_xg:.2f}."
                )
            elif home_xg > away_xg:
                insight_messages.append(
                    f"{home_name} recorded the higher xG "
                    f"({home_xg:.2f} vs {away_xg:.2f})."
                )
            else:
                insight_messages.append(
                    f"{away_name} recorded the higher xG "
                    f"({away_xg:.2f} vs {home_xg:.2f})."
                )

        if stats_row is not None:
            home_shots_value = numeric_value(stats_row, "home_shots")
            away_shots_value = numeric_value(stats_row, "away_shots")
            if (
                home_shots_value is not None
                and away_shots_value is not None
            ):
                if home_shots_value > away_shots_value:
                    insight_messages.append(
                        f"{home_name} recorded more shots "
                        f"({home_shots_value:.0f} to {away_shots_value:.0f})."
                    )
                elif away_shots_value > home_shots_value:
                    insight_messages.append(
                        f"{away_name} recorded more shots "
                        f"({away_shots_value:.0f} to {home_shots_value:.0f})."
                    )
                else:
                    insight_messages.append(
                        f"Both teams recorded {home_shots_value:.0f} shots."
                    )

        if insight_messages:
            for insight in insight_messages:
                st.markdown(f"- {insight}")
        else:
            st.info("There are not enough recorded figures to generate insights.")

        if match_league == "Bundesliga":
            st.caption("DATA SOURCES: UNDERSTAT FIXTURES, SHOTS, MATCH STATISTICS, MATCH EVENTS AND TEAM MATCH LOGS  •  BUNDESLIGA 2023/24")
        elif match_league == "La Liga":
            st.caption("DATA SOURCES: STATSBOMB MATCH DETAILS, EVENT FEED AND LINEUPS  •  LA LIGA 2015/16. Deep completions count completed non-cross passes ending within 20m of goal; PPDA uses opponent passes per defensive action in the pressing zone. Cards and corners are read from lineup and pass events.")
        else:
            st.caption(f"DATA SOURCE: HISTORICAL MATCH RESULTS AND MATCH STATISTICS  •  {match_league.upper()} {match_season}. Shot maps, event timelines and player shot contributions are not present in this CSV.")

elif page == "Player Analysis":
    st.title("Player Intelligence")
    st.caption(
        "Individual performance, role-specific statistics and positional insights."
    )
    st.divider()
    section_heading(
        "Player selection",
        "Choose a competition, club and player to open the player profile."
    )
    selected_league = st.selectbox(
        "01  /  SELECT LEAGUE",
        league_options,
        key="player_league"
    )
    if selected_league == "La Liga":
        profile_data = all_competition_data["La Liga"]
        profile_players = profile_data["players"].copy()
        profile_shots = profile_data["shots"].copy()
        profile_positions = profile_data.get("player-positions", pd.DataFrame()).copy()
        profile_season = league_seasons[selected_league]
        profile_source = "STATSBOMB EVENT AND LINEUP EXPORTS"
    elif selected_league == "Premier League":
        profile_data = all_competition_data["Premier League"]
        profile_players = profile_data["players"].copy()
        profile_shots = profile_data.get("map_shots", profile_data["shots"]).copy()
        profile_positions = profile_data.get("player-positions", pd.DataFrame()).copy()
        profile_season = league_seasons[selected_league]
        profile_source = "11FOOTY PLAYER + TRACKED SHOT ARCHIVE"
    else:
        profile_data = all_competition_data["Bundesliga"]
        profile_players = profile_data["players"].copy()
        profile_shots = profile_data.get("map_shots", pd.DataFrame()).copy()
        if profile_shots.empty:
            profile_shots = shots.copy()
        profile_positions = player_positions
        profile_season = league_seasons[selected_league]
        profile_source = "UNDERSTAT + STATSBOMB EVENT LOCATIONS"

    if profile_players.empty:
        st.warning(f"No {selected_league} player records are available in the loaded dataset.")
    else:
        league_standings = competitions[selected_league]
        selected_club = st.selectbox(
            "02  /  SELECT CLUB",
            league_standings["club"].tolist(),
            key="player_club"
        )
        def player_belongs_to_club(club_value, chosen_club):
            # Understat stores some transferred Bundesliga players as a
            # comma-separated list of clubs for the full season.
            clubs_for_player = [
                part.strip() for part in str(club_value).split(",")
                if part.strip()
            ]
            chosen_key = normalize_club(chosen_club)
            return any(normalize_club(part) == chosen_key for part in clubs_for_player)

        club_players = profile_players[
            profile_players["club"].apply(
                lambda value: player_belongs_to_club(value, selected_club)
            )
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
            player_names = (
                club_players["player"].dropna().unique().tolist()
            )

            # Keep selected club legends at the top of the player lists.
            # Sorting uses presentation names, while source names/IDs remain
            # untouched for all data joins and calculations.
            featured_player_orders = {
                # These are season-specific legends and standout players.
                # The list is applied only after filtering to the selected club,
                # so every other player remains available alphabetically.
                "Bundesliga": [
                    "Harry Kane",
                    "Florian Wirtz",
                    "Jamal Musiala",
                    "Serhou Guirassy",
                    "Victor Boniface",
                    "Xavi Simons",
                    "Joshua Kimmich",
                    "Manuel Neuer",
                    "Leroy Sané",
                    "Granit Xhaka",
                    "Álex Grimaldo",
                    "Deniz Undav",
                    "Loïs Openda",
                    "Dani Olmo",
                    "Mats Hummels",
                    "Marco Reus",
                    "Gregor Kobel",
                    "Niclas Füllkrug",
                    "Thomas Müller",
                ],
                "La Liga": [
                    "Lionel Messi",
                    "Cristiano Ronaldo",
                    "Neymar Jr.",
                    "Luis Suárez",
                    "Andrés Iniesta",
                    "Luka Modrić",
                    "Toni Kroos",
                    "Karim Benzema",
                    "Gareth Bale",
                    "Antoine Griezmann",
                    "Sergio Ramos",
                    "Gerard Piqué",
                    "Sergio Busquets",
                    "Jordi Alba",
                    "Ivan Rakitić",
                    "Jan Oblak",
                    "Koke",
                ],
                "Premier League": [
                    "Cristiano Ronaldo",
                    "Wayne Rooney",
                    "Steven Gerrard",
                    "Frank Lampard",
                    "Didier Drogba",
                    "Fernando Torres",
                    "Nicolas Anelka",
                    "Robin van Persie",
                    "Emmanuel Adebayor",
                    "Dimitar Berbatov",
                    "Carlos Tevez",
                    "Xabi Alonso",
                    "Michael Carrick",
                    "Ryan Giggs",
                    "Nemanja Vidic",
                    "Rio Ferdinand",
                    "Edwin van der Sar",
                    "John Terry",
                    "Petr Cech",
                    "Ashley Young",
                    "Gareth Barry",
                    "Gabriel Agbonlahor",
                    "James Milner",
                    "Michael Owen",
                    "Stewart Downing",
                    "Peter Crouch",
                    "David James",
                    "Antonio Valencia",
                    "Amr Zaki",
                    "Theo Walcott",
                    "Samir Nasri",
                    "Nicklas Bendtner",
                    "Luka Modrić",
                ],
            }

            def normalize_player_sort_name(name):
                shown_name = display_player_name(name)
                normalized_name = unicodedata.normalize(
                    "NFKD", str(shown_name)
                )
                normalized_name = "".join(
                    char for char in normalized_name
                    if not unicodedata.combining(char)
                )
                normalized_name = re.sub(
                    r"\s+", " ", normalized_name
                ).strip().casefold()
                return normalized_name

            featured_players = {
                normalize_player_sort_name(name): index
                for index, name in enumerate(
                    featured_player_orders.get(selected_league, [])
                )
            }

            def player_selection_sort_key(name):
                normalized_name = normalize_player_sort_name(name)
                if normalized_name in featured_players:
                    return (
                        0,
                        featured_players[normalized_name],
                        str(name).casefold()
                    )
                return (1, display_player_name(name).casefold(), "")

            player_names.sort(key=player_selection_sort_key)
            selected_player = st.selectbox(
                "03  /  SELECT PLAYER",
                player_names,
                format_func=display_player_name,
                key="player_select"
            )
            player = club_players[
                club_players["player"] == selected_player
            ].iloc[0]
            position = player.get("position", "Not recorded")
            if position is None or str(position).strip() == "":
                position = "Not recorded"
            role = get_player_role(position)
            st.divider()
            st.markdown(
                f'<div class="tactix-section-label">'
                f'PLAYER PROFILE</div>',
                unsafe_allow_html=True
            )
            st.subheader(display_player_name(selected_player).upper())
            st.caption(
                f"{selected_club}  /  "
                f"{selected_league}  /  {league_seasons[selected_league]} SEASON"
            )
            player_club_value = str(player.get("club", selected_club))
            if "," in player_club_value:
                st.caption(
                    "This player represented more than one club this season. "
                    "The available season totals are combined across those clubs."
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
            st.divider()
            section_heading(
                "Performance overview",
                "Core season statistics for the selected player."
            )
            if selected_league == "Premier League":
                overview = [
                    ("APPEARANCES", "appearances", 0),
                    ("MINUTES PLAYED", "minutes", 0),
                    ("GOALS", "goals", 0),
                    ("ASSISTS", "assists", 0),
                ]
            elif role == "Goalkeeper":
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
            available_overview = [
                (label, player_number(player, column), decimals)
                for label, column, decimals in overview
                if player_number(player, column) is not None
            ]
            if available_overview:
                overview_columns = st.columns(min(4, len(available_overview)))
                for index, (label, value, decimals) in enumerate(available_overview):
                    overview_columns[index % len(overview_columns)].metric(
                        label, display_number(value, decimals)
                    )
            else:
                st.info("No verified overview statistics are available for this player.")
            st.divider()
            if role in ROLE_METRICS:
                section_heading(
                    f"{role} intelligence",
                    f"Position-specific statistics for this {role.lower()}."
                )
                if selected_league == "Premier League":
                    premier_metric_groups = {
                        "ATTACKING": [
                            ("GOALS", "goals", 0), ("ASSISTS", "assists", 0),
                            ("SHOTS", "shots", 0), ("SHOTS ON TARGET", "shots_on_target", 0),
                            ("KEY PASSES", "key_passes", 0),
                            ("BIG CHANCES CREATED", "big_chances_created", 0),
                            ("BIG CHANCES MISSED", "big_chances_missed", 0),
                            ("PENALTIES SCORED", "penalties_scored", 0),
                        ],
                        "PASSING": [
                            ("PASSES ATTEMPTED", "pass_Att", 0),
                            ("PASSES COMPLETED", "pass_Cmp", 0),
                            ("PASS ACCURACY", "pass_Cmp%", 1),
                            ("KEY PASSES", "pass_KP", 0),
                            ("PROGRESSIVE PASSES", "progressive_passes", 0),
                            ("CROSSES", "crosses", 0),
                            ("THROUGH BALLS", "through_balls", 0),
                            ("ACCURATE LONG BALLS", "accurate_long_balls", 0),
                        ],
                        "DEFENDING": [
                            ("TACKLES", "def_Tkl", 0), ("TACKLES WON", "def_TklW", 0),
                            ("INTERCEPTIONS", "def_Int", 0), ("CLEARANCES", "def_Clr", 0),
                            ("BLOCKS", "def_Blocks", 0), ("RECOVERIES", "recoveries", 0),
                            ("DUELS WON", "duels_won", 0),
                            ("AERIALS WON", "aerial_battles_won", 0),
                        ],
                        "GOALKEEPING": [
                            ("SAVES", "gk_Saves", 0), ("SAVE %", "gk_Save%", 1),
                            ("CLEAN SHEETS", "gk_CS", 0),
                            ("GOALS CONCEDED", "gk_GA", 0),
                            ("PENALTY SAVES", "gk_PKsv", 0),
                        ],
                        "SEASON & DISCIPLINE": [
                            ("APPEARANCES", "appearances", 0),
                            ("MINUTES PLAYED", "minutes", 0),
                            ("YELLOW CARDS", "yellow_cards", 0),
                            ("RED CARDS", "red_cards", 0),
                        ],
                    }
                    found_any_archive_metric = False
                    for group_title, metric_specs in premier_metric_groups.items():
                        group_metrics = [
                            (label, player_number(player, column), decimals)
                            for label, column, decimals in metric_specs
                            if player_number(player, column) is not None
                        ]
                        if not group_metrics:
                            continue
                        found_any_archive_metric = True
                        st.markdown(f"**{group_title}**")
                        metric_columns = st.columns(min(4, len(group_metrics)))
                        for metric_index, (label, value, decimals) in enumerate(group_metrics):
                            metric_columns[metric_index % len(metric_columns)].metric(
                                label, display_number(value, decimals)
                            )
                    if not found_any_archive_metric:
                        st.info("No additional verified player metrics were found in the downloaded archive.")
                    if not profile_data.get("archive_data_available", False):
                        st.caption("More detailed historical metrics can be added by running the one-time Premier League data collector included with this update.")
                elif selected_league == "La Liga" and role == "Midfielder":
                    laliga_midfield_metrics = [
                        ("PASS ACCURACY", "pass_Cmp%", 1),
                        ("KEY PASSES", "pass_KP", 0),
                        ("TOTAL PASS DISTANCE", "pass_PrgDist", 0),
                        ("PASSES COMPLETED", "pass_Cmp", 0),
                        ("ASSISTS", "pass_Ast", 0)
                    ]
                    shown_metrics = [
                        (label, player_number(player, column), decimals)
                        for label, column, decimals in laliga_midfield_metrics
                        if player_number(player, column) is not None
                    ]
                    if shown_metrics:
                        metric_columns = st.columns(min(5, len(shown_metrics)))
                        for metric_index, (label, value, decimals) in enumerate(shown_metrics):
                            metric_columns[metric_index].metric(label, display_number(value, decimals))
                    else:
                        st.info("No recorded midfield metrics are available for this player.")
                else:
                    show_role_metrics(player, role)
            else:
                section_heading(
                    "Recorded event metrics",
                    "Position is not recorded for this player, so the profile shows available event totals without assigning a role."
                )
                event_metric_specs = [
                    ("APPEARANCES", "appearances", 0),
                    ("GOALS", "goals", 0), ("SHOTS", "shots", 0),
                    ("EXPECTED GOALS", "xg", 2),
                    ("PASSES ATTEMPTED", "pass_Att", 0),
                    ("PASSES COMPLETED", "pass_Cmp", 0),
                    ("PASS ACCURACY", "pass_Cmp%", 1),
                    ("PASS DISTANCE", "pass_PrgDist", 0),
                    ("TACKLES", "def_Tkl", 0),
                    ("TACKLES WON", "def_TklW", 0),
                    ("INTERCEPTIONS", "def_Int", 0),
                    ("CLEARANCES", "def_Clr", 0),
                    ("BLOCKS", "def_Blocks", 0),
                    ("SAVES", "gk_Saves", 0),
                    ("SAVE %", "gk_Save%", 1),
                    ("GOALS CONCEDED", "gk_GA", 0)
                ]
                available_event_metrics = [
                    (label, player_number(player, column), decimals)
                    for label, column, decimals in event_metric_specs
                    if player_number(player, column) is not None
                ]
                event_columns = st.columns(4)
                for index, (label, value, decimals) in enumerate(available_event_metrics):
                    event_columns[index % 4].metric(label, display_number(value, decimals))
            if role in ["Forward", "Midfielder"] or selected_league == "Premier League":
                st.divider()
                section_heading(
                    "Advanced attacking metrics",
                    "Expected output and creative contribution."
                )
                attacking_metrics = [
                    ("SHOTS", "shots", 0),
                    ("SHOTS ON TARGET", "shots_on_target", 0),
                    ("KEY PASSES", "key_passes", 0),
                    ("EXPECTED GOALS", "xg", 2),
                    ("NON-PENALTY xG", "npxg", 2),
                    ("EXPECTED ASSISTS", "xa", 2),
                    ("KEY PASSES", "key_passes", 0),
                    ("NON-PENALTY GOALS", "non_penalty_goals", 0),
                    ("xG CHAIN", "xg_chain", 2),
                    ("xG BUILDUP", "xg_buildup", 2)
                ]
                available_attacking_metrics = [
                    (label, player_number(player, column), decimals)
                    for label, column, decimals in attacking_metrics
                    if player_number(player, column) is not None
                ]
                if available_attacking_metrics:
                    attacking_columns = st.columns(min(4, len(available_attacking_metrics)))
                    for index, (label, value, decimals) in enumerate(available_attacking_metrics):
                        attacking_columns[index % len(attacking_columns)].metric(
                            label, display_number(value, decimals)
                        )
                else:
                    st.info("No verified advanced attacking metrics are available for this player.")
            st.divider()
            radar_comparison_label = (
                f"other {role.lower()} players"
                if role in ["Goalkeeper", "Defender", "Midfielder", "Forward"]
                else "players with recorded statistics"
            )
            section_heading(
                "Performance radar",
                f"Comparison with {radar_comparison_label} in the loaded dataset."
            )
            radar_chart, radar_labels, radar_scores, actual_values = (
                create_player_radar(
                    player,
                    profile_players,
                    role,
                    T,
                    selected_league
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
                            f"{actual:g} recorded  /  "
                            f"{score:.0f}th percentile"
                        )
                    st.caption(
                        "Each spoke uses a percentile calculated only from "
                        "players with that recorded statistic. Missing values "
                        "are excluded; scores are season totals, not per-90 rates."
                    )
            st.divider()
            section_heading(
                "Player shot map",
                f"Shot locations and outcomes from the {profile_season} {selected_league} season."
            )
            if "player_match_key" in profile_shots.columns and "player_match_key" in player.index:
                selected_player_key = str(player.get("player_match_key", ""))
                player_shots = profile_shots[
                    profile_shots["player_match_key"].astype(str)
                    == selected_player_key
                ].copy()
            else:
                player_shots = profile_shots[
                    profile_shots["player"].astype(str).str.strip()
                    == str(selected_player).strip()
                ].copy()
            if player_shots.empty:
                if selected_league == "Premier League":
                    st.info(
                        "No 2008/09 shot records are loaded yet. "
                        "Run tools/collect_location_data.py once while online, "
                        "then restart TACTIX to load the historical shot data."
                    )
                else:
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
                    shot_source_caption = {
                        "Bundesliga": "Shot coordinates and xG are from StatsBomb event data; season totals remain from Understat.",
                        "La Liga": "Coordinates and xG are taken from StatsBomb event exports.",
                        "Premier League": "Shot records and any published pitch coordinates are from the 11footy 2008/09 archive. Only shots with real coordinates appear on the pitch.",
                    }.get(selected_league, "Coordinates are from the loaded event dataset.")
                    st.caption(
                        "Marker size represents shot xG. "
                        "Hover over a marker for shot details. "
                        + shot_source_caption
                    )
            if selected_league in {"La Liga", "Bundesliga"}:
                player_pass_events = profile_data.get(
                    "map_passing" if selected_league == "Bundesliga" else "passing",
                    pd.DataFrame()
                ).copy()
                player_def_events = profile_data.get(
                    "map_defense" if selected_league == "Bundesliga" else "defense",
                    pd.DataFrame()
                ).copy()
                player_gk_events = profile_data.get(
                    "map_goalkeeping" if selected_league == "Bundesliga" else "goalkeeping",
                    pd.DataFrame()
                ).copy()
                selected_player_key = normalize_player_name(selected_player)
                selected_club_key = normalize_club(selected_club)

                def filter_player_activity(source):
                    if source.empty:
                        return source
                    filtered = source.copy()
                    if "player" in filtered.columns:
                        filtered = filtered[
                            filtered["player"].apply(normalize_player_name)
                            == selected_player_key
                        ]
                    if "team" in filtered.columns:
                        filtered = filtered[
                            filtered["team"].apply(normalize_club)
                            == selected_club_key
                        ]
                    return filtered

                player_pass_events = filter_player_activity(player_pass_events)
                player_def_events = filter_player_activity(player_def_events)
                player_gk_events = filter_player_activity(player_gk_events)
                if not player_pass_events.empty or not player_def_events.empty or not player_gk_events.empty:
                    st.divider()
                    section_heading(
                        "Player activity maps",
                        f"Recorded {profile_season} event locations for this player. Event density is not GPS or tracking data."
                    )
                    if not player_pass_events.empty:
                        player_pass_map, player_pass_count = create_event_location_map(
                            player_pass_events, location_column="location", end_column="end_location",
                            title="Player pass map", max_events=220
                        )
                        if player_pass_map is not None:
                            st.plotly_chart(player_pass_map, use_container_width=True, config={"displayModeBar": False})
                            st.caption(f"{player_pass_count:,} recorded passes plotted from a representative sample across this player’s selected-club season records.")
                    if not player_def_events.empty:
                        player_def_map, player_def_count = create_event_location_map(
                            player_def_events, location_column="location",
                            title="Player defensive action map", max_events=220
                        )
                        if player_def_map is not None:
                            st.plotly_chart(player_def_map, use_container_width=True, config={"displayModeBar": False})
                            st.caption(f"{player_def_count:,} recorded defensive actions plotted from a representative sample across this player’s selected-club season records.")
                    if not player_gk_events.empty:
                        player_gk_map, player_gk_count = create_event_location_map(
                            player_gk_events, location_column="location",
                            title="Player goalkeeper action map", max_events=180
                        )
                        if player_gk_map is not None:
                            st.plotly_chart(player_gk_map, use_container_width=True, config={"displayModeBar": False})
                            st.caption(f"{player_gk_count:,} recorded goalkeeper actions plotted from a representative sample across this player’s selected-club season records.")

            if selected_league == "Premier League":
                st.divider()
                section_heading(
                    "Player location maps",
                    "11footy provides historical shot records; only shots with published coordinates can be plotted. The 2008/09 archive has passing totals, but no individual pass start/end coordinates."
                )
                if not player_shots.empty and {"x", "y"}.issubset(player_shots.columns):
                    shot_activity = player_shots[[c for c in ["player"] if c in player_shots.columns]].copy()
                    shot_activity["location"] = player_shots.apply(
                        lambda row: str([float(row["x"]) * 120, float(row["y"]) * 80])
                        if pd.notna(row["x"]) and pd.notna(row["y"]) else "", axis=1
                    )
                    density_map, density_count = create_event_location_map(
                        shot_activity, location_column="location",
                        title="Player shot-density heatmap", max_events=500
                    )
                    if density_map is not None:
                        st.plotly_chart(density_map, use_container_width=True, config={"displayModeBar": False})
                        st.caption(f"Shot-location density from {density_count:,} shots with published coordinates. Source: 11footy.")
                st.caption("Pass map unavailable for this season: the historical source provides passing statistics, not individual pass start/end coordinates.")

            st.divider()
            section_heading(
                "Position and usage",
                "Recorded positions and playing time across the "
                f"{profile_season} {selected_league} season."
            )
            if profile_positions.empty:
                position_records = pd.DataFrame()
            elif (
                "player_id" in player.index
                and pd.notna(player["player_id"])
                and "player_id" in profile_positions.columns
            ):
                position_records = profile_positions[
                    profile_positions["player_id"].astype(str)
                    == str(player["player_id"])
                ].copy()
            else:
                position_records = profile_positions[
                    profile_positions["player"].astype(str).str.strip()
                    == str(selected_player).strip()
                ].copy()
            if "competition" in position_records.columns:
                competition_key = {
                    "Bundesliga": "bundesliga",
                    "La Liga": "laliga"
                }.get(selected_league, selected_league.casefold())
                position_records = position_records[
                    position_records["competition"].astype(str).str.lower()
                    == competition_key
                ]
            if "season" in position_records.columns:
                position_records = position_records[
                    pd.to_numeric(
                        position_records["season"],
                        errors="coerce"
                    ) == int(str(profile_season).split("/")[0])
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
                total_position_appearances = player_number(player, "appearances")
                if total_position_appearances is None:
                    total_position_appearances = position_summary["appearances"].sum()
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
            st.divider()
            section_heading(
                "Player comparison",
                f"Compare two {selected_league} players through a detailed statistical breakdown and visual performance analysis."
            )
            comparison_pool = profile_players[
                profile_players["player"].notna()
                & profile_players["club"].notna()
            ].copy()
            comparison_pool = comparison_pool.drop_duplicates(
                subset=["player", "club"]
            ).reset_index(drop=True)
            comparison_pool["comparison_label"] = (
                comparison_pool["player"].apply(display_player_name)
                + "  |  "
                + comparison_pool["club"].astype(str)
            )
            def comparison_selection_sort_key(label):
                player_name = str(label).split("  |  ", 1)[0].strip()
                return (
                    *player_selection_sort_key(player_name),
                    str(label).casefold()
                )

            comparison_options = sorted(
                comparison_pool["comparison_label"].tolist(),
                key=comparison_selection_sort_key
            )
            if len(comparison_options) < 2:
                st.info(
                    "At least two player records are required "
                    "to generate a comparison."
                )
            else:
                current_label = (
                    display_player_name(selected_player) + "  |  " + str(selected_club)
                )
                default_a = (
                    comparison_options.index(current_label)
                    if current_label in comparison_options
                    else 0
                )
                compare_col1, compare_col2 = st.columns(2)
                with compare_col1:
                    player_a_label = st.selectbox(
                        "PLAYER A",
                        comparison_options,
                        index=default_a,
                        key="comparison_player_a"
                    )
                remaining_options = [
                    label for label in comparison_options
                    if label != player_a_label
                ]
                with compare_col2:
                    player_b_label = st.selectbox(
                        "PLAYER B",
                        remaining_options,
                        key="comparison_player_b"
                    )
                player_a = comparison_pool[
                    comparison_pool["comparison_label"] == player_a_label
                ].iloc[0]
                player_b = comparison_pool[
                    comparison_pool["comparison_label"] == player_b_label
                ].iloc[0]
                player_a_name = display_player_name(player_a["player"])
                player_b_name = display_player_name(player_b["player"])
                player_a_color = "#35C9FF"
                player_b_color = "#FF9D45"
                role_a = get_player_role(player_a["position"])
                role_b = get_player_role(player_b["position"])
                st.divider()
                st.markdown("#### PLAYER MATCHUP")
                profile_a, profile_b = st.columns(2)
                with profile_a:
                    st.markdown(
                        f"""
                        <div style="
                            background:{T['card']};
                            border:1px solid {player_a_color};
                            border-radius:12px;
                            padding:17px;
                        ">
                            <div style="
                                color:{player_a_color};
                                font-size:10px;
                                font-weight:800;
                                letter-spacing:2px;
                            ">PLAYER A</div>
                            <div style="
                                color:{T['text']};
                                font-size:23px;
                                font-weight:850;
                                margin-top:7px;
                            ">{player_a_name}</div>
                            <div style="
                                color:{T['muted']};
                                font-size:12px;
                                margin-top:5px;
                            ">{player_a['club']} · {role_a}</div>
                        </div>
                        """,
                        unsafe_allow_html=True
                    )
                with profile_b:
                    st.markdown(
                        f"""
                        <div style="
                            background:{T['card']};
                            border:1px solid {player_b_color};
                            border-radius:12px;
                            padding:17px;
                        ">
                            <div style="
                                color:{player_b_color};
                                font-size:10px;
                                font-weight:800;
                                letter-spacing:2px;
                            ">PLAYER B</div>
                            <div style="
                                color:{T['text']};
                                font-size:23px;
                                font-weight:850;
                                margin-top:7px;
                            ">{player_b_name}</div>
                            <div style="
                                color:{T['muted']};
                                font-size:12px;
                                margin-top:5px;
                            ">{player_b['club']} · {role_b}</div>
                        </div>
                        """,
                        unsafe_allow_html=True
                    )
                core_metrics = [
                    ("Appearances", "appearances", False, 0),
                    ("Minutes Played", "minutes", False, 0),
                    ("Cards", "cards", True, 0)
                ]
                attacking_metrics = [
                    ("Goals", "goals", False, 0),
                    ("Assists", "assists", False, 0),
                    ("Shots", "shots", False, 0),
                    ("Expected Goals", "xg", False, 2),
                    ("Expected Assists", "xa", False, 2),
                    ("Non-Penalty Goals", "non_penalty_goals", False, 0),
                    ("Non-Penalty xG", "npxg", False, 2),
                    ("Key Passes", "key_passes", False, 0),
                    ("xG Chain", "xg_chain", False, 2),
                    ("xG Buildup", "xg_buildup", False, 2)
                ]
                role_metrics = {
                    "Goalkeeper": [
                        ("Saves", "gk_Saves", False, 0),
                        ("Save Percentage", "gk_Save%", False, 1),
                        ("Clean Sheets", "gk_CS", False, 0),
                        ("Goals Conceded", "gk_GA", True, 0),
                        ("Penalty Saves", "gk_PKsv", False, 0)
                    ],
                    "Defender": attacking_metrics + [
                        ("Tackles", "def_Tkl", False, 0),
                        ("Tackles Won", "def_TklW", False, 0),
                        ("Interceptions", "def_Int", False, 0),
                        ("Clearances", "def_Clr", False, 0),
                        ("Blocks", "def_Blocks", False, 0),
                        ("Pass Accuracy", "pass_Cmp%", False, 1),
                        (("Total Pass Distance" if selected_league == "La Liga" else "Progressive Pass Distance"), "pass_PrgDist", False, 0)
                    ],
                    "Midfielder": attacking_metrics + [
                        ("Passes Completed", "pass_Cmp", False, 0),
                        ("Pass Accuracy", "pass_Cmp%", False, 1),
                        ("FBref Key Passes", "pass_KP", False, 0),
                        (("Total Pass Distance" if selected_league == "La Liga" else "Progressive Pass Distance"), "pass_PrgDist", False, 0)
                    ],
                    "Forward": attacking_metrics + [
                        ("Pass Accuracy", "pass_Cmp%", False, 1),
                        ("FBref Key Passes", "pass_KP", False, 0),
                        ("Passes Completed", "pass_Cmp", False, 0)
                    ]
                }
                event_comparison_metrics = [
                    ("Passes Attempted", "pass_Att", False, 0),
                    ("Passes Completed", "pass_Cmp", False, 0),
                    ("Pass Accuracy", "pass_Cmp%", False, 1),
                    ("Pass Distance", "pass_PrgDist", False, 0),
                    ("Tackles", "def_Tkl", False, 0),
                    ("Tackles Won", "def_TklW", False, 0),
                    ("Interceptions", "def_Int", False, 0),
                    ("Clearances", "def_Clr", False, 0),
                    ("Blocks", "def_Blocks", False, 0),
                    ("Saves", "gk_Saves", False, 0),
                    ("Save Percentage", "gk_Save%", False, 1),
                    ("Goals Conceded", "gk_GA", True, 0)
                ]
                if role_a == role_b and role_a in role_metrics:
                    metrics_to_compare = core_metrics + role_metrics[role_a]
                elif role_a == role_b == "Unclassified":
                    metrics_to_compare = core_metrics + attacking_metrics + event_comparison_metrics
                else:
                    metrics_to_compare = core_metrics + attacking_metrics
                unique_metrics = []
                used_columns = set()
                for metric in metrics_to_compare:
                    label, column, lower_is_better, decimals = metric
                    if column not in used_columns:
                        unique_metrics.append(metric)
                        used_columns.add(column)
                comparison_rows = []
                graph_labels = []
                graph_a = []
                graph_b = []
                for label, column, lower_is_better, decimals in unique_metrics:
                    value_a = player_number(player_a, column)
                    value_b = player_number(player_b, column)

                    # Hide incomplete comparisons instead of displaying N/A.
                    if value_a is None or value_b is None:
                        continue

                    cohort = profile_players.copy()
                    if column in [
                        "gk_Saves", "gk_Save%", "gk_CS",
                        "gk_GA", "gk_PKsv"
                    ]:
                        cohort = cohort[
                            cohort["position"].apply(get_player_role)
                            == "Goalkeeper"
                        ]
                    elif column.startswith("def_"):
                        cohort = cohort[
                            cohort["position"].apply(get_player_role)
                            == "Defender"
                        ]
                    elif column.startswith("pass_") and role_a == role_b and role_a in ["Goalkeeper", "Defender", "Midfielder", "Forward"]:
                        cohort = cohort[
                            cohort["position"].apply(get_player_role)
                            == role_a
                        ]
                    cohort_values = pd.to_numeric(
                        cohort[column],
                        errors="coerce"
                    ).dropna()
                    if cohort_values.empty:
                        continue

                    percentile_a = None
                    percentile_b = None
                    if value_a is not None:
                        if lower_is_better:
                            percentile_a = (
                                cohort_values.ge(value_a).sum()
                                / len(cohort_values) * 100
                            )
                        else:
                            percentile_a = (
                                cohort_values.le(value_a).sum()
                                / len(cohort_values) * 100
                            )
                        percentile_a = round(percentile_a, 1)

                    if value_b is not None:
                        if lower_is_better:
                            percentile_b = (
                                cohort_values.ge(value_b).sum()
                                / len(cohort_values) * 100
                            )
                        else:
                            percentile_b = (
                                cohort_values.le(value_b).sum()
                                / len(cohort_values) * 100
                            )
                        percentile_b = round(percentile_b, 1)

                    if percentile_a is None or percentile_b is None:
                        continue
                    graph_labels.append(label)
                    graph_a.append(percentile_a)
                    graph_b.append(percentile_b)
                    comparison_rows.append({
                        "STATISTIC": label,
                        player_a_name: display_number(value_a, decimals),
                        player_b_name: display_number(value_b, decimals),
                        f"{player_a_name} PERCENTILE": f"{percentile_a:.1f}",
                        f"{player_b_name} PERCENTILE": f"{percentile_b:.1f}"
                    })
                if not comparison_rows:
                    st.info(
                        "There are not enough matching verified "
                        "statistics to compare these players."
                    )
                else:
                    st.divider()
                    section_heading(
                        "Performance comparison",
                        "Compare player performance across all available "
                        "statistics using Bundesliga percentiles."
                    )
                    st.markdown(
                        f"""
                        <div style="
                            display:flex;
                            gap:24px;
                            flex-wrap:wrap;
                            margin-bottom:15px;
                            font-size:12px;
                            font-weight:750;
                        ">
                            <span style="color:{player_a_color}">
                                ● {player_a_name}
                            </span>
                            <span style="color:{player_b_color}">
                                ● {player_b_name}
                            </span>
                        </div>
                        """,
                        unsafe_allow_html=True
                    )
                    comparison_fig = go.Figure()
                    comparison_fig.add_trace(go.Bar(
                        y=graph_labels,
                        x=graph_a,
                        orientation="h",
                        name=player_a_name,
                        marker=dict(
                            color=player_a_color,
                            opacity=0.85,
                            line=dict(
                                color=player_a_color,
                                width=1
                            )
                        ),
                        text=[f"{v:.0f}" for v in graph_a],
                        textposition="inside",
                        insidetextanchor="middle",
                        textfont=dict(
                            color="#07111c",
                            size=11
                        ),
                        hovertemplate=(
                            "<b>" + player_a_name + "</b><br>"
                            "%{y}<br>"
                            "Percentile: %{x:.1f}<extra></extra>"
                        )
                    ))
                    comparison_fig.add_trace(go.Bar(
                        y=graph_labels,
                        x=graph_b,
                        orientation="h",
                        name=player_b_name,
                        marker=dict(
                            color=player_b_color,
                            opacity=0.90,
                            line=dict(
                                color=player_b_color,
                                width=1
                            )
                        ),
                        text=[f"{v:.0f}" for v in graph_b],
                        textposition="inside",
                        insidetextanchor="middle",
                        textfont=dict(
                            color="#211207",
                            size=11
                        ),
                        hovertemplate=(
                            "<b>" + player_b_name + "</b><br>"
                            "%{y}<br>"
                            "Percentile: %{x:.1f}<extra></extra>"
                        )
                    ))
                    comparison_fig.update_layout(
                        barmode="group",
                        paper_bgcolor=T["bg"],
                        plot_bgcolor=T["bg"],
                        font=dict(
                            family="Arial",
                            color=T["text"]
                        ),
                        height=max(
                            440,
                            len(graph_labels) * 43 + 120
                        ),
                        margin=dict(
                            l=15,
                            r=35,
                            t=35,
                            b=45
                        ),
                        bargap=0.28,
                        bargroupgap=0.12,
                        xaxis=dict(
                            title="Performance percentile",
                            range=[0, 105],
                            tickvals=[0, 20, 40, 60, 80, 100],
                            tickfont=dict(
                                color=T["muted"],
                                size=10
                            ),
                            title_font=dict(
                                color=T["muted"]
                            ),
                            gridcolor=T["border"],
                            zeroline=False
                        ),
                        yaxis=dict(
                            autorange="reversed",
                            tickfont=dict(
                                color=T["text"],
                                size=11
                            ),
                            gridcolor="rgba(0,0,0,0)"
                        ),
                        legend=dict(
                            orientation="h",
                            yanchor="bottom",
                            y=1.02,
                            xanchor="right",
                            x=1,
                            font=dict(
                                color=T["text"],
                                size=11
                            ),
                            bgcolor="rgba(0,0,0,0)"
                        )
                    )
                    st.plotly_chart(
                        comparison_fig,
                        use_container_width=True,
                        config={
                            "displayModeBar": True,
                            "displaylogo": False
                        }
                    )
                    st.caption(
                        "A percentile of 80 means the player recorded "
                        "a higher season total than approximately 80% "
                        "of the relevant comparison group. For metrics "
                        "where lower is better, the percentile is reversed. "
                        "These are season-total comparisons, not per-90 ratings."
                    )
                    st.divider()
                    section_heading(
                        "Statistical breakdown",
                        "Actual recorded season totals alongside "
                        "each player's percentile."
                    )
                    comparison_table = pd.DataFrame(
                        comparison_rows
                    )
                    st.dataframe(
                        comparison_table,
                        hide_index=True,
                        use_container_width=True
                    )
                    st.caption(
                        "Only statistics recorded for both players are included. "
                        "Role-specific statistics are included when both players "
                        "share a role; incomplete metrics are omitted."
                    )
            st.divider()
            st.caption(
                f"PLAYER DATA: {profile_source}  •  {selected_league.upper()} {profile_season.upper()}"
            )
            st.info(
                "Player statistics are matched using player names "
                "and club records. Unavailable statistics are left "
                "blank rather than treated as zero."
            )
