"""Jeu : composer un cinq sous un budget et voir ce qu'il vaudrait."""
import numpy as np
import pandas as pd
import streamlit as st

from commun import afficher, bilans, carte_joueur, joueurs, lire, millions, nombre, pct, radar

mod = bilans()["cinq"]
VARS, COEF = mod["variables"], np.array(mod["coefficients"])
MOY, ECART = np.array(mod["moyennes"]), np.array(mod["ecarts"])
reels = lire("cinq_reels.csv")
NOMS = {"PTS_36": "Points", "AST_36": "Passes", "REB_36": "Rebonds", "STL_36": "Interceptions",
        "BLK_36": "Contres", "TO_36": "Soin du ballon", "TS": "Réussite au tir"}

js = joueurs()
js = js[(js["MIN"] >= 200) & js["SALAIRE"].notna()].dropna(subset=VARS).set_index("PLAYER_ID", drop=False)
js = js.sort_values("PTS_MATCH", ascending=False)


def estimer(moyennes):
    """% de victoires estimé à partir des stats moyennes des 5 joueurs (régression linéaire)."""
    return np.clip(mod["constante"] + ((moyennes - MOY) / ECART) @ COEF, .05, .95)


def proposer(budget):
    """Tire 20 000 cinq au hasard (2 arrières, 2 ailiers, 1 pivot) et garde le meilleur sous le budget."""
    alea = np.random.default_rng()
    postes = [js.index[js["POSTE"].str.startswith(p)].to_numpy() for p in "GFC"]
    tirage = np.column_stack([alea.choice(postes[k], 20000) for k in (0, 0, 1, 1, 2)])
    valide = (tirage[:, 0] != tirage[:, 1]) & (tirage[:, 2] != tirage[:, 3])
    pos = js.index.get_indexer(tirage.ravel()).reshape(tirage.shape)
    valide &= js["SALAIRE"].to_numpy()[pos].sum(axis=1) <= budget * 1e6
    if not valide.any():
        return None
    # Sans le plafond de 95 % : sinon beaucoup de cinq seraient à égalité
    score = ((js[VARS].to_numpy()[pos].mean(axis=1) - MOY) / ECART) @ COEF
    return [int(p) for p in tirage[np.where(valide, score, -np.inf).argmax()]]


st.title("Compose ton équipe")
st.markdown("Choisis cinq joueurs sans dépasser ton budget. L'appli compare ton cinq à celui des 30 équipes NBA et estime son bilan sur une saison.")

if "cinq" not in st.session_state:
    recu = [int(p) for p in st.query_params.get("j", "").split("-") if p.isdigit() and int(p) in js.index]
    st.session_state.cinq = list(dict.fromkeys(recu))[:5]

c1, c2, c3 = st.columns([2, 1, 1], vertical_alignment="bottom", gap="medium")
budget = c1.slider("Budget pour les cinq joueurs (millions de dollars)", 40, 280, 120, 5)
if c2.button("Proposer un cinq", type="primary", width="stretch"):
    propose = proposer(budget)
    if propose:
        st.session_state.cinq = propose
    else:
        st.toast("Aucun cinq trouvé avec ce budget. Augmente-le un peu.")
if c3.button("Recommencer", width="stretch"):
    st.session_state.cinq = []

cinq = st.multiselect("Tes joueurs", js.index, key="cinq", max_selections=5, placeholder="Tape un nom",
                      format_func=lambda p: f'{js.loc[p, "PLAYER_NAME"]} ({js.loc[p, "POSTE"]}, {millions(js.loc[p, "SALAIRE"])})')
st.query_params["j"] = "-".join(map(str, cinq))
eq5 = js.loc[cinq]
cout = eq5["SALAIRE"].sum() / 1e6

