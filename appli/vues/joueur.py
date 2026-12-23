"""Étape 2 : la fiche d'un joueur (style, valeur, forme, stars proches, parcours)."""
import html

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from commun import (AXES, BLEU, ORANGE, SAISON, afficher, arrivee_fr, bilans, carte_joueur,
                    choisir, date_fr, dessin, distances_style, equipes, fil, fond_equipe, joueurs, lien, lire, logo, millions, mise_en_forme, nombre,
                    photo, radar, rangs, ressemblance, saison_txt, sombre, stars, suite)

js, eq = joueurs().set_index("PLAYER_ID", drop=False), equipes()
fil(2)
pid = choisir("Aller à un joueur", js.index, "id", lambda p: f'{js.loc[p, "PLAYER_NAME"]} ({js.loc[p, "ABREV"]})', vide="Tape le nom d'un joueur")

if pid is None:
    st.switch_page("vues/joueurs.py")

j = js.loc[pid]
st.html(f'<a href="{lien("joueurs")}">← Tous les joueurs</a> &nbsp; <a href="{lien("equipe", id=int(j["TEAM_ID"]))}">Voir son équipe →</a>')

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
        afficher(radar([(j["PLAYER_NAME"], rangs().loc[pid].tolist())], list(AXES.values())), fige=True)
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

# ------------------------------------------------ Graphiques
mj = lire("matchs_joueurs.csv")
mj = mj[mj["PLAYER_ID"] == pid].sort_values("DATE")
carriere = lire("saisons.csv")
carriere = carriere[carriere["PLAYER_ID"] == pid].sort_values("SEASON")
if len(mj) >= 3:
    st.header("En forme ou pas ?")
    choix = {"Points": "PTS", "Rebonds": "REB", "Passes": "AST"}
    nom_stat = st.segmented_control("Statistique", list(choix), default="Points", required=True)
    c = choix[nom_stat]
    g, d = st.columns([1.5, 1], gap="large")
    with g:
        st.subheader("Cette saison")
        textes = [f"{a.replace('vs.', 'contre').replace('@', 'chez')}, {date_fr(b)}<br>{v} {nom_stat.lower()}" for a, b, v in zip(mj["MATCHUP"], mj["DATE"], mj[c])]
        fig = go.Figure(go.Bar(x=list(range(1, len(mj) + 1)), y=mj[c], marker=dict(color="#4a505d", cornerradius=3),
                               customdata=textes, hovertemplate="%{customdata}<extra></extra>"))
        fig.add_trace(go.Scatter(x=list(range(1, len(mj) + 1)), y=mj[c].rolling(5).mean(), mode="lines", line=dict(color=ORANGE, width=3),
                                 hovertemplate="Moyenne sur 5 matchs : %{y:.1f}<extra></extra>"))
        mise_en_forme(fig, 290)
        fig.update_xaxes(title="Match joué")
        afficher(fig)
        st.caption("Barres : chaque match. Ligne orange : moyenne de ses 5 derniers matchs.")
    with d:
        st.subheader("Sa carrière")
        fig = go.Figure(go.Scatter(x=[saison_txt(x) for x in carriere["SEASON"]], y=carriere[f"{c}_MATCH"], mode="lines+markers",
                                   line=dict(color=BLEU, width=3), marker=dict(size=9), hovertemplate="%{x} : %{y:.1f}<extra></extra>"))
        mise_en_forme(fig, 290)
        fig.update_yaxes(rangemode="tozero")
        fig.update_xaxes(nticks=7, type="category")
        afficher(fig)
        st.caption(f"{nom_stat} par match, saison par saison.")

