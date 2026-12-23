"""Prépare les petits fichiers lus par l'application (dossier donnees/appli/).

À lancer depuis le dossier du projet :  python appli/preparer_donnees.py

Entrées :
- donnees/propre/  : tables Kaggle nettoyées par nettoyage.py (saisons 2003-04 à 2021-22)
- donnees/recent/  : saisons 2022-23 à 2026-27, effectifs et salaires (voir telecharger_donnees.py)

Convention du projet : SEASON = année de début (2026 = saison 2026-27).
Seule la saison régulière est utilisée. Les valeurs manquantes restent en NA.
"""
import json
import re
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import fcluster, linkage
from sklearn.cluster import KMeans
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.metrics import r2_score, roc_auc_score, silhouette_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

RACINE = Path(__file__).resolve().parent.parent
PROPRE = RACINE / "donnees" / "propre"
RECENT = RACINE / "donnees" / "recent"
SORTIE = RACINE / "donnees" / "appli"

SAISON_ACTUELLE = 2026      # 2026-27, en cours
SAISON_GROUPES = 2025       # 2025-26, dernière saison complète : sert à former les groupes
DERNIERE_KAGGLE = 2021      # après cette saison, on prend les fichiers récents
MIN_MINUTES = 500           # filtre de fiabilité (saison complète)
MIN_MINUTES_ACTUELLE = 200  # filtre plus bas pour la saison en cours, qui n'a que deux mois

STATS = ["FGM", "FGA", "FG3M", "FG3A", "FTM", "FTA", "OREB", "DREB", "REB",
         "AST", "STL", "BLK", "TO", "PTS"]


def ecrire(table, nom):
    table.to_csv(SORTIE / nom, sep=";", index=False)
    print(f"  -> {nom} : {len(table)} lignes")


def lire_recent(prefixe):
    """Empile les saisons récentes et ne garde que la saison régulière."""
    morceaux = []
    for annee_fin in range(DERNIERE_KAGGLE + 2, SAISON_ACTUELLE + 2):
        t = pd.read_parquet(RECENT / f"{prefixe}_{annee_fin}.parquet")
        t = t[t["game_id"].str[2] == "2"].copy()
        t["season"] = annee_fin - 1          # la source note la saison par son année de fin
        morceaux.append(t)
    t = pd.concat(morceaux, ignore_index=True)
    t.columns = t.columns.str.upper()
    t = t.rename(columns={"TOV": "TO"})
    t["GAME_ID"] = t["GAME_ID"].astype(int)
    return t


# ---------------------------------------------------------------- 1. Matchs
def table_matchs():
    """Un match par ligne, de 2003-04 à aujourd'hui."""
    ancien = pd.read_csv(PROPRE / "games_clean.csv", sep=";")
    ancien = ancien[(ancien["TYPE_MATCH"] == "Saison reguliere") & (ancien["SEASON"] <= DERNIERE_KAGGLE)]
    ancien = ancien.rename(columns={
        "GAME_DATE_EST": "DATE", "HOME_TEAM_ID": "DOM", "VISITOR_TEAM_ID": "EXT",
        "PTS_home": "PTS_DOM", "PTS_away": "PTS_EXT",
        "FG_PCT_home": "FG_PCT_DOM", "FG_PCT_away": "FG_PCT_EXT", "HOME_TEAM_WINS": "VICTOIRE_DOM"})

    eq = lire_recent("team_game_logs")
    # Dans MATCHUP, "vs." désigne l'équipe à domicile et "@" l'équipe à l'extérieur.
    # Sur terrain neutre (Mexico, Paris...), les deux équipes portent "@" : l'ordre
    # DOM / EXT est alors arbitraire (alphabétique) et le match n'est ni appris ni prédit.
    eq = eq.sort_values(["GAME_ID", "TEAM_ABBREVIATION"])
    a_domicile = eq["MATCHUP"].str.contains("vs.", regex=False)
    neutre = ~a_domicile.groupby(eq["GAME_ID"]).transform("any")
    a_domicile |= neutre & ~eq["GAME_ID"].duplicated()
    eq["NEUTRE"] = neutre
    dom, ext = eq[a_domicile], eq[~a_domicile]
    recent = dom.merge(ext, on="GAME_ID", suffixes=("_DOM", "_EXT"), validate="one_to_one")
    recent = recent.rename(columns={"GAME_DATE_DOM": "DATE", "SEASON_DOM": "SEASON",
                                    "TEAM_ID_DOM": "DOM", "TEAM_ID_EXT": "EXT",
                                    "NEUTRE_DOM": "NEUTRE"})
    recent["VICTOIRE_DOM"] = (recent["WL_DOM"] == "W").astype(int)

    colonnes = ["GAME_ID", "DATE", "SEASON", "DOM", "EXT", "PTS_DOM", "PTS_EXT",
                "FG_PCT_DOM", "FG_PCT_EXT", "VICTOIRE_DOM", "NEUTRE"]
    m = pd.concat([ancien.assign(NEUTRE=False)[colonnes], recent[colonnes]], ignore_index=True)
    m["DATE"] = pd.to_datetime(m["DATE"])
    return m.sort_values(["DATE", "GAME_ID"]).reset_index(drop=True)


