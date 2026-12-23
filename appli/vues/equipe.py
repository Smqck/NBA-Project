"""Fiche d'une équipe : bilan, masse salariale, composition par profil et effectif."""
import pandas as pd
import streamlit as st

from commun import (SAISON, bilan_victoires, bilans, carte_joueur, choisir, date_fr, equipes, fond_equipe,
                    joueurs, lire, logo, millions, nombre, pct)

eq, vic = equipes(), bilan_victoires()
st.title("Équipes")
tid = choisir("Équipe", eq.sort_values("NOM").index, "id", lambda t: eq.loc[t, "NOM"], defaut=1610612738)
e, v = eq.loc[tid], vic.loc[tid]
eff = joueurs()[joueurs()["TEAM_ID"] == tid].sort_values("MIN_MATCH", ascending=False)
masse, plafond = eff["SALAIRE"].sum(), bilans()["salaire"]["plafond_2026_27"]
conf = {"East": "Est", "West": "Ouest"}[e["CONFERENCE"]]

m = lire("matchs.csv")
m = m[(m["SEASON"] == SAISON) & ((m["DOM"] == tid) | (m["EXT"] == tid))]
joues = m[m["STATUT"] == "joue"]
gagne = (joues["DOM"] == tid) == (joues["VICTOIRE_DOM"] == 1)
pour = joues["PTS_DOM"].where(joues["DOM"] == tid, joues["PTS_EXT"]).mean()
contre = joues["PTS_EXT"].where(joues["DOM"] == tid, joues["PTS_DOM"]).mean()

st.html(f"""<div class="bandeau" style="{fond_equipe(e['ABREV'])}"><img src="{logo(tid)}" alt="" style="width:130px;height:130px">
<div><div class="cond titre">{e['NOM']}</div>
<div class="chiffres"><div><b>{v['V']} – {v['D']}</b><span>victoires – défaites</span></div>
<div><b>{v['RANG']}{'er' if v['RANG'] == 1 else 'e'}</b><span>conférence {conf}</span></div>
<div><b>{nombre(pour)}</b><span>points marqués</span></div><div><b>{nombre(contre)}</b><span>points encaissés</span></div>
<div><b>{millions(masse)}</b><span>salaires connus ({pct(masse / plafond)} du plafond)</span></div></div></div></div>""")

g, d = st.columns(2, gap="large")
with g:
    st.subheader("10 derniers matchs")
    h = ""
    for (_, x), ok in list(zip(joues.iterrows(), gagne))[-10:][::-1]:
        chez = x["DOM"] == tid
        adv = eq.loc[x["EXT"] if chez else x["DOM"]]
        s = (x["PTS_DOM"], x["PTS_EXT"]) if chez else (x["PTS_EXT"], x["PTS_DOM"])
        h += (f'<div class="ligne" style="grid-template-columns:30px 1fr auto auto"><span class="rond {"v" if ok else ""}">{"V" if ok else "D"}</span>'
              f'<span>{"contre" if chez else "chez"} {adv["NOM"]}</span><b>{int(s[0])} – {int(s[1])}</b>'
              f'<span class="gris" style="font-size:.85rem">{date_fr(x["DATE"])}</span></div>')
    st.html(h)
with d:
    st.subheader("Composition par profil")
    st.caption("Part des minutes de l'équipe jouées par chaque profil de joueurs.")
    r = eff.dropna(subset=["GROUPE"]).groupby("NOM_GROUPE").agg(MIN=("MIN", "sum"), N=("PLAYER_ID", "size"))
    r["PART"] = r["MIN"] / r["MIN"].sum()
    tous = lire("centres.csv")["NOM"]
    r = r.reindex(tous).fillna(0).sort_values("PART", ascending=False)
    st.html("".join(f'<div style="margin-bottom:13px"><div class="entre"><span>{n}</span><b>{pct(x["PART"])}</b></div>'
                    f'<div class="piste" style="margin-top:5px"><i style="width:{100 * x["PART"]:.1f}%"></i></div></div>' for n, x in r.iterrows()))
    absents = r.index[r["N"] == 0].tolist()
    if absents:
        st.markdown("**Profils absents de l'effectif :** " + ", ".join(a.lower() for a in absents) + ".")

st.subheader("Effectif")
st.caption("Classé par temps de jeu. Clique sur un joueur pour ouvrir sa fiche.")
st.html('<div class="grille">' + "".join(
    carte_joueur(j, f'{nombre(j["PTS_MATCH"])} pts par match, {millions(j["SALAIRE"])}' if pd.notna(j["PTS_MATCH"])
                 else "N'a pas encore joué cette saison") for _, j in eff.iterrows()) + "</div>")
