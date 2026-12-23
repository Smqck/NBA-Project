"""D'où viennent les chiffres et ce qu'ils valent."""
import pandas as pd
import streamlit as st

from commun import bilans, lire, nombre, pct

b = bilans()
p, s, g, c = b["prediction"], b["salaire"], b["groupes"], b["cinq"]
note = p["notebook (appris <= 2018-19, teste 2019-20 a 2022)"]
st.title("Méthode")
st.markdown("Ce que fait chaque modèle, et à quel point on peut s'y fier.")

st.header("Prédire le vainqueur")
st.markdown("Une **régression logistique** reçoit trois variables : la différence entre les deux équipes, sur leurs 10 matchs **précédents**, "
            "de points marqués, de réussite au tir et de victoires. Le match à prédire n'entre jamais dans ces moyennes. "
            "Le modèle a appris sur les saisons 2003-04 à 2024-25, et il est testé sur des matchs qu'il n'a jamais vus.")
t = pd.DataFrame([
    {"Période de test": n, "Matchs": x["matchs"], "Bonnes réponses": pct(x["bonnes_reponses"], 1),
     "En disant toujours « domicile »": pct(x["reference_domicile"], 1), "AUC": nombre(x["auc"], 2)}
    for n, x in [("2019-20 à 2022-23 (appris jusqu'à 2018-19)", note), ("2025-26", p["2025-26"]), ("2026-27, en cours", p["2026-27"])]])
st.dataframe(t, hide_index=True, width="stretch")
st.caption("AUC : 0,5 correspond au hasard, 1 à un classement parfait.")

st.header("Regrouper les joueurs")
st.markdown(f"On décrit chaque joueur de 2025-26 par 11 statistiques de style, centrées-réduites ({g['joueurs']} joueurs ayant joué au moins 500 minutes). "
            f"Une **classification ascendante hiérarchique** (critère de Ward) puis un **k-means** forment **{g['k']} groupes**. "
            "Pour la saison en cours, chaque joueur est rattaché au groupe dont le centre est le plus proche.")
ce = lire("centres.csv")
eff = lire("groupes.csv").query("SEASON == 2025")["GROUPE"].value_counts()
st.dataframe(pd.DataFrame({"Profil": ce["NOM"], "Joueurs": ce["GROUPE"].map(eff), "Description": ce["DESCRIPTION"]}), hide_index=True, width="stretch")
st.markdown(f"La silhouette vaut {nombre(g['silhouette'], 2)}, ce qui est faible : les styles changent progressivement d'un joueur à l'autre, "
            "sans frontière nette. Les groupes sont un résumé pratique, pas des catégories naturelles.")

st.header("Trouver les joueurs qui se ressemblent")
st.markdown("On mesure la **distance euclidienne** entre deux joueurs sur les mêmes 11 statistiques centrées-réduites que pour les groupes. "
            "La note de ressemblance sur 100 est la part des paires de joueurs NBA qui sont plus éloignées que ces deux-là. "
            "Elle compare la façon de jouer, pas le niveau.")

st.header("Estimer la valeur d'un joueur")
st.markdown(f"Une **régression linéaire** relie le salaire, en pourcentage du plafond salarial, aux statistiques par match. Elle a appris sur "
            f"{s['appris_sur']} saisons de joueurs entre 2016-17 et 2022-23. Sur 2023-24, elle explique {pct(s['r2_test'])} des différences de salaire (R²). "
            f"L'erreur typique reste grande : {nombre(s['erreur_type_pct_plafond'])} % du plafond, soit {nombre(s['erreur_type_pct_plafond'] / 100 * s['plafond_2026_27'] / 1e6)} M$. "
            "Les contrats rookies sont exclus de l'apprentissage, car un barème fixe leur montant.")

st.header("Estimer le bilan d'un cinq")
st.markdown(f"Une **régression linéaire** relie le pourcentage de victoires d'une équipe aux statistiques moyennes de ses cinq joueurs les plus utilisés. "
            f"Sur 2021-22 à 2025-26, elle explique {pct(c['r2_test'])} des différences entre équipes (R²). Un cinq inventé peut sortir de ce que le modèle a déjà vu : "
            "c'est un jeu, pas une prévision.")

st.header("Données")
st.markdown("- **Matchs et joueurs** : Kaggle « NBA games » jusqu'en 2021-22, puis SportsDataverse. Sur les 1 230 matchs de 2021-22, présents dans les deux, scores et vainqueurs sont identiques.\n"
            "- **Salaires** : Spotrac, repris dans un dépôt GitHub public.\n"
            "- **Valeurs manquantes** : laissées vides, jamais remplacées par 0.")
