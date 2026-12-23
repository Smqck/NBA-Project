"""Accueil : la question du projet, le fil rouge en 4 étapes et l'équipe suivie."""
import streamlit as st

from commun import (ETAPES, bilan_victoires, bilans, carte_match, carte_star, dessin, equipes, fond_equipe, joueurs, lien,
                    logo, pct, photo, prochains, resultats, sombre, suivie, suivre)

eq, vic, b = equipes(), bilan_victoires(), bilans()
js = joueurs()
tetes = js[js["MIN"] >= 200].nlargest(3, "PTS_MATCH")

# ------------------------------------------------ La question du projet
TERRAIN = dessin("""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 400" fill="none" stroke="#111318" stroke-opacity=".2" stroke-width="5">
<circle cx="500" cy="200" r="72"/><path d="M500 0V400M1000 118H810V282H1000M810 140a60 60 0 0 0 0 120M1000 24H915C690 60 690 340 915 376H1000M0 118H190V282H0M190 140a60 60 0 0 1 0 120M0 24H85C310 60 310 340 85 376H0"/></svg>""")
st.html(f"""<style>
.heros{{position:relative;overflow:hidden;border-radius:6px;background-color:#e76624;background-image:{TERRAIN};background-size:cover;background-position:center;color:#111318;display:grid;grid-template-columns:1.15fr 1fr;min-height:390px}}
.heros .txt{{padding:38px 0 34px 38px;position:relative;z-index:2;align-self:center}}
.heros h1{{font-family:'Barlow Condensed',sans-serif!important;font-weight:800!important;font-size:5.2rem!important;line-height:.92!important;margin:0;padding:0;color:#111318;text-wrap:balance}}
.heros p{{font-size:1.12rem;font-weight:500;margin:18px 0 0;max-width:33rem}}
.heros .photos{{position:relative;z-index:1}}
.heros .photos img{{position:absolute;bottom:0;max-width:none}}
.pas{{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-top:8px}}
.pas a{{display:flex;flex-direction:column;border-radius:6px;padding:18px 18px 16px;color:#fff;min-height:215px}}
.pas a:hover{{filter:brightness(1.14)}}
.pas .num{{font-size:3rem;line-height:.9}}.pas .q{{font-size:1.55rem;line-height:1.05;margin:6px 0 8px}}
.pas .vu{{margin-top:auto;font-size:.95rem}}
.choix{{display:grid;grid-template-columns:repeat(auto-fill,minmax(98px,1fr));gap:6px}}
.choix a{{border-radius:5px;padding:10px 4px 8px;text-align:center;font-weight:700}}
.choix a:hover{{filter:brightness(1.35)}}.choix img{{width:54px;height:54px;display:block;margin:0 auto 3px}}
@media(max-width:900px){{.pas{{grid-template-columns:1fr 1fr}}.heros h1{{font-size:3.8rem!important}}}}
@media(max-width:640px){{.heros{{grid-template-columns:1fr}}.heros .txt{{padding:24px 20px 0}}.heros h1{{font-size:3.2rem!important}}
.heros .photos{{height:210px}}.pas a{{min-height:180px;padding:14px}}.pas .q{{font-size:1.3rem}}.choix{{grid-template-columns:repeat(5,1fr)}}.choix img{{width:42px;height:42px}}}}
</style>
<section class="heros">
<div class="txt"><h1>Qu’est-ce qui fait gagner une équipe NBA&nbsp;?</h1>
<p>On a analysé {b['nb_matchs']:,} matchs sur {b['nb_saisons']} saisons pour le comprendre. Suis le fil en quatre étapes : les équipes, les joueurs, la prédiction, puis monte ton propre cinq.</p></div>
<div class="photos">
<img src="{photo(tetes.iloc[1]['PLAYER_ID'], True)}" alt="{tetes.iloc[1]['PLAYER_NAME']}" style="height:62%;left:-8%">
<img src="{photo(tetes.iloc[2]['PLAYER_ID'], True)}" alt="{tetes.iloc[2]['PLAYER_NAME']}" style="height:62%;right:-12%">
<img src="{photo(tetes.iloc[0]['PLAYER_ID'], True)}" alt="{tetes.iloc[0]['PLAYER_NAME']}" style="height:84%;left:50%;transform:translateX(-50%)">
</div></section>""".replace(f"{b['nb_matchs']:,}", f"{b['nb_matchs']:,}".replace(",", " ")))

