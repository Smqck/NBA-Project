"""Étape 3 : les matchs d'une journée, avec la prédiction du modèle."""
import pandas as pd
import streamlit as st

from commun import (SAISON, aujourdhui, bilans, carte_match, date_fr, equipes, fil, lire, nombre, pct, suite, suivie)

fil(3)
m = lire("matchs.csv")
m = m[m["SEASON"] == SAISON]
eq, bil = equipes(), bilans()["prediction"]
joues = m[(m["STATUT"] == "joue") & m["PROBA_DOM"].notna()]
bons = ((joues["PROBA_DOM"] > .5) == (joues["VICTOIRE_DOM"] == 1))

st.title("Peut-on deviner le vainqueur ?")
st.markdown(f"Notre modèle compare la forme des deux équipes sur leurs 10 derniers matchs. Cette saison, il a trouvé "
            f"le vainqueur de **{bons.sum()} matchs sur {len(bons)}** ({pct(bons.mean())}).")

# ------------------------------------------------ Choix de la journée
dates = sorted(m["DATE"].dt.date.unique())
a_venir = sorted(m[m["STATUT"] == "a_venir"]["DATE"].dt.date.unique())
# On ouvre sur la prochaine journée de matchs, à la date de New York. Si les données
# n'ont pas été mises à jour depuis longtemps, les matchs à venir restent les bons.
defaut = next((d for d in a_venir if d >= aujourdhui().date()), dates[-1])
col, _ = st.columns([1, 2])
jour = col.date_input("Journée", value=defaut, min_value=dates[0], max_value=dates[-1], format="DD/MM/YYYY")
du_jour = m[m["DATE"].dt.date == jour]
if suivie():     # le match de l'équipe suivie passe en premier
    sien = (du_jour["DOM"] == suivie()) | (du_jour["EXT"] == suivie())
    du_jour = pd.concat([du_jour[sien], du_jour[~sien]])


st.header(date_fr(pd.Timestamp(jour), jour=True).capitalize())
if du_jour.empty:
    st.info("Aucun match ce jour-là. Choisis une autre date.")
    st.stop()
st.html('<div class="grille large">' + "".join(carte_match(x) for _, x in du_jour.iterrows()) + "</div>")
st.caption("À gauche, l'équipe qui reçoit. Le pourcentage est la probabilité de victoire estimée ; la barre pleine montre le favori. "
           "Les horaires sont à l'heure de Paris : un match du soir aux États-Unis se joue souvent dans la nuit chez nous.")

# ------------------------------------------------ Explication d'un match
expliques = du_jour[du_jour["PROBA_DOM"].notna()]
if expliques.empty:
    st.stop()
st.header("Pourquoi cette prédiction ?")
gid = st.selectbox("Match à expliquer", expliques["GAME_ID"],
                   format_func=lambda g: " contre ".join(eq.loc[expliques.set_index("GAME_ID").loc[g, ["DOM", "EXT"]], "NOM"]))
x = expliques.set_index("GAME_ID").loc[gid]
dom, ext = eq.loc[x["DOM"]], eq.loc[x["EXT"]]

lignes = pd.DataFrame({
    "Sur les 10 derniers matchs": ["Points marqués par match", "Réussite au tir", "Matchs gagnés"],
    dom["NOM"]: [nombre(x["PTS_MOY10_DOM"]), pct(x["FG_PCT_MOY10_DOM"], 1), f'{10 * x["VICTOIRE_MOY10_DOM"]:.0f} sur 10'],
    ext["NOM"]: [nombre(x["PTS_MOY10_EXT"]), pct(x["FG_PCT_MOY10_EXT"], 1), f'{10 * x["VICTOIRE_MOY10_EXT"]:.0f} sur 10'],
})
st.dataframe(lignes, hide_index=True, width="stretch")

# Régression logistique : score = constante + somme(coefficient x variable centrée-réduite)
contrib = {v: c * (x[v] - bil["moyennes"][v]) / bil["ecarts"][v] for v, c in bil["coefficients"].items()}
noms = {"DIFF_PTS_MOY10": "les points marqués", "DIFF_FG_PCT_MOY10": "la réussite au tir", "DIFF_VICTOIRE_MOY10": "les victoires récentes"}
principal = max(contrib, key=lambda v: abs(contrib[v]))
pour = dom["NOM"] if contrib[principal] > 0 else ext["NOM"]
if abs(contrib[principal]) < .05:
    phrase = "Les deux équipes sont dans une forme presque identique : c'est surtout l'avantage du terrain qui joue."
else:
    phrase = f"Ce qui pèse le plus, c'est {noms[principal]} : avantage **{pour}**. L'équipe qui reçoit part aussi avec un petit avantage."
st.markdown(phrase)
st.caption("Le modèle ne connaît ni les blessures, ni la fatigue, ni les transferts récents. Pour un match lointain, "
           "il utilise la forme d'aujourd'hui.")
suite(3, "Tu sais ce qui compte pour gagner. À toi de monter ton équipe.")
