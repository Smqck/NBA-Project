"""Étape 1 : la fiche d'une équipe (matchs passés, matchs à venir, joueurs)."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from commun import (ORANGE, afficher, barres_joueurs, bilan_victoires, bilans, carte_joueur, carte_match, carte_star,
                    choisir, date_fr, equipes, fil, fond_equipe, joueurs, lien, lire, logo, millions, mise_en_forme,
                    nombre, pct, prochains, resultats, suite, suivie, suivre)

eq, vic = equipes(), bilan_victoires()
fil(1)
tid = choisir("Aller à une équipe", eq.sort_values("NOM").index, "id", lambda t: eq.loc[t, "NOM"], vide="Tape le nom d'une équipe")

if tid is None:
    st.switch_page("vues/equipes.py")

st.html(f'<a href="{lien("equipes")}">← Retour au classement</a>')
e, v = eq.loc[tid], vic.loc[tid]
eff = joueurs()[joueurs()["TEAM_ID"] == tid].sort_values("MIN_MATCH", ascending=False)
jouent = eff[eff["PTS_MATCH"].notna()]
masse, plafond = eff["SALAIRE"].sum(), bilans()["salaire"]["plafond_2026_27"]
r = resultats(tid)

st.html(f"""<div class="bandeau" style="{fond_equipe(e['ABREV'])}"><img src="{logo(tid)}" alt="" style="width:150px;height:150px">
<div><div class="cond titre">{e['NOM']}</div>
<div class="chiffres"><div><b>{v['V']} – {v['D']}</b><span>victoires – défaites</span></div>
<div><b>{v['RANG']}{'er' if v['RANG'] == 1 else 'e'}</b><span>conférence {'Est' if e['CONFERENCE'] == 'East' else 'Ouest'}</span></div>
<div><b>{nombre(r['POUR'].mean())}</b><span>points marqués</span></div><div><b>{nombre(r['CONTRE'].mean())}</b><span>points encaissés</span></div>
<div><b>{millions(masse)}</b><span>salaires connus ({pct(masse / plafond)} du plafond)</span></div></div></div></div>""")
if suivie() == tid:
    if st.button("Ne plus suivre", icon=":material/star:"):
        suivre(None)
        st.rerun()
elif st.button(f"Suivre les {e['NOM']}", icon=":material/star_outline:", type="primary"):
    suivre(tid)
    st.rerun()

# ------------------------------------------------ Matchs passés
st.header("La saison, match après match")
textes = [f"{'contre' if x.CHEZ else 'chez'} {eq.loc[x.ADV, 'NOM']}<br>{x.POUR} – {x.CONTRE}, {date_fr(x.DATE)}" for x in r.itertuples()]
fig = go.Figure(go.Bar(x=list(range(1, len(r) + 1)), y=r["ECART"], customdata=textes, hovertemplate="%{customdata}<extra></extra>",
                       marker=dict(color=[ORANGE if x > 0 else "#7b8292" for x in r["ECART"]], cornerradius=3)))
mise_en_forme(fig, 270, "Écart de points")
fig.update_xaxes(title="Match de la saison")
afficher(fig)
st.caption("Vers le haut, en orange : victoire. Vers le bas, en gris : défaite. Plus la barre est longue, plus l'écart est grand.")

st.subheader("Les derniers résultats")
st.html('<div class="grille large">' + "".join(carte_match(x) for _, x in r.tail(3).iloc[::-1].iterrows()) + "</div>")

# ------------------------------------------------ Matchs à venir
st.header("Les prochains matchs")
pro = prochains(tid, 6)
if pro.empty:
    st.write("Aucun match programmé.")
else:
    st.html('<div class="grille large">' + "".join(carte_match(x, avec_date=True) for _, x in pro.iterrows()) + "</div>")
    st.caption("À gauche, l'équipe qui reçoit. Les pourcentages sont la probabilité de victoire donnée par notre modèle. Horaires à l'heure de Paris.")

# ------------------------------------------------ Joueurs
st.header("Les joueurs phares")
st.html('<div class="grille stars">' + "".join(carte_star(j) for _, j in jouent.nlargest(4, "PTS_MATCH").iterrows()) + "</div>")

g, d = st.columns(2, gap="large")
with g:
    st.subheader("Qui fait quoi ?")
    choix = {"Points": ("PTS_MATCH", "pts"), "Rebonds": ("REB_MATCH", "reb"), "Passes": ("AST_MATCH", "pas"), "Contres": ("BLK_MATCH", "ctr")}
    s = st.segmented_control("Statistique par match", list(choix), default="Points", required=True)
    st.html(barres_joueurs(jouent.nlargest(7, choix[s][0]), *choix[s]))
with d:
    st.subheader("Quels profils composent l'équipe ?")
    st.caption("Part des minutes jouées par chaque profil de joueurs.")
    t = eff.dropna(subset=["GROUPE"]).groupby("NOM_GROUPE").agg(MIN=("MIN", "sum"), N=("PLAYER_ID", "size"))
    t["PART"] = t["MIN"] / t["MIN"].sum()
    t = t.reindex(lire("centres.csv")["NOM"]).fillna(0).sort_values("PART", ascending=False)
    st.html("".join(f'<div style="margin-bottom:15px"><div class="entre"><span>{n}</span><b>{pct(x["PART"])}</b></div>'
                    f'<div class="piste"><i style="width:{100 * x["PART"]:.1f}%"></i></div></div>' for n, x in t.iterrows() if x["N"]))
    absents = t.index[t["N"] == 0].tolist()
    if absents:
        st.markdown("**Profils absents :** " + ", ".join(a.lower() for a in absents) + ".")

st.subheader("Tout l'effectif")
st.html('<div class="grille">' + "".join(
    carte_joueur(j, f'{nombre(j["PTS_MATCH"])} pts par match, {millions(j["SALAIRE"])}' if pd.notna(j["PTS_MATCH"])
                 else "N'a pas encore joué cette saison") for _, j in eff.iterrows()) + "</div>")
suite(1, "Tu connais l'équipe. Regarde maintenant ses joueurs de plus près.")