# ---------------------------------------------------------------- 2. Prédiction
MESURES = ["PTS", "FG_PCT", "VICTOIRE"]
VARIABLES_MATCH = [f"DIFF_{c}_MOY10" for c in MESURES]


def forme_equipes(matchs):
    """Une ligne par équipe et par match, avec la moyenne de ses 10 matchs PRÉCÉDENTS.

    shift(1) décale d'un match : le match à prédire n'entre jamais dans sa propre moyenne.
    """
    cotes = []
    for cote in ["DOM", "EXT"]:
        t = matchs[["GAME_ID", "DATE", "SEASON"]].copy()
        t["EQUIPE"] = matchs[cote]
        t["PTS"] = matchs[f"PTS_{cote}"]
        t["FG_PCT"] = matchs[f"FG_PCT_{cote}"]
        t["VICTOIRE"] = matchs["VICTOIRE_DOM"] if cote == "DOM" else 1 - matchs["VICTOIRE_DOM"]
        cotes.append(t)
    eq = pd.concat(cotes).sort_values(["EQUIPE", "DATE", "GAME_ID"])
    for c in MESURES:
        eq[f"{c}_MOY10"] = eq.groupby(["EQUIPE", "SEASON"])[c].transform(
            lambda x: x.shift(1).rolling(10).mean())
    return eq


def ajouter_differences(m, forme):
    """Ajoute la forme des deux équipes puis la différence domicile - extérieur."""
    cols = [f"{c}_MOY10" for c in MESURES]
    for cote in ["DOM", "EXT"]:
        f = forme.rename(columns={"EQUIPE": cote, **{c: f"{c}_{cote}" for c in cols}})
        cles = [k for k in ["GAME_ID", cote] if k in f.columns]
        m = m.merge(f[cles + [f"{c}_{cote}" for c in cols]], on=cles, how="left")
    for c in cols:
        m[f"DIFF_{c}"] = m[f"{c}_DOM"] - m[f"{c}_EXT"]
    return m


