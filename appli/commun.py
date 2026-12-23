"""Ce que toutes les pages partagent : lecture des données, style et petits blocs visuels."""
import json
import re
from html import escape
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

DONNEES = Path(__file__).resolve().parent.parent / "donnees" / "appli"
SAISON = 2026                      # saison 2026-27
ORANGE, BLEU, GRIS = "#e76624", "#338ced", "#5b616e"
MOIS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]

# Couleur principale de chaque équipe (décor seulement, jamais dans un graphique)
COULEURS = {
    "ATL": "#c8102e", "BOS": "#007a33", "BKN": "#5a5a5a", "CHA": "#00788c", "CHI": "#ce1141",
    "CLE": "#860038", "DAL": "#00538c", "DEN": "#1d428a", "DET": "#c8102e", "GSW": "#1d428a",
    "HOU": "#ce1141", "IND": "#b8862b", "LAC": "#c8102e", "LAL": "#552583", "MEM": "#5d76a9",
    "MIA": "#98002e", "MIL": "#00471b", "MIN": "#236192", "NOP": "#85714d", "NYK": "#f58426",
    "OKC": "#007ac1", "ORL": "#0077c0", "PHI": "#006bb6", "PHX": "#e56020", "POR": "#e03a3e",
    "SAC": "#5a2d81", "SAS": "#8a8d8f", "TOR": "#ce1141", "UTA": "#4b2e83", "WAS": "#e31837",
}


# ------------------------------------------------------------------ Données
@st.cache_data
def lire(nom, _version=None):
    dates = {"matchs.csv": ["DATE"], "historique.csv": ["DEBUT"], "matchs_joueurs.csv": ["DATE"]}
    return pd.read_csv(DONNEES / nom, sep=";", parse_dates=dates.get(nom, []))


@st.cache_data
def bilans():
    return json.loads((DONNEES / "bilans.json").read_text(encoding="utf-8"))


@st.cache_data
def equipes():
    return lire("equipes.csv").set_index("TEAM_ID")


@st.cache_data
def bilan_victoires():
    """Victoires et défaites de chaque équipe cette saison."""
    m = lire("matchs.csv")
    m = m[(m["SEASON"] == SAISON) & (m["STATUT"] == "joue")]
    v = m[m["VICTOIRE_DOM"] == 1]["DOM"].value_counts().add(m[m["VICTOIRE_DOM"] == 0]["EXT"].value_counts(), fill_value=0)
    d = m[m["VICTOIRE_DOM"] == 0]["DOM"].value_counts().add(m[m["VICTOIRE_DOM"] == 1]["EXT"].value_counts(), fill_value=0)
    t = pd.DataFrame({"V": v, "D": d}).fillna(0).astype(int)
    t["PCT"] = t["V"] / (t["V"] + t["D"])
    t["CONF"] = equipes()["CONFERENCE"]
    t["RANG"] = t.groupby("CONF")["PCT"].rank(ascending=False, method="min").astype(int)
    return t


@st.cache_data
def joueurs():
    """Effectifs actuels + stats de la saison en cours + groupe (NA si trop peu joué)."""
    e = lire("effectifs.csv")
    s = lire("saisons.csv")
    e = e.merge(s[s["SEASON"] == SAISON].drop(columns="SEASON"), on="PLAYER_ID", how="left")
    g = lire("groupes.csv")
    # Groupe de la saison en cours, sinon celui de 2025-26
    g = g.sort_values("SEASON").drop_duplicates("PLAYER_ID", keep="last").rename(columns={"SEASON": "SAISON_GROUPE"})
    e = e.merge(g, on="PLAYER_ID", how="left")
    e["NOM_GROUPE"] = e["GROUPE"].map(lire("centres.csv").set_index("GROUPE")["NOM"])
    return e.sort_values("PLAYER_NAME").reset_index(drop=True)


AXES = {"PTS_36": "Points", "AST_36": "Passes", "REB_36": "Rebonds", "STL_36": "Interceptions",
        "BLK_36": "Contres", "FG3M_36": "3 pts réussis", "TS": "Réussite au tir"}


@st.cache_data
def rangs():
    """Rang en centile (0-100) de chaque joueur parmi ceux qui ont joué au moins 200 minutes."""
    j = joueurs()
    j = j[j["MIN"] >= 200].copy()
    j["FG3M_36"] = 36 * j["FG3M"] / j["MIN"]
    r = j[list(AXES)].rank(pct=True) * 100
    r.insert(0, "PLAYER_ID", j["PLAYER_ID"])
    return r.set_index("PLAYER_ID")


