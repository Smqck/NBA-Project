"""Étape 1 : le classement des 30 équipes."""
import streamlit as st

from commun import bilan_victoires, chercher, equipes, fil, lien, logo, resultats, sombre, suite, suivie

eq, vic = equipes(), bilan_victoires()
fil(1)
st.title("Qui gagne en ce moment ?")
chercher("Aller à une équipe", eq.sort_values("NOM").index, lambda t: eq.loc[t, "NOM"], "Tape le nom d'une équipe", "vues/equipe.py")
st.markdown("Le classement de la saison 2026-27. Clique sur une équipe pour voir ses matchs et ses joueurs.")
for col, conf, nom in zip(st.columns(2, gap="medium"), ["East", "West"], ["Conférence Est", "Conférence Ouest"]):
    t = vic[vic["CONF"] == conf].sort_values(["PCT", "V"], ascending=False)
    h = ""
    for place, (i, v) in enumerate(t.iterrows(), 1):
        serie = "".join(f'<i class="{"v" if x > 0 else ""}">{"V" if x > 0 else "D"}</i>' for x in resultats(i).tail(5)["ECART"])
        h += (f'<a class="rang" href="{lien("equipe", id=i)}" style="--c:{sombre(eq.loc[i, "ABREV"])}"><span class="cond n">{place}</span>'
              f'<img src="{logo(i)}" alt=""><b>{eq.loc[i, "NOM"]}{" ★" if i == suivie() else ""}</b><b>{v["V"]} – {v["D"]}</b><span class="serie">{serie}</span></a>')
    with col:
        st.header(nom)
        st.html(h)
st.caption("À droite, les 5 derniers matchs, du plus ancien au plus récent (V : victoire, D : défaite). "
           "Classement au pourcentage de victoires, sans les règles de départage officielles.")
suite(1, "Tu sais qui gagne. Mais une équipe, ce sont d'abord des joueurs.")
