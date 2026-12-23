"""Ce que toutes les pages partagent : lecture des données, style et petits blocs visuels."""
import json
import re
from html import escape
from pathlib import Path
from urllib.parse import quote, urlencode

import numpy as np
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


# Les 11 variables de style, centrées-réduites
Z = ["Z_" + v for v in ("PTS_36", "AST_36", "TO_36", "OREB_36", "DREB_36", "STL_36", "BLK_36", "PART_3PTS", "PART_LF", "TS", "FT_PCT")]


def distances_style(j, t):
    """Distance de style entre le joueur j et ceux de la table t (indexée par PLAYER_ID), du plus proche au plus loin."""
    t = t.dropna(subset=Z).drop(index=j["PLAYER_ID"], errors="ignore")
    return np.sqrt(((t[Z] - j[Z].astype(float)) ** 2).sum(axis=1)).sort_values()


@st.cache_data
def distances_ligue():
    """Distances triées entre toutes les paires de joueurs ayant joué au moins 200 minutes."""
    j = joueurs()
    m = j[j["MIN"] >= 200].dropna(subset=Z)[Z].to_numpy(dtype=float)
    d = np.sqrt(((m[:, None] - m[None]) ** 2).sum(axis=2))
    return np.sort(d[np.triu_indices(len(m), 1)])


