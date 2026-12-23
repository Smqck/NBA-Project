"""Une star, son style, et les joueurs qui jouent comme elle pour moins cher."""
import numpy as np
import pandas as pd
import streamlit as st

from commun import (AXES, Z, afficher, bilans, carte_recrue, choisir, distances_style, fil, fond_equipe, joueurs, lien, lire,
                    millions, nombre, photo, radar, rangs, ressemblance, stars, suite, tete)

js = joueurs()
js = js[(js["MIN"] >= 200) & js["SALAIRE"].notna()].dropna(subset=Z).set_index("PLAYER_ID", drop=False)
vedettes = stars().set_index("PLAYER_ID", drop=False)
vedettes = vedettes[vedettes.index.isin(js.index)].sort_values("SALAIRE", ascending=False)

fil(2)
st.title("Même style, moins cher")
st.markdown("Choisis une star : on te dit à quel style elle correspond, puis qui joue comme elle pour un plus petit salaire.")
pid = choisir("Ta star", vedettes.index, "id", lambda p: f'{js.loc[p, "PLAYER_NAME"]} ({js.loc[p, "ABREV"]}, {millions(js.loc[p, "SALAIRE"])})', 1626164)
pid = pid if pid is not None else vedettes.index[0]
# Les 12 stars les mieux payées, en accès direct
st.html('<div class="visages">' + "".join(
    f'<a href="{lien("sosies", id=int(p))}" class="{"ici" if p == pid else ""}">{tete(p, j["ABREV"])}<span>{j["PLAYER_NAME"].split(" ", 1)[1]}</span></a>'
    for p, j in vedettes.head(12).iterrows()) + "</div>")

# ------------------------------------------------ Son style
s = js.loc[pid]
centres = lire("centres.csv").set_index("GROUPE")
ecarts = np.sqrt(((centres[[c[2:] for c in Z]].to_numpy() - s[Z].to_numpy(dtype=float)) ** 2).sum(axis=1))
ordre = centres.assign(ECART=ecarts).sort_values("ECART")
st.html(f"""<div class="bandeau" style="{fond_equipe(s['ABREV'])}"><div class="portrait" style="background-image:url({photo(pid, True)})"></div>
<div style="flex:1;min-width:260px"><div class="cond titre">{s['PLAYER_NAME']}</div>
<div class="chiffres"><div><b>{ordre['NOM'].iloc[0]}</b><span>son style le plus proche</span></div>
<div><b>{ordre['NOM'].iloc[1]}</b><span>son deuxième style</span></div>
<div><b>{millions(s['SALAIRE'])}</b><span>son salaire</span></div></div>
<div style="margin-top:12px;max-width:60ch">{ordre['DESCRIPTION'].iloc[0]}</div></div></div>""")

# ------------------------------------------------ Les sosies
st.header("Qui joue comme lui, pour moins cher ?")
prix = {"Moins cher que lui": s["SALAIRE"], "Moitié prix": s["SALAIRE"] / 2, "Moins de 10 M$": 10e6}
prix = {k: v for k, v in prix.items() if v <= s["SALAIRE"]}
choix = st.segmented_control("Budget", list(prix), default="Moitié prix", required=True)
candidats = js[js["SALAIRE"] < prix[choix]]
d = distances_style(s, candidats).head(8)
if d.empty:
    st.info("Aucun joueur sous ce prix. Choisis un budget plus large.")
    st.stop()
r = ressemblance(d)
if ressemblance(distances_style(s, js).head(1)).iloc[0] < 70:   # tous salaires confondus
    st.info(f"**{s['PLAYER_NAME']} a un style très rare** : même le joueur le plus proche, tous salaires confondus, ne lui ressemble qu'en partie.")
elif r.iloc[0] < 70:
    st.info("**À ce prix, personne ne lui ressemble vraiment.** Essaie un budget plus large.")

affaire = (candidats.loc[d.index, "SALAIRE_ESTIME"] - candidats.loc[d.index, "SALAIRE"]).idxmax()
st.html('<div class="recrues">' + "".join(
    carte_recrue(js.loc[p], coin=f"{int(r[p])} / 100", ruban="Meilleure affaire" if p == affaire else "",
                 page=lien("comparer", a=int(pid), b=int(p)),
                 bas=f'<div class="entre"><span>Valeur estimée</span><b>{millions(js.loc[p, "SALAIRE_ESTIME"])}</b></div>')
    for p in d.index) + "</div>")
st.caption("En haut à droite de chaque photo, la ressemblance : 90 veut dire « plus proche de lui que 90 % des paires de joueurs NBA ne le sont entre eux ». "
           "Elle compare 11 statistiques de style, pas le niveau. « Meilleure affaire » : le plus grand écart entre valeur estimée et salaire, "
           f"avec une erreur typique de {millions(bilans()['salaire']['erreur_type_pct_plafond'] / 100 * bilans()['salaire']['plafond_2026_27'])}. "
           "Clique sur un joueur pour le comparer à la star.")

g, dr = st.columns([1.2, 1], gap="large", vertical_alignment="center")
proche = js.loc[d.index[0]]
with g:
    st.subheader("Le plus proche, face à la star")
    afficher(radar([(x["PLAYER_NAME"], rangs().loc[x["PLAYER_ID"]].tolist()) for x in (s, proche)], list(AXES.values())), fige=True)
with dr:
    fois = s["SALAIRE"] / proche["SALAIRE"]
    st.html(f'<div class="carte" style="padding:22px 24px"><div class="cond" style="font-size:3.4rem;line-height:1">{nombre(fois)} fois moins cher</div>'
            f'<div style="margin-top:8px">{proche["PLAYER_NAME"]} touche {millions(proche["SALAIRE"])}, contre {millions(s["SALAIRE"])} pour {s["PLAYER_NAME"]}.</div>'
            f'<div class="gris" style="margin-top:10px">Points par match : {nombre(proche["PTS_MATCH"])} contre {nombre(s["PTS_MATCH"])}.</div></div>')
    if pd.notna(proche["EXPERIENCE"]) and proche["EXPERIENCE"] < 4:
        st.caption("Il est en début de carrière : un barème limite son salaire, ce qui explique une partie de l'écart.")

suite(3, "Tu connais les bonnes affaires. À toi de monter une équipe sans exploser le budget.")
