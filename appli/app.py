"""Application NBA. À lancer depuis le dossier du projet :  streamlit run appli/app.py"""
import pandas as pd
import streamlit as st

import commun

st.set_page_config(page_title="NBA : matchs, équipes et profils", page_icon=":material/sports_basketball:", layout="wide")
commun.style()

pages = [
    st.Page("vues/matchs.py", title="Matchs", url_path="matchs", default=True),
    st.Page("vues/equipe.py", title="Équipes", url_path="equipe"),
    st.Page("vues/compose.py", title="Compose ton équipe", url_path="compose"),
    st.Page("vues/joueur.py", title="Joueurs", url_path="joueur"),
    st.Page("vues/comparer.py", title="Comparer", url_path="comparer"),
    st.Page("vues/methode.py", title="Méthode", url_path="methode"),
]
st.navigation(pages, position="top").run()

maj = commun.date_fr(pd.Timestamp(commun.bilans()["mise_a_jour"]))
st.caption(f"Matchs joués jusqu'au {maj}. Données : NBA via SportsDataverse (CC-BY 4.0) et Kaggle ; "
           "salaires : Spotrac via GitHub. Photos et logos : NBA. Projet étudiant, sans lien avec la NBA.")