def ressemblance(d):
    """Transforme des distances en notes sur 100 : part des paires de joueurs qui sont plus éloignées."""
    toutes = distances_ligue()
    return pd.Series(100 * (1 - np.searchsorted(toutes, d.to_numpy()) / len(toutes)), index=d.index)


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
    .stMainBlockContainer{max-width:1180px;padding-top:4.6rem}
    h1{font-size:3.6rem!important;line-height:1!important;font-weight:800!important}
    h2,h3{font-size:2rem!important;font-weight:800!important}
    h1,h2,h3,h4{letter-spacing:0!important}
    .cond{font-family:'Barlow Condensed',sans-serif;font-weight:800}
    .gris{color:#a5abb8}.petit{font-size:.86rem;line-height:1.35}
    .grille{display:grid;gap:12px;grid-template-columns:repeat(auto-fill,minmax(250px,1fr))}
    .grille.large{grid-template-columns:repeat(auto-fill,minmax(330px,1fr))}
    .grille.stars{grid-template-columns:repeat(auto-fit,minmax(230px,1fr))}
    .stHtml a{color:#f1efea!important;text-decoration:none!important}
    .stHtml a:focus-visible{outline:3px solid #fff;outline-offset:2px}
    .carte{background:#1b1e25;border-radius:6px;padding:14px 16px;color:#f1efea;display:block}
    a.carte{transition:background .15s}a.carte:hover{background:#2a2e3a}

    .fil{display:grid;grid-template-columns:repeat(4,1fr);gap:4px;margin-bottom:10px}
    .fil a{display:flex;align-items:center;gap:9px;padding:9px 12px;background:#1b1e25;border-bottom:4px solid var(--c);font-weight:600}
    .fil a b{font-family:'Barlow Condensed',sans-serif;font-size:1.35rem;line-height:1}
    .fil a:hover,.fil a.ici{background:var(--c)}
    .suite{display:block;padding:22px 26px;border-radius:6px;margin-top:22px}
    .suite b{display:block;font-size:2rem;line-height:1.1}.suite:hover{filter:brightness(1.12)}

    .match{border-radius:6px;padding:16px;color:#fff}
    .duel{display:grid;grid-template-columns:minmax(0,1fr) auto minmax(0,1fr);align-items:center;gap:6px}
    .duel img{width:50px;height:50px;flex:none}
    .duel .cote{display:flex;align-items:center;gap:8px}
    .duel .cote.d{flex-direction:row-reverse;text-align:right}
    .duel .cote:hover .abr{text-decoration:underline}
    .duel .abr{font-size:1.85rem;line-height:.95}.duel .petit{white-space:nowrap}
    .duel .score{font-size:1.6rem;line-height:1;background:#111318;padding:6px 8px;border-radius:4px;white-space:nowrap}
    .duel>.petit{background:#111318;padding:5px 9px;border-radius:4px}
    .barre{display:flex;gap:3px;height:10px;margin:14px 0 6px}
    .barre i{display:block;border-radius:2px;background:rgba(255,255,255,.3)}.barre i.fav{background:#fff}
    .entre{display:flex;justify-content:space-between;gap:10px}

    .joueur{display:flex;align-items:center;gap:12px}
    .tete{width:76px;height:56px;flex:none;border-radius:4px;background-size:cover;background-position:top center}
    .bandeau{border-radius:6px;padding:26px 28px;display:flex;align-items:center;gap:26px;flex-wrap:wrap;color:#fff;overflow:hidden}
    .bandeau .titre{font-size:3.6rem;line-height:.95}
    .bandeau .portrait{width:270px;height:198px;background-size:cover;background-position:bottom;margin:-6px 0 -26px}
    .chiffres{display:flex;flex-wrap:wrap;gap:10px 34px;margin-top:14px}
    .chiffres b{display:block;font-size:2rem;line-height:1.05;font-family:'Barlow Condensed',sans-serif}
    .chiffres span{font-size:.9rem}
    .ligne{display:grid;align-items:center;gap:12px;padding:8px 10px;border-bottom:1px solid #2c303a}
    .piste{background:#2c303a;height:10px;border-radius:2px;position:relative;margin-top:5px}
    .piste i{position:absolute;top:0;bottom:0;left:0;background:#e76624;border-radius:0 3px 3px 0}
    .bj{display:grid;grid-template-columns:76px 1fr;gap:12px;align-items:center;padding:5px;border-radius:4px}
    .bj:hover{background:#1b1e25}

    .star{position:relative;display:block;border-radius:6px;overflow:hidden;height:300px}
    .star img{position:absolute;left:0;top:14px;width:100%;height:212px;object-fit:cover;object-position:top center;transform-origin:bottom;transition:transform .25s}
    .star:hover img{transform:scale(1.06)}
    .star .bas{position:absolute;left:0;right:0;bottom:0;padding:10px 14px 12px;background:#111318}
    .star .nom{font-size:1.5rem;line-height:1.05;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
    .trio{display:flex;justify-content:space-between;max-width:190px;gap:6px;white-space:nowrap;font-size:.88rem;color:#c9cdd6}.trio b{color:#fff;font-size:1.1rem;margin-right:3px}

    .rang{display:grid;grid-template-columns:26px 40px 1fr auto 104px;gap:10px;align-items:center;padding:7px 12px 7px 10px;margin-bottom:3px;border-radius:4px;border-left:7px solid var(--c);background:#1b1e25}
    .rang:hover{background:var(--c)}.rang img{width:38px;height:38px}
    .rang .n{font-size:1.4rem;text-align:center}
    .serie{display:flex;gap:3px;justify-content:flex-end}
    .serie i{width:17px;height:17px;border-radius:3px;background:#4a505d;font:600 .68rem/17px Barlow,sans-serif;text-align:center;color:#fff}
    .serie i.v{background:#f1efea;color:#111318}

    .ciel{position:relative;width:100%;max-width:640px;aspect-ratio:1/.86;margin:0 auto}
    .ciel{background-size:100% 100%;background-repeat:no-repeat}
    .astre{position:absolute;transform:translate(-50%,-38px);width:118px;text-align:center;font-size:.9rem;line-height:1.15;font-weight:600}
    .astre span{display:block;width:76px;height:76px;border-radius:50%;margin:0 auto 4px;background-size:cover;background-position:top center;border:3px solid #111318}
    .astre span{position:relative}
    .astre em{position:absolute;inset:-3px;border-radius:50%;display:grid;place-content:center;font-style:normal;color:#fff;opacity:0;transform:scale(.8);transition:opacity .18s,transform .18s;
      background:radial-gradient(circle,#111318 60%,transparent 61%),conic-gradient(#e76624 var(--n),#4a505d 0)}
    .astre em b{font:800 2rem/.9 'Barlow Condensed',sans-serif}.astre em small{font-size:.68rem;line-height:1.1}
    .astre:hover em,.astre:focus-visible em{opacity:1;transform:scale(1.18)}
    .astre:hover{z-index:2}
    .astre.centre{transform:translate(-50%,-55px)}.astre.centre span{width:110px;height:110px;border-color:#e76624}

    .visages{display:grid;grid-template-columns:repeat(12,1fr);gap:6px}
    .visages a{text-align:center;font-size:.82rem;font-weight:600;line-height:1.2;min-width:0;border-radius:5px;padding-bottom:5px}
    .visages .tete{width:100%;height:auto;aspect-ratio:1/.8;margin-bottom:4px}
    .visages span{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
    .visages a:hover{background:#2a2e3a}.visages a.ici{background:#e76624;color:#111318!important}

    .recrues{display:grid;gap:12px;grid-template-columns:repeat(4,minmax(0,1fr))}
    .recrue{display:block;border-radius:6px;overflow:hidden;background:#1b1e25;color:#f1efea}
    .recrue .haut{position:relative;aspect-ratio:1/.7;background-size:cover;background-position:top center}
    .recrue .coin{position:absolute;top:8px;right:8px;background:#111318;padding:4px 8px;border-radius:4px;font-weight:700;font-size:.95rem}
    .recrue .ruban{position:absolute;left:0;bottom:0;background:#e76624;color:#111318;padding:3px 10px;font-weight:700;font-size:.85rem}
    .recrue .corps{padding:10px 12px 12px;font-size:.9rem;line-height:1.35}
    .recrue .nom{font-size:1.35rem;line-height:1.1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
    .recrue .prix{font-size:1.5rem;line-height:1.2}
    a.recrue:hover{background:#2a2e3a}

    .terrain{position:relative;width:100%;aspect-ratio:1/.8;border-radius:6px;background-color:#c9824a;background-size:100% 100%;overflow:hidden}
    .poste{position:absolute;transform:translate(-50%,-50%);width:26%;text-align:center;color:#111318;font-weight:700;font-size:.95rem;line-height:1.15}
    .poste span{display:block;width:min(96px,72%);aspect-ratio:1;border-radius:50%;margin:0 auto 5px;background-size:cover;background-position:top center;border:4px solid #111318}
    .poste i{font-style:normal;background:#111318;color:#fff;border-radius:4px;padding:3px 8px;display:inline-block;max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
    .poste.vide span{border:4px dashed rgba(17,19,24,.55);display:grid;place-items:center;font-size:2rem;color:rgba(17,19,24,.7)}
    /* Boutons transparents posés sur les 5 ronds du terrain */
    .st-key-terrain{position:relative}
    .st-key-terrain [class*="st-key-place_"]{position:absolute;width:26%!important;height:35%;transform:translate(-50%,-50%);z-index:2}
    .st-key-place_C{left:50%;top:24%}.st-key-place_F1{left:18%;top:38%}.st-key-place_F2{left:82%;top:38%}.st-key-place_G1{left:31%;top:76%}.st-key-place_G2{left:69%;top:76%}
    .st-key-terrain [class*="st-key-place_"] *{height:100%;width:100%}
    .st-key-terrain button,.st-key-terrain button *{background:transparent!important;border-color:transparent!important;color:transparent!important}
    .st-key-terrain button:hover{background:rgba(255,255,255,.28)!important}
    .st-key-terrain button:focus-visible{outline:3px solid #111318;outline-offset:-3px}

    .st-key-marche,.st-key-marche_poste{display:grid!important;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px 12px!important}
    .st-key-marche_poste{grid-template-columns:repeat(3,minmax(0,1fr))}
    .st-key-marche>div,.st-key-marche_poste>div{width:100%!important;min-width:0!important}
    .st-key-filtre_equipe button img{height:24px!important;max-height:24px!important;width:24px;vertical-align:middle}

    /* Écran tactile : pas de survol, la note reste affichée dans une pastille */
    @media(hover:none){.astre em,.astre:hover em{opacity:1;transform:none;inset:auto -10px -4px auto;background:#e76624;color:#111318;border-radius:4px;padding:3px 6px}
      .astre em b{font-size:1.1rem}.astre em small{display:none}}
    @media(prefers-reduced-motion:reduce){.star img,.astre em{transition:none}}
    @media(max-width:640px){
      h1{font-size:2.5rem!important}.bandeau{padding:18px}.bandeau .titre{font-size:2.5rem}
      .fil a{flex-direction:column;gap:2px;padding:7px 4px;font-size:.78rem;text-align:center}
      .grille.large{grid-template-columns:1fr}.duel img{width:46px;height:46px}
      .rang{grid-template-columns:22px 34px 1fr auto;padding-right:8px}.rang .serie{display:none}
      .visages{grid-template-columns:repeat(4,1fr)}
      .recrues,.st-key-marche,.st-key-marche_poste{grid-template-columns:repeat(2,minmax(0,1fr))}
      .recrue .nom{font-size:1.15rem}.recrue .corps{padding:8px 9px 10px;font-size:.82rem}
      .recrue .trio{font-size:.64rem;gap:2px}.recrue .trio b{font-size:.84rem;margin-right:1px}
      .poste{font-size:.78rem}.poste span{border-width:3px}
      .astre{width:88px;font-size:.78rem;transform:translate(-50%,-28px)}.astre span{width:56px;height:56px}
      .astre.centre{transform:translate(-50%,-40px)}.astre.centre span{width:80px;height:80px}
    }
    </style>""")


def vive(abrev):
    return COULEURS.get(abrev, "#4a505d")


def sombre(abrev):
    """Couleur de l'équipe assombrie, pour que le texte blanc reste lisible."""
    return f"color-mix(in srgb,{vive(abrev)} 72%,#0b0c10)"


def fond_equipe(abrev):
    return f"background:linear-gradient(105deg,{sombre(abrev)} 0%,{sombre(abrev)} 80%,{vive(abrev)} 80.2%,{sombre(abrev)} 130%)"


def dessin(svg):
    """Streamlit retire les balises <svg> : on glisse donc le dessin dans une image de fond."""
    return "url('data:image/svg+xml," + quote(svg) + "')"


def tete(player_id, abrev=None):
    return f'<div class="tete" style="background-color:{sombre(abrev)};background-image:url({photo(player_id)})"></div>'


def carte_joueur(j, detail=None):
    detail = detail if detail is not None else (j["NOM_GROUPE"] if pd.notna(j["NOM_GROUPE"]) else "Trop peu de minutes pour un profil")
    return (f'<a class="carte" href="{lien("joueur", id=int(j["PLAYER_ID"]))}"><div class="joueur">{tete(j["PLAYER_ID"], j["ABREV"])}'
            f'<div><div class="cond" style="font-size:1.25rem;line-height:1.1">{escape(j["PLAYER_NAME"])}</div>'
            f'<div class="gris" style="font-size:.9rem">{escape(", ".join(str(x) for x in (j["ABREV"], j["POSTE"]) if pd.notna(x)))}</div>'
            f'<div style="font-size:.9rem">{escape(str(detail))}</div></div></div></a>')


def choisir(etiquette, options, cle, format_func, defaut=None, vide=None):
    """Liste déroulante reliée à l'adresse de la page (?id=...). Renvoie None si rien n'est choisi."""
    options = list(options)
    try:
        voulu = int(st.query_params.get(cle, defaut))
    except (TypeError, ValueError):
        voulu = None
    voulu = voulu if voulu in options else None
    k = f"choix_{cle}"

    def changer():
        if st.session_state[k] is None:
            st.query_params.pop(cle, None)
        else:
            st.query_params[cle] = str(st.session_state[k])

    st.session_state[k] = voulu
    st.selectbox(etiquette, options, index=None, key=k, format_func=format_func, placeholder=vide, on_change=changer)
    return voulu


def chercher(etiquette, options, format_func, vide, fiche):
    """Barre de recherche des pages de liste : ouvre la fiche choisie."""
    choix = st.selectbox(etiquette, list(options), index=None, format_func=format_func, placeholder=vide)
    if choix is not None:
        st.switch_page(fiche, query_params={"id": str(choix)})


# ------------------------------------------------------------------ Équipe suivie
def suivie():
    """Équipe suivie : mémorisée pendant la visite, puis retrouvée grâce à un cookie."""
    if "suivi" not in st.session_state:
        brut = st.query_params.get("suivi") or st.context.cookies.get("equipe_suivie")
        ok = brut and str(brut).isdigit() and int(brut) in equipes().index
        st.session_state.suivi = int(brut) if ok else None
    return st.session_state.suivi


def suivre(tid):
    st.session_state.suivi = tid
    st.query_params.pop("suivi", None)


def memoriser():
    """Écrit le cookie dans le navigateur : on retrouve son équipe à la prochaine visite."""
    tid = suivie()
    duree = 31536000 if tid else 0
    st.html(f"<script>document.cookie='equipe_suivie={tid or ''}; path=/; max-age={duree}; SameSite=Lax'</script>",
            unsafe_allow_javascript=True)


def lien(page, **params):
    """Adresse d'une page. On y glisse l'équipe suivie, car un lien recharge la page."""
    if "suivi" not in params and suivie():
        params["suivi"] = suivie()
    return f"{page}?{urlencode(params)}" if params else page


# ------------------------------------------------------------------ Fil rouge
ETAPES = [("equipes", "Les équipes", "Qui gagne en ce moment ?", "#1f6fc4"),
          ("joueurs", "Les joueurs", "Qui sont-ils, et que valent-ils ?", "#0a7d62"),
          ("matchs", "La prédiction", "Peut-on deviner le vainqueur ?", "#7a3fc0"),
          ("compose", "À toi de jouer", "Compose ton équipe gagnante", "#c23350")]


def fil(numero):
    """Bandeau du haut : les 4 étapes, avec celle où l'on se trouve."""
    h = ""
    for i, (page, nom, _, coul) in enumerate(ETAPES, 1):
        ici = i == numero
        h += (f'<a href="{lien(page)}" class="{"ici" if ici else ""}" style="--c:{coul}"{" aria-current=step" if ici else ""}>'
              f'<b>{i}</b><span>{nom}</span></a>')
    st.html(f'<nav class="fil" aria-label="Étapes">{h}</nav>')


def suite(numero, phrase):
    """Bas de page : ce qu'on vient de voir, et l'étape suivante."""
    page, nom, question, coul = ETAPES[numero]
    st.html(f'<a class="suite" href="{lien(page)}" style="background:{coul}"><span>{phrase}</span>'
            f'<b class="cond">Étape {numero + 1} : {question}</b></a>')


# ------------------------------------------------------------------ Matchs
def aujourdhui():
    return pd.Timestamp.now("America/New_York").normalize().tz_localize(None)


def matchs_saison():
    m = lire("matchs.csv")
    return m[m["SEASON"] == SAISON]


def prochains(tid=None, n=5):
    m = matchs_saison()
    m = m[(m["STATUT"] == "a_venir") & (m["DATE"] >= aujourdhui())]
    if tid:
        m = m[(m["DOM"] == tid) | (m["EXT"] == tid)]
    return m.head(n)


def resultats(tid):
    """Matchs joués par une équipe cette saison, vus de son côté."""
    m = matchs_saison()
    m = m[(m["STATUT"] == "joue") & ((m["DOM"] == tid) | (m["EXT"] == tid))].copy()
    chez = m["DOM"] == tid
    m["CHEZ"] = chez
    m["ADV"] = m["EXT"].where(chez, m["DOM"])
    m["POUR"] = m["PTS_DOM"].where(chez, m["PTS_EXT"]).astype(int)
    m["CONTRE"] = m["PTS_EXT"].where(chez, m["PTS_DOM"]).astype(int)
    m["ECART"] = m["POUR"] - m["CONTRE"]
    return m


def carte_match(x, avec_date=False):
    """Affiche d'un match : une moitié à la couleur de chaque équipe."""
    eq, vic = equipes(), bilan_victoires()
    dom, ext, p = eq.loc[x["DOM"]], eq.loc[x["EXT"]], x["PROBA_DOM"]
    fini = x["STATUT"] == "joue"

    def cote(tid, e, droite):
        return (f'<a class="cote{" d" if droite else ""}" href="{lien("equipe", id=tid)}"><img src="{logo(tid)}" alt="">'
                f'<div><div class="cond abr">{e["ABREV"]}</div><div class="petit">{vic.loc[tid, "V"]} – {vic.loc[tid, "D"]}</div></div></a>')

    if fini:
        milieu = f'<div class="cond score">{int(x["PTS_DOM"])} – {int(x["PTS_EXT"])}</div>'
    else:
        h, lendemain = heure_paris(x["DATE"], x["HEURE"])
        jour = date_fr(x["DATE"] + pd.Timedelta(days=int(lendemain))).rsplit(" ", 1)[0]
        milieu = f'<div class="petit" style="text-align:center"><b>{h}</b><br>{"le " + jour if avec_date or lendemain else ""}</div>'
    bas = ""
    if pd.isna(p):
        bas = f'<div class="petit" style="margin-top:14px">{"Terrain neutre" if x["NEUTRE"] else "Moins de 10 matchs joués"} : pas de prédiction</div>'
    else:
        bas = (f'<div class="barre"><i class="{"fav" if p > .5 else ""}" style="width:{100 * p:.1f}%"></i>'
               f'<i class="{"fav" if p <= .5 else ""}" style="flex:1"></i></div>'
               f'<div class="entre"><b>{pct(p)}</b>')
        if fini:
            bas += "<span>✓ Vainqueur trouvé</span>" if (p > .5) == (x["VICTOIRE_DOM"] == 1) else "<span>✗ Modèle trompé</span>"
        bas += f"<b>{pct(1 - p)}</b></div>"
    return (f'<div class="match" style="background:linear-gradient(105deg,{sombre(dom["ABREV"])} 49.7%,#111318 49.7%,#111318 50.3%,{sombre(ext["ABREV"])} 50.3%)">'
            f'<div class="duel">{cote(x["DOM"], dom, False)}{milieu}{cote(x["EXT"], ext, True)}</div>{bas}</div>')


def radar(series, axes):
    """Radar de 1 ou 2 profils, non modifiable. series = [(nom, valeurs de 0 à 100)]."""
    # Le radar est figé : on écrit donc les valeurs dans les étiquettes
    axes = [f"{a}<br><b>{' / '.join('–' if pd.isna(v[i]) else f'{v[i]:.0f}' for _, v in series)}</b>" for i, a in enumerate(axes)]
    fig = go.Figure()
    for (nom, v), c in zip(series, [ORANGE, BLEU]):
        fig.add_trace(go.Scatterpolar(
            r=list(v) + [v[0]], theta=axes + [axes[0]], name=nom, mode="lines+markers",
            line=dict(color=c, width=3), marker=dict(size=8, color=c), fill="toself",
            fillcolor=f"rgba({int(c[1:3], 16)},{int(c[3:5], 16)},{int(c[5:], 16)},.28)"))
    fig.update_layout(
        height=400, margin=dict(l=95, r=95, t=45, b=45), paper_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Barlow, sans-serif", size=14, color="#f1efea"), showlegend=len(series) > 1,
        legend=dict(orientation="h", y=-0.16, x=.5, xanchor="center"),
        polar=dict(bgcolor="rgba(0,0,0,0)",
                   radialaxis=dict(range=[0, 100], tickvals=[25, 50, 75, 100], gridcolor="#333845",
                                   linecolor="#333845", showticklabels=False),
                   angularaxis=dict(gridcolor="#333845", linecolor="#333845", direction="clockwise")))
    return fig


def mise_en_forme(fig, hauteur=300, titre_y=None):
    """Style commun des graphiques à deux axes : survol possible, zoom et déplacement bloqués."""
    fig.update_layout(
        height=hauteur, margin=dict(l=10, r=10, t=20, b=10), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Barlow, sans-serif", size=14, color="#f1efea"), dragmode=False, bargap=.18, showlegend=False,
        hoverlabel=dict(bgcolor="#262a34", bordercolor="#262a34", font=dict(family="Barlow, sans-serif", size=14, color="#f1efea")))
    fig.update_xaxes(fixedrange=True, showgrid=False, linecolor="#333845", tickfont=dict(color="#a5abb8"))
    fig.update_yaxes(fixedrange=True, gridcolor="#262a34", zerolinecolor="#5b616e", title=titre_y, tickfont=dict(color="#a5abb8"))
    return fig


def afficher(fig, fige=False):
    """fige=True : image fixe, on ne peut ni la tourner ni la déplacer (radars)."""
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False, "staticPlot": fige, "scrollZoom": False})


def stars():
    """Les 60 joueurs dont la valeur estimée d'après leurs stats est la plus forte."""
    return joueurs().nlargest(60, "SALAIRE_ESTIME")


def barres_joueurs(t, colonne, unite):
    """Barres horizontales avec la photo de chaque joueur, à la couleur de son équipe."""
    maxi = t[colonne].max()
    return "".join(
        f'<a class="bj" href="{lien("joueur", id=int(j["PLAYER_ID"]))}">{tete(j["PLAYER_ID"], j["ABREV"])}'
        f'<div><div class="entre"><span>{escape(j["PLAYER_NAME"])}</span><b>{nombre(j[colonne])}<span class="gris" style="font-weight:400"> {unite}</span></b></div>'
        f'<div class="piste"><i style="width:{100 * j[colonne] / maxi:.1f}%"></i></div></div></a>' for _, j in t.iterrows())


def carte_star(j):
    """Grande carte d'un joueur phare."""
    return (f'<a class="star" href="{lien("joueur", id=int(j["PLAYER_ID"]))}" style="background:linear-gradient(170deg,{vive(j["ABREV"])},{sombre(j["ABREV"])})">'
            f'<img src="{photo(j["PLAYER_ID"], True)}" alt=""><div class="bas"><div class="cond nom">{escape(j["PLAYER_NAME"])}</div>'
            f'<div class="trio"><div><b>{nombre(j["PTS_MATCH"])}</b>pts</div><div><b>{nombre(j["REB_MATCH"])}</b>reb</div>'
            f'<div><b>{nombre(j["AST_MATCH"])}</b>pas</div></div></div></a>')


def carte_recrue(j, coin="", ruban="", bas="", page=None):
    """Carte d'un joueur avec son prix. Cliquable seulement si on donne une page."""
    balise, href = ("a", f' href="{page}"') if page else ("div", "")
    return (f'<{balise} class="recrue"{href}><div class="haut" style="background-color:{sombre(j["ABREV"])};background-image:url({photo(j["PLAYER_ID"], True)})">'
            + (f'<div class="coin">{coin}</div>' if coin else "") + (f'<div class="ruban">{ruban}</div>' if ruban else "")
            + f'</div><div class="corps"><div class="cond nom">{escape(j["PLAYER_NAME"])}</div>'
            f'<div class="gris">{j["ABREV"]}, {j["NOM_GROUPE"]}</div><div class="cond prix">{millions(j["SALAIRE"])}</div>'
            f'<div class="trio"><div><b>{nombre(j["PTS_MATCH"])}</b>pts</div><div><b>{nombre(j["REB_MATCH"])}</b>reb</div>'
            f'<div><b>{nombre(j["AST_MATCH"])}</b>pas</div></div>{bas}</div></{balise}>')