part = min(100, 100 * cout / budget)
reste = budget - cout
st.html(f'<div class="entre"><span>Dépensé : <b>{nombre(cout)} M$</b></span><b>{"Reste " + nombre(reste) + " M$" if reste >= 0 else "Budget dépassé de " + nombre(-reste) + " M$"}</b></div>'
        f'<div class="piste" style="margin-top:6px;height:10px"><i style="width:{part:.1f}%;background:{"#e76624" if reste >= 0 else "#dc3c3d"}"></i></div>')

if len(cinq):
    st.html('<div class="grille">' + "".join(
        carte_joueur(j, f'{j["NOM_GROUPE"]}, {millions(j["SALAIRE"])}') for _, j in eq5.iterrows()) + "</div>")
if len(cinq) < 5:
    manque = 5 - len(cinq)
    st.info(f"Encore {manque} joueur{'s' if manque > 1 else ''} à choisir pour voir le résultat. En panne d'idées ? Clique sur « Proposer un cinq ».")
    st.stop()

# ------------------------------------------------ Résultat
moy = eq5[VARS].mean().to_numpy()
p = float(estimer(moy))
rang = int((reels["ESTIME"] > p).sum()) + 1
g, d = st.columns(2, gap="large")
with g:
    st.subheader("Ce que vaut ton cinq")
    v = round(82 * p)
    st.html(f'<div class="carte"><div style="font-size:3rem;font-weight:700;line-height:1">{v} – {82 - v}</div>'
            f'<div class="gris">bilan estimé sur 82 matchs</div>'
            f'<div style="margin-top:12px">{"Meilleur que les 30 cinq actuels" if rang == 1 else f"Il serait {rang}e sur 31 face aux 30 cinq actuels"}, d’après le même calcul.</div></div>')
    if reste < 0:
        st.warning("Ton cinq dépasse le budget : le résultat ne compte pas !")
    z = pd.Series((moy - MOY) / ECART * np.where(np.array(VARS) == "TO_36", -1, 1), index=[NOMS[c] for c in VARS])
    forts, faibles = z[z > 1].sort_values(ascending=False).index[:3], z[z < -.5].sort_values().index[:3]
    if len(forts):
        st.markdown("**Points forts :** " + ", ".join(forts).lower() + ".")
    st.markdown("**À renforcer :** " + ", ".join(faibles).lower() + "." if len(faibles) else "**Aucun point faible net** par rapport aux autres équipes.")
    interieurs = {"Intérieurs polyvalents", "Protecteurs de cercle", "Finisseurs près du panier"}
    createurs = {"Créateurs stars", "Meneurs passeurs"}
    profils = set(eq5["NOM_GROUPE"])
    if not profils & interieurs:
        st.markdown("Il te manque un **intérieur** pour prendre les rebonds et défendre le panier.")
    if not profils & createurs:
        st.markdown("Il te manque un **créateur** pour faire jouer les autres.")
    if (eq5["NOM_GROUPE"] == "Créateurs stars").sum() >= 3:
        st.markdown("Au moins trois **créateurs stars** : dans la vraie vie, ils devraient se partager un seul ballon.")
with d:
    st.subheader("Équilibre")
    # Part des 30 cinq actuels que ton équipe dépasse sur chaque stat (moins de pertes de balle = mieux)
    centiles = [100 * ((reels[c] > m) if c == "TO_36" else (reels[c] < m)).mean() for c, m in zip(VARS, moy)]
    afficher(radar([("Ton cinq", centiles)], [NOMS[c] for c in VARS]))
    st.caption("Part des 30 cinq actuels que ton équipe dépasse. 100 : meilleure que tous.")
hors = ((moy > np.array(mod["maxima"])) | (moy < np.array(mod["minima"]))).sum()
note = f"L'estimation se trompe en moyenne d'environ {round(82 * mod['erreur_type'])} victoires, même pour de vraies équipes. Elle ne voit ni le banc, ni l'entente entre les joueurs."
if hors >= 2:
    note += " Ton cinq sort de ce qu'on observe dans les vraies équipes : prends le résultat comme un jeu."
st.caption(note)