# ------------------------------------------------ Les stars au style le plus proche
if pd.notna(j["GROUPE"]):
    st.header("Quelles stars lui ressemblent ?")
    st.markdown("On compare 11 statistiques de style. **Plus une star est proche du centre, plus elle joue comme lui.** Chaque star a une note sur 100 : passe la souris dessus pour la voir (sur téléphone, elle est déjà affichée).")
    proches = distances_style(j, stars().set_index("PLAYER_ID", drop=False)).head(6)
    notes = ressemblance(proches)
    # Rayon proportionnel à la distance : la plus lointaine des six est au bord
    rayon = 42 * proches / proches.max()
    angles = np.deg2rad(-90 + 60 * np.array([0, 3, 1, 4, 2, 5])[:len(proches)])
    # Le cadre est plus large que haut : on corrige la hauteur pour garder des distances justes
    px, py = 50 + rayon * np.cos(angles) * .98, 47 + rayon * np.sin(angles) * .98
    cercles = "".join(f'<ellipse cx="50" cy="47" rx="{k * .98}" ry="{k * .98}" fill="none" stroke="#2c303a" stroke-width=".35"/>' for k in (14, 28, 42))
    traits = "".join(f'<line x1="50" y1="47" x2="{a:.1f}" y2="{b:.1f}" stroke="#e76624" stroke-width=".6"/>' for a, b in zip(px, py))
    astres = "".join(
        f'<a class="astre" href="{lien("joueur", id=int(p))}" style="left:{a:.1f}%;top:{b:.1f}%">'
        f'<span style="background-color:{sombre(js.loc[p, "ABREV"])};background-image:url({photo(p)})">'
        f'<em style="--n:{int(notes[p])}%"><b>{int(notes[p])}</b><small>sur 100</small></em></span>{js.loc[p, "PLAYER_NAME"]}</a>'
        for p, a, b in zip(proches.index, px, py))
    g, d = st.columns([1.5, 1], gap="large", vertical_alignment="center")
    ciel = dessin(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" preserveAspectRatio="none">{cercles}{traits}</svg>')
    g.html(f'<div class="ciel" style="background-image:{html.escape(ciel)}">{astres}'
           f'<div class="astre centre" style="left:50%;top:47%"><span style="background-color:{sombre(j["ABREV"])};background-image:url({photo(pid)})"></span></div></div>')
    with d:
        st.markdown(f"**La plus proche : {js.loc[proches.index[0], 'PLAYER_NAME']}**, du groupe « {js.loc[proches.index[0], 'NOM_GROUPE']} ».")
        st.caption("Stars : les 60 joueurs dont la valeur estimée est la plus forte. Une note de 90 veut dire : plus proche de lui que 90 % des paires de joueurs NBA ne le sont entre eux. "
                   "Le style se ressemble, pas forcément le niveau.")
        st.html(f'<a class="carte" href="{lien("comparer", a=pid, b=int(proches.index[0]))}"><b>Les comparer en détail →</b></a>')
        if pid in stars()["PLAYER_ID"].values and pd.notna(j["SALAIRE"]) and j["MIN"] >= 200:
            st.html(f'<a class="carte" href="{lien("sosies", id=int(pid))}"><b>Le même style, moins cher →</b></a>')
        st.markdown("**Et parmi tous les joueurs :**")
        st.html('<div style="display:grid;gap:6px">' + "".join(carte_joueur(js.loc[p]) for p in distances_style(j, js).index[:3]) + "</div>")

st.header("Parcours")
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

mj = mj.iloc[::-1].head(5)
if len(mj):
    st.subheader("5 derniers matchs")
    t = pd.DataFrame({"Date": mj["DATE"].map(date_fr), "Match": mj["MATCHUP"].str.replace("vs.", "contre").str.replace("@", "chez"),
                      "Résultat": mj["WL"].map({"W": "Victoire", "L": "Défaite"}), "Minutes": mj["MIN"], "Points": mj["PTS"],
                      "Rebonds": mj["REB"], "Passes": mj["AST"], "+/-": mj["PLUS_MINUS"]})
    st.dataframe(t, hide_index=True, width="stretch")

suite(2, "Des équipes, des joueurs : est-ce assez pour deviner le résultat d'un match ?")
