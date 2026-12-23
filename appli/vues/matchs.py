"""Page d'accueil : les matchs d'une journée, avec la prédiction du modèle."""
import pandas as pd
import streamlit as st

from commun import (SAISON, bilan_victoires, bilans, date_fr, equipes, heure_paris, lire, logo, nombre, pct)

m = lire("matchs.csv")
m = m[m["SEASON"] == SAISON]
eq, vic, bil = equipes(), bilan_victoires(), bilans()["prediction"]
joues = m[(m["STATUT"] == "joue") & m["PROBA_DOM"].notna()]
bons = ((joues["PROBA_DOM"] > .5) == (joues["VICTOIRE_DOM"] == 1))

st.title("Qui va gagner ce soir ?")
st.markdown(f"Notre modèle compare la forme des deux équipes sur leurs 10 derniers matchs. Cette saison, il a trouvé "
            f"le vainqueur de **{bons.sum()} matchs sur {len(bons)}** ({pct(bons.mean())}).")

# ------------------------------------------------ Choix de la journée
dates = sorted(m["DATE"].dt.date.unique())
a_venir = sorted(m[m["STATUT"] == "a_venir"]["DATE"].dt.date.unique())
# On ouvre sur la prochaine journée de matchs, à la date de New York. Si les données
# n'ont pas été mises à jour depuis longtemps, les matchs à venir restent les bons.
aujourdhui = pd.Timestamp.now("America/New_York").date()
defaut = next((d for d in a_venir if d >= aujourdhui), dates[-1])
col, _ = st.columns([1, 2])
jour = col.date_input("Journée", value=defaut, min_value=dates[0], max_value=dates[-1], format="DD/MM/YYYY")
du_jour = m[m["DATE"].dt.date == jour]


def cote(tid, droite, texte):
    e = eq.loc[tid]
    return (f'<div class="cote{" d" if droite else ""}"><img src="{logo(tid)}" alt="{e["NOM"]}">'
            f'<div><div class="cond abr">{e["ABREV"]}</div><div class="gris" style="font-size:.85rem">{texte}</div></div></div>')


def carte(x):
    p = x["PROBA_DOM"]
    fini = x["STATUT"] == "joue"
    b = [f'{vic.loc[t, "V"]} V, {vic.loc[t, "D"]} D' if t in vic.index else "" for t in (x["DOM"], x["EXT"])]
    if fini:
        milieu = f'<div class="cond score">{int(x["PTS_DOM"])} – {int(x["PTS_EXT"])}</div>'
    else:
        h, lendemain = heure_paris(x["DATE"], x["HEURE"])
        milieu = f'<div class="gris" style="text-align:center;font-size:.85rem">{h}{"<br>le lendemain" if lendemain else ""}</div>'
    h = f'<div class="carte"><div class="duel">{cote(x["DOM"], False, b[0])}{milieu}{cote(x["EXT"], True, b[1])}</div>'
    if pd.isna(p):
        raison = "Terrain neutre : pas de prédiction" if x["NEUTRE"] else "Moins de 10 matchs joués : pas de prédiction"
        return h + f'<div class="entre gris" style="margin-top:14px">{raison}</div></div>'
    h += (f'<div class="barre"><i class="{"fav" if p > .5 else ""}" style="width:{100 * p:.1f}%"></i>'
          f'<i class="{"fav" if p <= .5 else ""}" style="flex:1"></i></div>'
          f'<div class="entre"><b>{pct(p)}</b><b>{pct(1 - p)}</b></div>')
    if fini:
        ok = (p > .5) == (x["VICTOIRE_DOM"] == 1)
        h += f'<div style="font-size:.9rem;margin-top:4px">{"✓ Vainqueur trouvé" if ok else "✗ Le modèle s’est trompé"}</div>'
    return h + "</div>"


st.subheader(date_fr(pd.Timestamp(jour), jour=True).capitalize())
if du_jour.empty:
    st.info("Aucun match ce jour-là. Choisis une autre date.")
    st.stop()
st.html('<div class="grille large">' + "".join(carte(x) for _, x in du_jour.iterrows()) + "</div>")
st.caption("À gauche, l'équipe qui reçoit. Le pourcentage est la probabilité de victoire estimée ; en orange, le favori. "
           "Les horaires sont à l'heure de Paris : un match du soir aux États-Unis se joue souvent dans la nuit chez nous.")

# ------------------------------------------------ Explication d'un match
expliques = du_jour[du_jour["PROBA_DOM"].notna()]
if expliques.empty:
    st.stop()
st.subheader("Pourquoi cette prédiction ?")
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
