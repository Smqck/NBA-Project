"""Fiche d'un joueur : stats, profil, salaire, parcours et joueurs similaires."""
import numpy as np
import pandas as pd
import streamlit as st

from commun import (AXES, SAISON, afficher, arrivee_fr, bilans, carte_joueur, choisir, date_fr, equipes, fond_equipe,
                    joueurs, lire, logo, millions, nombre, pct, photo, radar, rangs, saison_txt)

js, eq = joueurs().set_index("PLAYER_ID", drop=False), equipes()
st.title("Joueurs")
pid = choisir("Joueur", js.index, "id", lambda p: f'{js.loc[p, "PLAYER_NAME"]} ({js.loc[p, "ABREV"]})', defaut=1641705)
j = js.loc[pid]

# Certaines infos manquent pour quelques joueurs : on n'affiche que ce qu'on connaît
infos = []
if pd.notna(j["NUMERO"]):
    infos.append(f'#{str(j["NUMERO"]).removesuffix(".0")}')
if pd.notna(j["POSTE"]):
    infos.append(j["POSTE"])
infos.append(eq.loc[j["TEAM_ID"], "NOM"])
if pd.notna(j["AGE"]):
    infos.append(f'{int(j["AGE"])} ans')
if pd.notna(j["TAILLE"]):
    pieds, pouces = str(j["TAILLE"]).split("-")
    infos.append(f"{(int(pieds) * 12 + int(pouces)) * 2.54 / 100:.2f} m".replace(".", ","))
stats = [(nombre(j[f"{c}_MATCH"]), t) for c, t in [("PTS", "points"), ("REB", "rebonds"), ("AST", "passes"), ("MIN", "minutes")]]
st.html(f"""<div class="bandeau" style="{fond_equipe(j['ABREV'])}"><div class="portrait" style="background-image:url({photo(pid, True)})"></div>
<div style="flex:1;min-width:260px"><div class="cond titre">{j['PLAYER_NAME']}</div>
<div>{', '.join(infos)}</div>
<div class="chiffres">{''.join(f'<div><b>{a}</b><span>{b} par match</span></div>' for a, b in stats)}
<div><b>{millions(j['SALAIRE'])}</b><span>salaire {saison_txt(SAISON)}</span></div></div></div>
<img src="{logo(j['TEAM_ID'])}" alt="" style="width:90px;height:90px"></div>""")

g, d = st.columns(2, gap="large")
with g:
    st.subheader("Style de jeu")
    if pid in rangs().index:
        afficher(radar([(j["PLAYER_NAME"], rangs().loc[pid].tolist())], list(AXES.values())))
        st.caption("Rang parmi les joueurs ayant joué au moins 200 minutes cette saison : 90 veut dire « mieux que 90 % d'entre eux ». "
                   "Les stats sont ramenées à 36 minutes de jeu.")
    else:
        st.info("Moins de 200 minutes jouées cette saison : pas assez pour décrire son style.")
with d:
    st.subheader("Profil")
    if pd.notna(j["GROUPE"]):
        c = lire("centres.csv").set_index("GROUPE").loc[j["GROUPE"]]
        st.markdown(f"#### {c['NOM']}\n{c['DESCRIPTION']}")
        z = j[[k for k in js.columns if k.startswith("Z_")]].astype(float)
        noms = {"PTS_36": "points", "AST_36": "passes", "TO_36": "pertes de balle", "OREB_36": "rebonds offensifs",
                "DREB_36": "rebonds défensifs", "STL_36": "interceptions", "BLK_36": "contres", "PART_3PTS": "part de tirs à 3 points",
                "PART_LF": "lancers francs obtenus", "TS": "réussite au tir", "FT_PCT": "réussite aux lancers francs"}
        z.index = [noms[k[2:]] for k in z.index]
        haut, bas = z[z > .5].nlargest(3), z[z < -.5].nsmallest(2)
        if len(haut):
            st.markdown("**Au-dessus de la moyenne :** " + ", ".join(haut.index) + ".")
        if len(bas):
            st.markdown("**En dessous :** " + ", ".join(bas.index) + ".")
        if j["SAISON_GROUPE"] != SAISON:
            st.caption(f"Profil calculé sur {saison_txt(j['SAISON_GROUPE'])}, faute de minutes cette saison.")
    else:
        st.write("Pas assez de minutes jouées pour lui attribuer un profil.")

    st.subheader("Salaire et valeur")
    s, est, bil = j["SALAIRE"], j["SALAIRE_ESTIME"], bilans()["salaire"]
    if pd.isna(est):
        st.write(f"Salaire réel : **{millions(s)}**. Pas assez de minutes pour estimer sa valeur.")
    else:
        maxi = max(est, 0 if pd.isna(s) else s, 1) * 1.05
        h = ""
        for n, val, coul in [("Salaire réel", s, "#e76624"), ("Valeur estimée d'après ses stats", est, "#5b616e")]:
            largeur = 0 if pd.isna(val) else 100 * val / maxi
            h += (f'<div style="margin-bottom:12px"><div class="entre"><span>{n}</span><b>{millions(val)}</b></div>'
                  f'<div class="piste" style="margin-top:5px"><i style="width:{largeur:.1f}%;background:{coul}"></i></div></div>')
        st.html(h)
        marge = bil["erreur_type_pct_plafond"] / 100 * bil["plafond_2026_27"]
        if pd.isna(s):
            verdict = "Son salaire n'est pas communiqué : impossible de comparer."
        elif est - s > marge:
            verdict = "**Sous-payé** : il produit plus que ce que son salaire laisse attendre."
            if j["EXPERIENCE"] < 4:
                verdict += " C'est normal pour un début de carrière : le salaire des contrats rookies est fixé par un barème."
        elif s - est > marge:
            verdict = "**Surpayé** au vu de ses statistiques de cette saison."
        else:
            verdict = "**Payé à peu près à sa valeur**, compte tenu de la marge d'erreur."
        st.markdown(verdict)
        st.caption(f"Estimation à ± {millions(marge)} près. Elle ne voit ni la défense sans ballon, ni les blessures, ni la notoriété.")