def predictions(matchs):
    forme = forme_equipes(matchs)
    table = ajouter_differences(matchs, forme)
    utilisable = table[~table["NEUTRE"]].dropna(subset=VARIABLES_MATCH)

    def ajuster(derniere_saison):
        t = utilisable[utilisable["SEASON"] <= derniere_saison]
        return make_pipeline(StandardScaler(), LogisticRegression()).fit(t[VARIABLES_MATCH], t["VICTOIRE_DOM"])

    def evaluer(modele, t):
        p = modele.predict_proba(t[VARIABLES_MATCH])[:, 1]
        y = t["VICTOIRE_DOM"]
        return {"matchs": len(t), "bonnes_reponses": round(((p > .5) == y).mean(), 4),
                "reference_domicile": round(y.mean(), 4), "auc": round(roc_auc_score(y, p), 4)}

    # Le modèle de l'appli n'apprend que jusqu'à 2024-25 : tout ce qui est affiché
    # pour 2025-26 et 2026-27 porte donc sur des matchs qu'il n'a jamais vus.
    modele = ajuster(SAISON_GROUPES - 1)
    bilan = {
        "notebook (appris <= 2018-19, teste 2019-20 a 2022)": evaluer(
            ajuster(2018), utilisable[utilisable["SEASON"].between(2019, 2022)]),
        "2025-26": evaluer(modele, utilisable[utilisable["SEASON"] == 2025]),
        "2026-27": evaluer(modele, utilisable[utilisable["SEASON"] == 2026]),
        "coefficients": dict(zip(VARIABLES_MATCH, modele[-1].coef_[0].round(3).tolist())),
        "constante": round(float(modele[-1].intercept_[0]), 3),
        # Pour expliquer un match : contribution = coefficient x (valeur - moyenne) / écart-type
        "moyennes": dict(zip(VARIABLES_MATCH, modele[0].mean_.tolist())),
        "ecarts": dict(zip(VARIABLES_MATCH, modele[0].scale_.tolist())),
    }

    vus = table[table["SEASON"] >= SAISON_GROUPES].copy()
    ok = vus[VARIABLES_MATCH].notna().all(axis=1) & ~vus["NEUTRE"]
    vus.loc[ok, "PROBA_DOM"] = modele.predict_proba(vus.loc[ok, VARIABLES_MATCH])[:, 1]
    vus["STATUT"] = "joue"

    # Matchs à venir : forme = moyenne des 10 derniers matchs joués cette saison
    derniers = forme[forme["SEASON"] == SAISON_ACTUELLE].groupby("EQUIPE").tail(10)
    taille = derniers.groupby("EQUIPE").size()
    actuelle = derniers.groupby("EQUIPE")[MESURES].mean().where(taille.eq(10), axis=0)
    actuelle.columns = [f"{c}_MOY10" for c in MESURES]
    cal = pd.read_csv(RECENT / "upcoming_schedule.csv")
    cal = cal[cal["game_id"].astype(str).str.zfill(10).str[2] == "2"]
    cal = cal.rename(columns={"game_id": "GAME_ID", "game_date": "DATE", "home_team_id": "DOM",
                              "away_team_id": "EXT", "game_status": "HEURE", "arena": "SALLE"})
    cal["DATE"] = pd.to_datetime(cal["DATE"])
    cal = cal[~cal["GAME_ID"].isin(matchs["GAME_ID"]) & (cal["DATE"] > matchs["DATE"].max())]
    cal = cal[["GAME_ID", "DATE", "DOM", "EXT", "HEURE", "SALLE"]].assign(SEASON=SAISON_ACTUELLE, STATUT="a_venir", NEUTRE=False)
    cal = ajouter_differences(cal, actuelle.reset_index())
    ok = cal[VARIABLES_MATCH].notna().all(axis=1)
    cal.loc[ok, "PROBA_DOM"] = modele.predict_proba(cal.loc[ok, VARIABLES_MATCH])[:, 1]
    return pd.concat([vus, cal], ignore_index=True).sort_values(["DATE", "GAME_ID"]), bilan


# ---------------------------------------------------------------- 3. Joueurs
def table_joueurs():
    """Totaux par joueur, saison et équipe (un joueur transféré a plusieurs lignes)."""
    cols = ["GAME_ID", "TEAM_ID", "PLAYER_ID", "PLAYER_NAME", "MIN"] + STATS
    d = pd.read_csv(PROPRE / "games_details_clean.csv", sep=";",
                    usecols=cols + ["A_JOUE", "TYPE_MATCH"])
    d = d[(d["TYPE_MATCH"] == "Saison reguliere") & d["A_JOUE"]]
    d = d.drop_duplicates(["GAME_ID", "PLAYER_ID"], keep="last")
    g = pd.read_csv(PROPRE / "games_clean.csv", sep=";", usecols=["GAME_ID", "SEASON", "GAME_DATE_EST"])
    d = d.merge(g, on="GAME_ID", validate="many_to_one").rename(columns={"GAME_DATE_EST": "DATE"})
    d = d[d["SEASON"] <= DERNIERE_KAGGLE]

    r = lire_recent("player_game_logs").rename(columns={"GAME_DATE": "DATE"})
    tout = pd.concat([d[cols + ["SEASON", "DATE"]], r[cols + ["SEASON", "DATE"]]], ignore_index=True)
    tout["DATE"] = pd.to_datetime(tout["DATE"])

    cle = ["PLAYER_ID", "SEASON", "TEAM_ID"]
    js = tout.groupby(cle).agg(GP=("GAME_ID", "nunique"), DEBUT=("DATE", "min"), MIN=("MIN", "sum"),
                               **{s: (s, "sum") for s in STATS}).reset_index()
    noms = tout.sort_values("DATE").groupby("PLAYER_ID")["PLAYER_NAME"].last()
    return js, noms, r


