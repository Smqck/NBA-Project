"""Deux joueurs face à face."""
import pandas as pd
import streamlit as st

from commun import (AXES, afficher, choisir, fond_equipe, joueurs, millions, nombre, pct, photo, radar, rangs)

js = joueurs()
js = js[js["PLAYER_ID"].isin(rangs().index)].set_index("PLAYER_ID", drop=False)
st.title("Comparer deux joueurs")
c1, c2 = st.columns(2, gap="medium")
nom = lambda p: f'{js.loc[p, "PLAYER_NAME"]} ({js.loc[p, "ABREV"]})'
choix = []
for col, cle, defaut in [(c1, "a", 1629029), (c2, "b", 1628983)]:
    with col:
        p = choisir("Premier joueur" if cle == "a" else "Second joueur", js.index, cle, nom, defaut)
        j = js.loc[p]
        choix.append(j)
        st.html(f"""<div class="bandeau" style="{fond_equipe(j['ABREV'])};padding:18px 22px;flex-wrap:nowrap;gap:16px;min-height:142px"><div class="portrait" style="width:150px;height:110px;flex:none;align-self:flex-end;background-image:url({photo(p, True)});margin-bottom:-18px"></div>
<div><div class="cond" style="font-size:1.9rem;line-height:1.05">{j['PLAYER_NAME']}</div><div>{j['NOM_GROUPE']}</div></div></div>""")
a, b = choix
if a["PLAYER_ID"] == b["PLAYER_ID"]:
    st.info("Choisis deux joueurs différents.")
    st.stop()

g, d = st.columns(2, gap="large")
with g:
    st.subheader("Style de jeu")
    r = rangs()
    afficher(radar([(x["PLAYER_NAME"], r.loc[x["PLAYER_ID"]].tolist()) for x in choix], list(AXES.values())), fige=True)
    st.caption("Rang parmi les joueurs ayant joué au moins 200 minutes : 90 veut dire « mieux que 90 % d'entre eux ».")
with d:
    st.subheader("Cette saison")
    # (libellé, colonne, format, True si plus grand = mieux)
    lignes = [("Points par match", "PTS_MATCH", nombre, True), ("Rebonds par match", "REB_MATCH", nombre, True),
              ("Passes par match", "AST_MATCH", nombre, True), ("Interceptions par match", "STL_MATCH", nombre, True),
              ("Contres par match", "BLK_MATCH", nombre, True), ("Pertes de balle par match", "TO_MATCH", nombre, False),
              ("Réussite à 3 points", "FG3_PCT", lambda x: pct(x, 1), True), ("Réussite aux lancers francs", "FT_PCT", lambda x: pct(x, 1), True),
              ("Minutes par match", "MIN_MATCH", nombre, None), ("Salaire", "SALAIRE", millions, None),
              ("Valeur estimée", "SALAIRE_ESTIME", millions, None)]
    h = (f'<div class="ligne" style="grid-template-columns:1fr 1.4fr 1fr"><b>{a["PLAYER_NAME"]}</b><span></span><b style="text-align:right">{b["PLAYER_NAME"]}</b></div>')
    for lib, c, f, sens in lignes:
        x, y = a[c], b[c]
        gras = ["400", "400"]
        if sens is not None and pd.notna(x) and pd.notna(y) and x != y:
            gras[0 if (x > y) == sens else 1] = "700"
        styles = [f'font-weight:{p};color:{"#f1efea" if p == "700" or sens is None else "#a5abb8"}' for p in gras]
        h += (f'<div class="ligne" style="grid-template-columns:1fr 1.4fr 1fr"><span style="{styles[0]}">{f(x)}</span>'
              f'<span class="gris" style="text-align:center;font-size:.92rem">{lib}</span><span style="text-align:right;{styles[1]}">{f(y)}</span></div>')
    st.html(h)
    st.caption("En gras, le meilleur des deux.")