# ------------------------------------------------------------------ Textes
def nombre(x, dec=1):
    return "–" if pd.isna(x) else f"{x:.{dec}f}".replace(".", ",")


def pct(x, dec=0):
    return "–" if pd.isna(x) else f"{100 * x:.{dec}f}".replace(".", ",") + " %"


def millions(x):
    return "Non communiqué" if pd.isna(x) else nombre(x / 1e6) + " M$"


def date_fr(d, jour=False):
    texte = f"{d.day} {MOIS[d.month - 1]} {d.year}"
    return f"{JOURS[d.weekday()]} {texte}" if jour else texte


def heure_paris(jour, heure):
    """Convertit « 7:30 pm ET » (heure de New York) en heure de Paris, en gérant l'heure d'été."""
    t = pd.to_datetime(f"{jour.date()} {heure.replace(' ET', '')}", format="%Y-%m-%d %I:%M %p")
    p = t.tz_localize("America/New_York").tz_convert("Europe/Paris")
    return f"{p.hour} h {p.minute:02d}", p.date() > jour.date()


def saison_txt(s):
    return f"{int(s)}-{str(int(s) + 1)[-2:]}"


def arrivee_fr(texte):
    """Traduit « Traded from OKC on 07/19/26 » en français."""
    if pd.isna(texte):
        return "Arrivée non renseignée"
    d = re.search(r"on (\d+)/(\d+)/(\d+)", texte)
    le = f" le {date_fr(pd.Timestamp(2000 + int(d[3]), int(d[1]), int(d[2])))}" if d else ""
    de = re.search(r"from ([A-Z]{3})", texte)
    if texte.startswith("Draft Rights"):
        return f"Droits de draft obtenus de {de[1]}{le}" if de else f"Droits de draft échangés{le}"
    if texte.startswith("Traded"):
        return f"Échangé depuis {de[1]}{le}" if de else f"Échangé{le}"
    if texte.startswith("Signed"):
        return f"Signé{le}"
    if "Waivers" in texte:
        return f"Récupéré après avoir été coupé ailleurs{le}"
    p = re.search(r"#(\d+) Pick in (\d+)", texte)
    return f"Choisi en position {p[1]} à la draft {p[2]}" if p else texte


# ------------------------------------------------------------------ Images
def logo(team_id):
    return f"https://cdn.nba.com/logos/nba/{int(team_id)}/primary/D/logo.svg"


def photo(player_id, grande=False):
    taille = "1040x760" if grande else "260x190"
    return f"https://cdn.nba.com/headshots/nba/latest/{taille}/{int(player_id)}.png"


# ------------------------------------------------------------------ Style et blocs
def style():
    st.html("""<style>
    .stMainBlockContainer{max-width:1180px;padding-top:5rem}
    h1{font-size:3rem!important;line-height:1.05!important;letter-spacing:0!important}
    h2,h3{letter-spacing:0!important}
    .cond{font-family:'Barlow Condensed',sans-serif;font-weight:700}
    .gris{color:#a5abb8}
    .grille{display:grid;gap:12px;grid-template-columns:repeat(auto-fill,minmax(250px,1fr))}
    .grille.large{grid-template-columns:repeat(auto-fill,minmax(330px,1fr))}
    .carte{background:#1b1e25;border-radius:6px;padding:14px 16px;color:#f1efea}
    a.carte,a.ligne{text-decoration:none!important;color:#f1efea!important;display:block;transition:background .15s}
    a.carte:hover,a.ligne:hover{background:#262a34}
    a.carte:focus-visible,a.ligne:focus-visible{outline:2px solid #e76624}
    .duel{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:8px}
    .duel img{width:52px;height:52px}
    .duel .cote{display:flex;align-items:center;gap:10px}
    .duel .cote.d{flex-direction:row-reverse;text-align:right}
    .duel .abr{font-size:1.7rem;line-height:1}
    .duel .gris{white-space:nowrap}
    .duel .score{font-size:2rem;line-height:1;text-align:center}
    .barre{display:flex;gap:2px;height:8px;margin:12px 0 6px}
    .barre i{display:block;border-radius:2px;background:#4a505d}
    .barre i.fav{background:#e76624}
    .entre{display:flex;justify-content:space-between;gap:10px;font-size:.92rem}
    .joueur{display:flex;align-items:center;gap:12px}
    .tete{width:76px;height:56px;flex:none;border-radius:4px;background-size:cover;background-position:top center;background-color:#2a2e38}
    .bandeau{border-radius:6px;padding:26px 28px;display:flex;align-items:center;gap:26px;flex-wrap:wrap;color:#fff;overflow:hidden}
    .bandeau .titre{font-size:3.2rem;line-height:1}
    .bandeau .portrait{width:250px;height:183px;background-size:cover;background-position:bottom;margin:-6px 0 -26px}
    .chiffres{display:flex;flex-wrap:wrap;gap:10px 34px;margin-top:12px}
    .chiffres b{display:block;font-size:1.75rem;line-height:1.1;font-family:'Barlow Condensed',sans-serif}
    .chiffres span{font-size:.88rem;color:#d5d8df}
    .ligne{display:grid;align-items:center;gap:12px;padding:8px 10px;border-bottom:1px solid #2c303a}
    .piste{background:#2c303a;height:8px;border-radius:2px;position:relative}
    .piste i{position:absolute;top:0;bottom:0;left:0;background:#e76624;border-radius:0 2px 2px 0}
    .piste u{position:absolute;top:-4px;bottom:-4px;width:2px;background:#f1efea}
    .rond{display:inline-block;width:26px;height:26px;line-height:26px;border-radius:4px;text-align:center;font-weight:600;font-size:.85rem;background:#383d49;color:#f1efea;margin-right:4px}
    .rond.v{background:#e76624;color:#111318}
    @media(max-width:640px){h1{font-size:2.2rem!important}.bandeau .titre{font-size:2.3rem}.bandeau{padding:18px}}
    </style>""")