def ajouter_ratios(t):
    """Stats par match, par 36 minutes et pourcentages calculés sur les totaux (0/0 = NA)."""
    t = t.copy()
    for s in ["PTS", "REB", "AST", "STL", "BLK", "TO", "MIN"]:
        t[f"{s}_MATCH"] = t[s] / t["GP"]
    for s in ["PTS", "AST", "TO", "OREB", "DREB", "STL", "BLK", "REB"]:
        t[f"{s}_36"] = 36 * t[s] / t["MIN"].where(t["MIN"] > 0)
    fga, fta = t["FGA"].where(t["FGA"] > 0), t["FTA"].where(t["FTA"] > 0)
    t["FG_PCT"] = t["FGM"] / fga
    t["FG3_PCT"] = t["FG3M"] / t["FG3A"].where(t["FG3A"] > 0)
    t["FT_PCT"] = t["FTM"] / fta
    t["PART_3PTS"] = t["FG3A"] / fga
    t["PART_LF"] = t["FTA"] / fga
    tirs = t["FGA"] + 0.44 * t["FTA"]
    t["TS"] = t["PTS"] / (2 * tirs.where(tirs > 0))
    return t


# ---------------------------------------------------------------- 4. Groupes de joueurs
# Noms donnés à la main après lecture des centres de 2025-26 (k = 8).
# Si on change SAISON_GROUPES, les numéros changent : il faut relire les centres et renommer.
NOMS_GROUPES = {
    1: ("Intérieurs polyvalents", "Grands qui prennent des rebonds et contrent, mais tirent aussi à 3 points."),
    2: ("Protecteurs de cercle", "Rebonds offensifs et contres très au-dessus de la moyenne, presque aucun tir à 3 points."),
    3: ("Finisseurs près du panier", "Peu de tirs à 3 points, mais une très bonne réussite et beaucoup de rebonds offensifs."),
    4: ("Créateurs stars", "Beaucoup de points, de passes et de lancers francs ; ils ont le ballon, donc plus de pertes de balle."),
    5: ("Scoreurs extérieurs", "Marquent plus que la moyenne et créent un peu pour les autres, avec peu de rebonds."),
    6: ("Shooteurs à 3 points", "La majorité de leurs tirs sont à 3 points, avec très peu de pertes de balle."),
    7: ("Meneurs passeurs", "Beaucoup de passes, mais une réussite au tir sous la moyenne."),
    8: ("Défenseurs extérieurs", "Beaucoup d'interceptions, moins de points que la moyenne."),
}
VARIABLES_STYLE = ["PTS_36", "AST_36", "TO_36", "OREB_36", "DREB_36", "STL_36", "BLK_36",
                   "PART_3PTS", "PART_LF", "TS", "FT_PCT"]


