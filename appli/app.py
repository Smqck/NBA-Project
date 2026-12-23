"""Application NBA. À lancer depuis le dossier du projet :  streamlit run appli/app.py"""
import pandas as pd
import streamlit as st

import commun

st.set_page_config(page_title="NBA : matchs, équipes et profils", page_icon=":material/sports_basketball:", layout="wide")
commun.style()
commun.memoriser()

pages = [
    st.Page("vues/accueil.py", title="Accueil", url_path="accueil", default=True),
    st.Page("vues/equipes.py", title="Équipes", url_path="equipes"),
    st.Page("vues/joueurs.py", title="Joueurs", url_path="joueurs"),
    st.Page("vues/sosies.py", title="Même style, moins cher", url_path="sosies"),
    st.Page("vues/matchs.py", title="Matchs", url_path="matchs"),
    st.Page("vues/compose.py", title="Compose ton équipe", url_path="compose"),
    st.Page("vues/comparer.py", title="Comparer", url_path="comparer"),
    st.Page("vues/methode.py", title="Méthode", url_path="methode"),
    # Les fiches n'apparaissent pas dans le menu : on y arrive en cliquant
    st.Page("vues/equipe.py", title="Fiche équipe", url_path="equipe", visibility="hidden"),
    st.Page("vues/joueur.py", title="Fiche joueur", url_path="joueur", visibility="hidden"),
]
st.navigation(pages, position="top").run()

maj = commun.date_fr(pd.Timestamp(commun.bilans()["mise_a_jour"]))
st.caption(f"Matchs joués jusqu'au {maj}. Données : NBA via SportsDataverse (CC-BY 4.0) et Kaggle ; "
           "salaires : Spotrac via GitHub. Photos et logos : NBA. Projet étudiant, sans lien avec la NBA.")