st.subheader("Parcours")
st.markdown(f"**Arrivée dans son équipe actuelle :** {arrivee_fr(j['ARRIVEE'])}.")
h = lire("historique.csv")
h = h[h["PLAYER_ID"] == pid].sort_values("DEBUT")
if h.empty:
    st.write("Aucun match de saison régulière joué en NBA pour l'instant.")
else:
    # On regroupe les saisons consécutives passées dans la même équipe
    h["ETAPE"] = (h["TEAM_ID"] != h["TEAM_ID"].shift()).cumsum()
    etapes = ""
    for _, t in h.groupby("ETAPE", sort=True):
        a, b = t["SEASON"].min(), t["SEASON"].max()
        periode = saison_txt(a) if a == b else f"{saison_txt(a)} à {saison_txt(b)}"
        etapes += (f'<div class="carte" style="display:flex;gap:12px;align-items:center"><img src="{logo(t["TEAM_ID"].iloc[0])}" alt="" style="width:46px;height:46px">'
                   f'<div><b>{eq.loc[t["TEAM_ID"].iloc[0], "NOM"]}</b><div class="gris" style="font-size:.9rem">{periode}<br>{int(t["GP"].sum())} matchs</div></div></div>')
    st.html(f'<div class="grille">{etapes}</div>')
    if h["SEASON"].min() == 2003:
        st.caption("Nos données commencent en 2003-04.")
    with st.expander("Statistiques saison par saison"):
        t = h.assign(Saison=h["SEASON"].map(saison_txt), Équipe=h["TEAM_ID"].map(eq["ABREV"])).iloc[::-1]
        t = t.rename(columns={"GP": "Matchs", "MIN_MATCH": "Minutes", "PTS_MATCH": "Points", "REB_MATCH": "Rebonds", "AST_MATCH": "Passes"})
        for a, b in [("FG_PCT", "Tirs %"), ("FG3_PCT", "3 pts %"), ("FT_PCT", "LF %")]:
            t[b] = 100 * t[a]
        cols = ["Minutes", "Points", "Rebonds", "Passes", "Tirs %", "3 pts %", "LF %"]
        st.dataframe(t[["Saison", "Équipe", "Matchs"] + cols], hide_index=True, width="stretch",
                     column_config={c: st.column_config.NumberColumn(format="%.1f") for c in cols})

mj = lire("matchs_joueurs.csv")
mj = mj[mj["PLAYER_ID"] == pid].sort_values("DATE", ascending=False).head(5)
if len(mj):
    st.subheader("5 derniers matchs")
    t = pd.DataFrame({"Date": mj["DATE"].map(date_fr), "Match": mj["MATCHUP"].str.replace("vs.", "contre").str.replace("@", "chez"),
                      "Résultat": mj["WL"].map({"W": "Victoire", "L": "Défaite"}), "Minutes": mj["MIN"], "Points": mj["PTS"],
                      "Rebonds": mj["REB"], "Passes": mj["AST"], "+/-": mj["PLUS_MINUS"]})
    st.dataframe(t, hide_index=True, width="stretch")

# Joueurs similaires : plus petite distance entre les 11 variables de style centrées-réduites
zc = [c for c in js.columns if c.startswith("Z_")]
if pd.notna(j["GROUPE"]):
    st.subheader("Joueurs au style le plus proche")
    autres = js.dropna(subset=zc).drop(index=pid)
    dist = np.sqrt(((autres[zc] - j[zc].astype(float)) ** 2).sum(axis=1))
    st.html('<div class="grille">' + "".join(carte_joueur(js.loc[p]) for p in dist.nsmallest(4).index) + "</div>")