def groupes(saisons):
    """Même méthode que clustering_joueurs.ipynb : CAH de Ward, k par silhouette, puis k-means."""
    base = saisons[(saisons["SEASON"] == SAISON_GROUPES) & (saisons["MIN"] >= MIN_MINUTES)]
    base = base.dropna(subset=VARIABLES_STYLE)
    moy, ecart = base[VARIABLES_STYLE].mean(), base[VARIABLES_STYLE].std()
    X = ((base[VARIABLES_STYLE] - moy) / ecart).to_numpy()
    arbre = linkage(X, method="ward")
    sil = {k: silhouette_score(X, fcluster(arbre, k, criterion="maxclust")) for k in range(8, 21)}
    k = max(sil, key=sil.get)
    etiquettes = fcluster(arbre, k, criterion="maxclust")
    depart = np.array([X[etiquettes == g].mean(axis=0) for g in range(1, k + 1)])
    km = KMeans(n_clusters=k, init=depart, n_init=1, random_state=0).fit(X)
    bilan = {"k": k, "joueurs": len(base), "silhouette": round(silhouette_score(X, km.labels_), 3),
             "silhouettes": {str(a): round(float(b), 3) for a, b in sil.items()}}
    centres = pd.DataFrame(km.cluster_centers_, columns=VARIABLES_STYLE)
    centres.insert(0, "GROUPE", range(1, k + 1))
    if k != len(NOMS_GROUPES):
        raise SystemExit(f"k = {k} : relire les centres et mettre à jour NOMS_GROUPES")
    centres["NOM"] = [NOMS_GROUPES[g][0] for g in centres["GROUPE"]]
    centres["DESCRIPTION"] = [NOMS_GROUPES[g][1] for g in centres["GROUPE"]]

    # Saison en cours : chaque joueur va au centre le plus proche (centres de 2025-26)
    act = saisons[(saisons["SEASON"] == SAISON_ACTUELLE) & (saisons["MIN"] >= MIN_MINUTES_ACTUELLE)]
    act = act.dropna(subset=VARIABLES_STYLE)
    lignes = []
    for t in [base, act]:
        Z = (t[VARIABLES_STYLE] - moy) / ecart
        dist = np.linalg.norm(Z.to_numpy()[:, None, :] - km.cluster_centers_[None], axis=2)
        r = Z.add_prefix("Z_")
        r.insert(0, "PLAYER_ID", t["PLAYER_ID"])
        r.insert(1, "SEASON", t["SEASON"])
        r.insert(2, "GROUPE", dist.argmin(axis=1) + 1)
        r.insert(3, "DISTANCE", dist.min(axis=1))
        lignes.append(r)
    return pd.concat(lignes, ignore_index=True), centres, bilan


# ---------------------------------------------------------------- 5. Salaires
def simplifier(nom):
    nom = unicodedata.normalize("NFKD", str(nom)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z]", "", re.sub(r"\b(jr|sr|ii|iii|iv)\b\.?", "", nom))


def salaires_actuels(effectif):
    s = pd.read_csv(RECENT / "nba_salaries.csv")
    # "WAIVED" = joueur coupé mais encore payé par son ancienne équipe : on garde le contrat actuel
    s = s[~s["Player"].str.contains("WAIVED")].rename(columns={"2026-27": "SALAIRE"})
    par_nom = effectif.assign(cle=effectif["PLAYER_NAME"].map(simplifier)).drop_duplicates("cle").set_index("cle")
    s["PLAYER_ID"] = s["nba_id"].fillna(s["Player"].map(simplifier).map(par_nom["PLAYER_ID"]))
    s = s.dropna(subset=["PLAYER_ID"]).merge(effectif[["PLAYER_ID", "ABREV"]], on="PLAYER_ID", how="left")
    s["BONNE_EQUIPE"] = s["Team"] == s["ABREV"]
    s = s.sort_values(["BONNE_EQUIPE", "SALAIRE"]).drop_duplicates("PLAYER_ID", keep="last")
    s["SALAIRE"] = s["SALAIRE"].where(s["SALAIRE"] > 0)      # 0 = non communiqué
    return s[["PLAYER_ID", "SALAIRE"]]


VARIABLES_SALAIRE = ["MIN_MATCH", "PTS_MATCH", "REB_MATCH", "AST_MATCH", "STL_MATCH", "BLK_MATCH", "TO_MATCH", "TS"]