# ------------------------------------------------ Les 4 étapes, avec un vrai résultat dans chacune
tete_ligue = vic["PCT"].idxmax()
sous_paye = js[(js["EXPERIENCE"] >= 4) & js["SALAIRE"].notna()].assign(E=lambda t: t["SALAIRE_ESTIME"] - t["SALAIRE"]).nlargest(1, "E").iloc[0]
p26 = b["prediction"]["2025-26"]
vus = [f'En tête aujourd’hui : les {eq.loc[tete_ligue, "NOM"]}, {vic.loc[tete_ligue, "V"]} victoires.',
       f'{b["groupes"]["k"]} styles de joueurs. La meilleure affaire : {sous_paye["PLAYER_NAME"]}.',
       f'{pct(p26["bonnes_reponses"])} de vainqueurs trouvés la saison dernière.',
       "Cinq joueurs, un budget : combien de victoires ?"]
st.html('<div class="pas">' + "".join(
    f'<a href="{lien(page)}" style="background:{c}"><span class="cond num">{i}</span><span class="cond q">{q}</span><span class="vu">{v}</span></a>'
    for i, ((page, _, q, c), v) in enumerate(zip(ETAPES, vus), 1)) + "</div>")

# ------------------------------------------------ L'équipe suivie
tid = suivie()
if tid is None:
    st.header("Choisis ton équipe")
    st.markdown("Tu retrouveras ici son prochain match et ses joueurs à chaque visite.")
    st.html('<div class="choix">' + "".join(
        f'<a href="?suivi={t}" style="background:{sombre(e["ABREV"])}" title="Suivre les {e["NOM"]}"><img src="{logo(t)}" alt="">{e["ABREV"]}</a>'
        for t, e in eq.sort_values("NOM").iterrows()) + "</div>")
else:
    e, v = eq.loc[tid], vic.loc[tid]
    st.header("Ton équipe")
    r = resultats(tid).tail(5).iloc[::-1]
    serie = "".join(f'<i class="{"v" if x > 0 else ""}">{"V" if x > 0 else "D"}</i>' for x in r["ECART"])
    st.html(f"""<a class="bandeau" href="{lien('equipe', id=tid)}" style="{fond_equipe(e['ABREV'])}"><img src="{logo(tid)}" alt="" style="width:120px;height:120px">
<div><div class="cond titre">{e['NOM']}</div><div class="chiffres"><div><b>{v['V']} – {v['D']}</b><span>victoires – défaites</span></div>
<div><b>{v['RANG']}{'er' if v['RANG'] == 1 else 'e'}</b><span>conférence {'Est' if e['CONFERENCE'] == 'East' else 'Ouest'}</span></div>
<div><b><span class="serie" style="justify-content:flex-start;height:2.1rem;align-items:center">{serie}</span></b><span>5 derniers matchs</span></div></div></div></a>""")
    g, d = st.columns([1, 1.55], gap="medium")
    with g:
        pro = prochains(tid, 1)
        st.subheader("Prochain match")
        if pro.empty:
            st.write("Aucun match programmé.")
        else:
            st.html(carte_match(pro.iloc[0], avec_date=True))
            st.caption("Les pourcentages sont la probabilité de victoire donnée par notre modèle.")
        if st.button("Changer d'équipe", icon=":material/swap_horiz:"):
            suivre(None)
            st.rerun()
    with d:
        st.subheader("Ses joueurs phares")
        eff = js[(js["TEAM_ID"] == tid) & js["PTS_MATCH"].notna()]
        st.html('<div class="grille stars" style="grid-template-columns:repeat(auto-fit,minmax(170px,1fr))">'
                + "".join(carte_star(j) for _, j in eff.nlargest(3, "PTS_MATCH").iterrows()) + "</div>")