def fond_equipe(abrev):
    c = COULEURS.get(abrev, "#333843")
    return f"background:linear-gradient(100deg,{c} 0%,color-mix(in srgb,{c} 35%,#1b1e25) 55%,#1b1e25 100%)"


def tete(player_id):
    return f'<div class="tete" style="background-image:url({photo(player_id)})"></div>'


def carte_joueur(j, detail=None):
    detail = detail if detail is not None else (j["NOM_GROUPE"] if pd.notna(j["NOM_GROUPE"]) else "Trop peu de minutes pour un profil")
    return (f'<a class="carte" href="joueur?id={int(j["PLAYER_ID"])}"><div class="joueur">{tete(j["PLAYER_ID"])}'
            f'<div><div class="cond" style="font-size:1.25rem;line-height:1.1">{escape(j["PLAYER_NAME"])}</div>'
            f'<div class="gris" style="font-size:.9rem">{escape(", ".join(str(x) for x in (j["ABREV"], j["POSTE"]) if pd.notna(x)))}</div>'
            f'<div style="font-size:.9rem">{escape(str(detail))}</div></div></div></a>')


def choisir(etiquette, options, cle, format_func, defaut=None):
    """Liste déroulante reliée à l'adresse de la page (?id=...), pour pouvoir partager un lien."""
    options = list(options)
    voulu = st.query_params.get(cle, defaut)
    try:
        index = options.index(int(voulu))
    except (TypeError, ValueError):
        index = 0
    choix = st.selectbox(etiquette, options, index=index, format_func=format_func)
    if str(choix) != str(st.query_params.get(cle)):
        st.query_params[cle] = str(choix)
    return choix


def radar(series, axes, titre_valeur="Centile"):
    """Radar de 1 à 2 profils. series = [(nom, valeurs 0-100)]."""
    fig = go.Figure()
    for (nom, v), c in zip(series, [ORANGE, BLEU]):
        fig.add_trace(go.Scatterpolar(
            r=list(v) + [v[0]], theta=list(axes) + [axes[0]], name=nom, mode="lines+markers",
            line=dict(color=c, width=2), marker=dict(size=8, color=c), fill="toself",
            fillcolor=f"rgba({int(c[1:3], 16)},{int(c[3:5], 16)},{int(c[5:], 16)},.16)",
            hovertemplate=f"{nom}<br>%{{theta}} : %{{r:.0f}}<extra></extra>"))
    fig.update_layout(
        height=380, margin=dict(l=95, r=95, t=30, b=30), paper_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Barlow, sans-serif", size=14, color="#f1efea"), showlegend=len(series) > 1,
        legend=dict(orientation="h", y=-0.1, x=.5, xanchor="center"),
        polar=dict(bgcolor="rgba(0,0,0,0)",
                   radialaxis=dict(range=[0, 100], tickvals=[25, 50, 75, 100], gridcolor="#2c303a",
                                   linecolor="#2c303a", tickfont=dict(size=11, color="#a5abb8")),
                   angularaxis=dict(gridcolor="#2c303a", linecolor="#2c303a", direction="clockwise")))
    return fig


def afficher(fig):
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