def modele_salaire(saisons):
    """Régression linéaire : salaire (en % du plafond) expliqué par les stats de la saison.

    Appris sur les joueurs ayant au moins 4 saisons d'expérience, car les contrats
    rookies sont fixés par un barème et pas par le niveau de jeu.
    """
    plafond = pd.read_csv(RECENT / "cap.csv").set_index("year")["Salary Cap"]
    h = pd.read_csv(RECENT / "nba_salaries_master.csv").dropna(subset=["nba_id"])
    h = h.groupby(["nba_id", "year"])["salary"].max().reset_index()
    h["PLAYER_ID"], h["SEASON"] = h["nba_id"].astype(int), h["year"] - 1
    h["PART_PLAFOND"] = 100 * h["salary"] / h["year"].map(plafond)
    premiere = saisons.groupby("PLAYER_ID")["SEASON"].min()
    t = saisons.merge(h[["PLAYER_ID", "SEASON", "PART_PLAFOND"]], on=["PLAYER_ID", "SEASON"])
    t = t[(t["MIN"] >= MIN_MINUTES) & (t["SEASON"] - t["PLAYER_ID"].map(premiere) >= 4)]
    t = t.dropna(subset=VARIABLES_SALAIRE)
    app, test = t[t["SEASON"].between(2016, 2022)], t[t["SEASON"] == 2023]
    m = LinearRegression().fit(app[VARIABLES_SALAIRE], app["PART_PLAFOND"])
    p = m.predict(test[VARIABLES_SALAIRE])
    bilan = {"appris_sur": len(app), "teste_sur": len(test), "r2_test": round(r2_score(test["PART_PLAFOND"], p), 3),
             "erreur_type_pct_plafond": round(float(np.sqrt(((test["PART_PLAFOND"] - p) ** 2).mean())), 2),
             "plafond_2026_27": float(plafond[SAISON_ACTUELLE + 1])}
    return m, bilan


# ---------------------------------------------------------------- 6. Niveau d'un cinq
VARIABLES_CINQ = ["PTS_36", "AST_36", "REB_36", "STL_36", "BLK_36", "TO_36", "TS"]


def modele_cinq(js_equipe, matchs):
    """Régression : % de victoires d'une équipe expliqué par la moyenne de ses 5 joueurs les plus utilisés."""
    t = ajouter_ratios(js_equipe).sort_values("MIN", ascending=False)
    cinq = t.groupby(["SEASON", "TEAM_ID"]).head(5).groupby(["SEASON", "TEAM_ID"])[VARIABLES_CINQ].mean()
    v = pd.concat([matchs[["SEASON", "DOM", "VICTOIRE_DOM"]].set_axis(["SEASON", "TEAM_ID", "V"], axis=1),
                   matchs[["SEASON", "EXT"]].assign(V=1 - matchs["VICTOIRE_DOM"]).set_axis(["SEASON", "TEAM_ID", "V"], axis=1)])
    cinq["V"] = v.groupby(["SEASON", "TEAM_ID"])["V"].mean()
    # Le jeu change avec les années : on centre-réduit dans chaque saison
    x = cinq[VARIABLES_CINQ]
    z = (x - x.groupby("SEASON").transform("mean")) / x.groupby("SEASON").transform("std")
    s = cinq.index.get_level_values("SEASON")
    app, test = s <= 2020, (s >= 2021) & (s <= 2025)
    m = LinearRegression().fit(z[app], cinq.loc[app, "V"])
    p = m.predict(z[test])
    ref = x[s == SAISON_ACTUELLE]
    reels = ref.assign(ESTIME=m.predict(z[s == SAISON_ACTUELLE])).reset_index()
    return reels, {"variables": VARIABLES_CINQ, "coefficients": m.coef_.tolist(), "constante": float(m.intercept_),
            "moyennes": ref.mean().tolist(), "ecarts": ref.std().tolist(),
            "maxima": ref.max().tolist(), "minima": ref.min().tolist(),
            "r2_test": round(r2_score(cinq.loc[test, "V"], p), 3),
            "erreur_type": round(float(np.sqrt(((cinq.loc[test, "V"] - p) ** 2).mean())), 3)}


