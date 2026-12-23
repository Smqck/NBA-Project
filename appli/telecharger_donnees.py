"""Télécharge les données récentes dans donnees/recent/ (environ 6 Mo).

À relancer pour mettre l'application à jour, puis lancer preparer_donnees.py :
    python appli/telecharger_donnees.py
    python appli/preparer_donnees.py

Sources :
- SportsDataverse (licence CC-BY 4.0) : feuilles de match et effectifs officiels NBA
- dépôt GitHub gabriel1200/site_Data : salaires (issus de Spotrac), plafond salarial, calendrier
"""
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen

DOSSIER = Path(__file__).resolve().parent.parent / "donnees" / "recent"
SDV = "https://github.com/sportsdataverse/sportsdataverse-data/releases/download"
SALAIRES = "https://raw.githubusercontent.com/gabriel1200/site_Data/HEAD"

fichiers = {"rosters_2027.parquet": f"{SDV}/nba_stats_rosters/rosters_2027.parquet"}
for annee in range(2023, 2028):          # année de FIN de saison : 2027 = 2026-27
    for t in ["team_game_logs", "player_game_logs"]:
        fichiers[f"{t}_{annee}.parquet"] = f"{SDV}/nba_stats_{t}/{t}_{annee}.parquet"
for nom in ["nba_salaries.csv", "nba_salaries_master.csv", "cap.csv", "upcoming_schedule.csv"]:
    fichiers[nom] = f"{SALAIRES}/{nom}"


def telecharger(nom):
    for essai in range(3):               # trois essais si la connexion coupe
        try:
            contenu = urlopen(fichiers[nom], timeout=60).read()
            break
        except OSError:
            if essai == 2:
                raise
            time.sleep(2)
    # On n'écrit qu'une fois le fichier reçu en entier : une coupure ne casse pas l'ancien
    (DOSSIER / nom).write_bytes(contenu)
    return f"{nom} : {len(contenu) / 1e6:.2f} Mo"


if __name__ == "__main__":
    DOSSIER.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(3) as groupe:
        for ligne in groupe.map(telecharger, fichiers):
            print(ligne)