# ---------------------------------------------------------------- Programme principal
def main():
    SORTIE.mkdir(parents=True, exist_ok=True)
    bilans = {}

    print("1-2. Matchs et prédictions")
    matchs = table_matchs()
    pred, bilans["prediction"] = predictions(matchs)
    ecrire(pred.drop(columns=["FG_PCT_DOM", "FG_PCT_EXT"]).round(4), "matchs.csv")

    print("3. Joueurs")
    js, noms, logs = table_joueurs()
    saisons = js.groupby(["PLAYER_ID", "SEASON"])[["GP", "MIN"] + STATS].sum().reset_index()
    saisons = ajouter_ratios(saisons)
    abrev = logs.sort_values("DATE").groupby("TEAM_ID")[["TEAM_ABBREVIATION", "TEAM_NAME"]].last()
    equipes = abrev.reset_index().set_axis(["TEAM_ID", "ABREV", "NOM"], axis=1)
    conf = pd.read_csv(PROPRE / "ranking_clean.csv", sep=";", usecols=["TEAM_ID", "CONFERENCE", "STANDINGSDATE"])
    equipes["CONFERENCE"] = equipes["TEAM_ID"].map(conf.sort_values("STANDINGSDATE").groupby("TEAM_ID")["CONFERENCE"].last())
    ecrire(equipes, "equipes.csv")

    eff = pd.read_parquet(RECENT / f"rosters_{SAISON_ACTUELLE + 1}.parquet")
    eff = eff.rename(columns={"player": "PLAYER_NAME", "player_id": "PLAYER_ID", "team_id": "TEAM_ID",
                              "num": "NUMERO", "position": "POSTE", "height": "TAILLE", "weight": "POIDS",
                              "birth_date": "NAISSANCE", "age": "AGE", "exp": "EXPERIENCE", "how_acquired": "ARRIVEE"})
    eff = eff[["PLAYER_ID", "PLAYER_NAME", "TEAM_ID", "NUMERO", "POSTE", "TAILLE", "POIDS",
               "NAISSANCE", "AGE", "EXPERIENCE", "ARRIVEE"]]
    eff["ABREV"] = eff["TEAM_ID"].map(equipes.set_index("TEAM_ID")["ABREV"])
    eff["EXPERIENCE"] = eff["EXPERIENCE"].replace("R", "0").astype(int)

    print("4. Groupes")
    grp, centres, bilans["groupes"] = groupes(saisons)
    ecrire(grp.round(3), "groupes.csv")
    ecrire(centres.round(3), "centres.csv")

    print("5. Salaires")
    eff = eff.merge(salaires_actuels(eff), on="PLAYER_ID", how="left")
    modele, bilans["salaire"] = modele_salaire(saisons)
    act = saisons[(saisons["SEASON"] == SAISON_ACTUELLE) & (saisons["MIN"] >= MIN_MINUTES_ACTUELLE)].dropna(subset=VARIABLES_SALAIRE)
    plafond = bilans["salaire"]["plafond_2026_27"]
    # Bornes : pas de salaire négatif, et le maximum autorisé est de 35 % du plafond
    part = np.clip(modele.predict(act[VARIABLES_SALAIRE]), 0.8, 35)
    eff = eff.merge(pd.DataFrame({"PLAYER_ID": act["PLAYER_ID"], "SALAIRE_ESTIME": (part / 100 * plafond).round(-3)}),
                    on="PLAYER_ID", how="left")
    ecrire(eff, "effectifs.csv")

    print("6. Niveau d'un cinq")
    reels, bilans["cinq"] = modele_cinq(js, matchs)
    ecrire(reels.round(4), "cinq_reels.csv")

    # Historique : seulement les joueurs encore dans un effectif
    h = js[js["PLAYER_ID"].isin(eff["PLAYER_ID"])].sort_values(["PLAYER_ID", "SEASON", "DEBUT"])
    ecrire(ajouter_ratios(h).drop(columns=STATS).round(3), "historique.csv")
    ecrire(saisons[saisons["PLAYER_ID"].isin(eff["PLAYER_ID"])].round(3), "saisons.csv")
    der = logs[(logs["SEASON"] == SAISON_ACTUELLE) & logs["PLAYER_ID"].isin(eff["PLAYER_ID"])]
    ecrire(der[["PLAYER_ID", "GAME_ID", "DATE", "MATCHUP", "WL", "MIN", "PTS", "REB", "AST", "STL", "BLK", "PLUS_MINUS"]]
           .sort_values(["PLAYER_ID", "DATE"]), "matchs_joueurs.csv")

    bilans["nb_matchs"], bilans["nb_saisons"] = len(matchs), int(matchs["SEASON"].nunique())
    bilans["mise_a_jour"] = str(matchs["DATE"].max().date())
    (SORTIE / "bilans.json").write_text(json.dumps(bilans, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(bilans, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
