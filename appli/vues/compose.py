"""Jeu : composer un cinq sous un budget et voir ce qu'il vaudrait."""
import html

import numpy as np
import pandas as pd
import streamlit as st

from commun import (afficher, bilans, carte_recrue, dessin, equipes, fil, joueurs, lire, logo, millions, nombre, photo,
                    radar, sombre)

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


# Les 5 places sur le terrain : (gauche %, haut %, nom du poste)
PLACES = {"C": (50, 24, "Pivot"), "F1": (18, 38, "Ailier"), "F2": (82, 38, "Ailier"), "G1": (31, 76, "Arrière"), "G2": (69, 76, "Arrière")}


def peut_jouer(p, place):
    """Un joueur noté « G-F » peut tenir un poste d'arrière (G) ou d'ailier (F)."""
    return place[0] in str(js.loc[p, "POSTE"])


def ranger(ids):
    """Attribue une place à chaque joueur : d'abord ceux qui n'ont qu'un poste, puis les polyvalents."""
    places = {}
    for p in sorted(ids, key=lambda x: len(str(js.loc[x, "POSTE"]))):
        libres = [k for k in PLACES if k not in places]
        # Son poste principal (1re lettre), sinon un autre de ses postes, sinon la première place libre
        libres.sort(key=lambda k: (k[0] != str(js.loc[p, "POSTE"])[0], not peut_jouer(p, k)))
        places[libres[0]] = p
    return places


def recruter(p):
    """Ajoute un joueur : ceux déjà sur le terrain gardent leur place."""
    places = dict(st.session_state.places)
    if len(places) < 5 and p not in places.values():
        libres = sorted((k for k in PLACES if k not in places), key=lambda k: (k[0] != str(js.loc[p, "POSTE"])[0], not peut_jouer(p, k)))
        places[libres[0]] = p
        st.session_state.places = places


def recruter_nom():
    if st.session_state.nom is not None:
        recruter(st.session_state.nom)
        st.session_state.nom = None


def retirer(p):
    st.session_state.places = {k: x for k, x in st.session_state.places.items() if x != p}


def lancer_proposition():
    propose = proposer(st.session_state.budget)
    if propose:
        st.session_state.places = dict(zip(["G1", "G2", "F1", "F2", "C"], propose))
    else:
        st.toast("Aucun cinq trouvé avec ce budget. Augmente-le un peu.")


PARQUET = dessin("""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 80" preserveAspectRatio="none" fill="none" stroke="#fff" stroke-opacity=".75" stroke-width=".7">
<path d="M34 0V32H66V0" fill="#a85a2a" fill-opacity=".55"/><path d="M38 32a12 12 0 0 0 24 0"/><path d="M8 0V14C12 58 88 58 92 14V0"/><path d="M36 80a14 14 0 0 1 28 0"/><path d="M44 5H56"/><circle cx="50" cy="7.5" r="2.2"/></svg>""")


def terrain(places):
    """Dessine le terrain avec les joueurs choisis, et un « + » sur les places libres."""
    h = ""
    for k, (x, y, nom) in PLACES.items():
        if k in places:
            j = js.loc[places[k]]
            h += (f'<div class="poste" style="left:{x}%;top:{y}%"><span style="background-color:{sombre(j["ABREV"])};background-image:url({photo(places[k])})"></span>'
                  f'<i>{j["PLAYER_NAME"].split(" ", 1)[-1]}</i></div>')
        else:
            h += f'<div class="poste vide" style="left:{x}%;top:{y}%"><span>+</span>{nom}</div>'
    return f'<div class="terrain" style="background-image:{html.escape(PARQUET)}">{h}</div>'


TRIS = {"Points": ("PTS_MATCH", False), "Bonnes affaires": ("AFFAIRE", False), "Moins chers": ("SALAIRE", True)}


def choisir_poste(place, reste):
    """Fenêtre ouverte par un clic sur un rond : les joueurs qui peuvent tenir ce poste."""
    places = st.session_state.places
    actuel = places.get(place)
    # Remplacer un joueur libère son salaire
    libre = reste * 1e6 + (js.loc[actuel, "SALAIRE"] if actuel else 0)
    if actuel:
        c1, c2 = st.columns([2, 1], vertical_alignment="center")
        c1.markdown(f"Actuellement : **{js.loc[actuel, 'PLAYER_NAME']}** ({millions(js.loc[actuel, 'SALAIRE'])}). Choisis son remplaçant, ou libère la place.")
        if c2.button("Libérer la place", icon=":material/close:", width="stretch", key="liberer"):
            retirer(actuel)
            st.rerun()
    c1, c2 = st.columns([1, 1.3], vertical_alignment="bottom")
    profil = c1.selectbox("Son profil", list(lire("centres.csv")["NOM"]), index=None, placeholder="Tous les profils", key="poste_profil")
    tri = c2.segmented_control("Trier par", list(TRIS), default="Points", required=True, key="poste_tri")
    abordable = st.toggle(f"Dans mon budget ({millions(max(libre, 0))} pour ce poste)", value=True, key="poste_budget")

    t = js[js["POSTE"].str.contains(place[0], na=False) & ~js.index.isin(places.values())]
    t = t.assign(AFFAIRE=t["SALAIRE_ESTIME"] - t["SALAIRE"])
    if profil:
        t = t[t["NOM_GROUPE"] == profil]
    if abordable:
        t = t[t["SALAIRE"] <= libre]
    if t.empty:
        st.info("Aucun joueur ne correspond. Enlève un filtre, ou décoche « Dans mon budget ».")
        return
    t = t.sort_values(TRIS[tri][0], ascending=TRIS[tri][1])
    st.markdown(f"**{len(t)} joueur{'s' if len(t) > 1 else ''} peu{'ven' if len(t) > 1 else ''}t jouer {PLACES[place][2].lower()}**")
    n = st.session_state.get("poste_visibles", 12)
    with st.container(key="marche_poste"):
        for x, j in t.head(n).iterrows():
            with st.container(gap="xsmall"):
                st.html(carte_recrue(j, coin=j["POSTE"]))
                if st.button("Choisir", key=f"poste_{x}", icon=":material/add:", width="stretch"):
                    st.session_state.places = {**places, place: x}
                    st.rerun()
    if len(t) > n:
        st.button("Voir plus de joueurs", key="poste_plus", on_click=lambda: st.session_state.update(poste_visibles=n + 12))


fil(4)
st.title("Compose ton équipe gagnante")
st.markdown("**Clique sur un rond du terrain** pour voir qui peut jouer à ce poste. Recrute cinq joueurs sans dépasser ton budget : l'appli compare ton cinq à celui des 30 équipes NBA et estime son bilan sur une saison.")

if "places" not in st.session_state:
    lire_ids = lambda cle: [int(p) if p.isdigit() and int(p) in js.index else 0 for p in st.query_params.get(cle, "").split("-")]
    if "cinq" in st.query_params:            # une valeur par place, 0 si elle est vide
        recu = {k: p for k, p in zip(PLACES, lire_ids("cinq")) if p}
        st.session_state.places = {k: p for k, p in recu.items() if list(recu.values()).count(p) == 1}
    else:                                    # anciens liens : on range les joueurs selon leur poste
        st.session_state.places = ranger([p for p in dict.fromkeys(lire_ids("j")) if p][:5])
        st.query_params.pop("j", None)
places = st.session_state.places
cinq = [places[k] for k in PLACES if k in places]
st.query_params["cinq"] = "-".join(str(places.get(k, 0)) for k in PLACES)
eq5 = js.loc[cinq]
moy = eq5[VARS].mean().to_numpy()

# ------------------------------------------------ Le terrain et le budget
g, d = st.columns([1.25, 1], gap="large")
with g.container(key="terrain"):
    st.html(terrain(places))
    # Un bouton transparent posé sur chaque rond (positions dans commun.style)
    clic = None
    for k, (_, _, nom) in PLACES.items():
        titre = f"{nom} : remplacer {js.loc[places[k], 'PLAYER_NAME']}" if k in places else f"{nom} : choisir un joueur"
        if st.button(titre, key=f"place_{k}"):
            clic = k
with d:
    budget = st.slider("Budget pour les cinq joueurs (millions de dollars)", 40, 280, 120, 5, key="budget")
    cout = eq5["SALAIRE"].sum() / 1e6
    reste = budget - cout
    st.html(f'<div class="entre"><span>Dépensé : <b>{nombre(cout)} M$</b></span><b>{"Reste " + nombre(reste) + " M$" if reste >= 0 else "Budget dépassé de " + nombre(-reste) + " M$"}</b></div>'
            f'<div class="piste" style="margin-top:6px;height:10px"><i style="width:{min(100, 100 * cout / budget):.1f}%;background:{"#e76624" if reste >= 0 else "#dc3c3d"}"></i></div>')
    c1, c2 = st.columns(2)
    c1.button("Proposer un cinq", type="primary", width="stretch", on_click=lancer_proposition)
    c2.button("Recommencer", width="stretch", on_click=lambda: st.session_state.update(places={}), disabled=not cinq)
    if len(cinq) == 5:
        p = float(estimer(moy))
        rang = int((reels["ESTIME"] > p).sum()) + 1
        v = round(82 * p)
        st.html(f'<div class="carte" style="background:#c23350"><div class="cond" style="font-size:3.6rem;line-height:1">{v} – {82 - v}</div>'
                f'<div>victoires et défaites estimées sur 82 matchs</div>'
                f'<div style="margin-top:10px">{"Meilleur que les 30 cinq actuels" if rang == 1 else f"Il serait {rang}e sur 31 face aux 30 cinq actuels"}, d’après le même calcul.</div></div>')
        if reste < 0:
            st.warning("Ton cinq dépasse le budget : le résultat ne compte pas !")
    else:
        manque = 5 - len(cinq)
        st.info(f"Encore {manque} joueur{'s' if manque > 1 else ''} à recruter pour voir ton bilan.")
    if cinq:
        st.markdown("**Retirer un joueur**")
        with st.container(horizontal=True, gap="small"):
            for x in cinq:
                st.button(js.loc[x, "PLAYER_NAME"].split(" ", 1)[-1], key=f"retirer_{x}", icon=":material/close:", on_click=retirer, args=(x,))

if clic:
    st.session_state.poste_visibles = 12
    st.dialog(f"Choisis ton {PLACES[clic][2].lower()}", width="large")(choisir_poste)(clic, reste)

# ------------------------------------------------ Résultat
if len(cinq) == 5:
    g, d = st.columns(2, gap="large")
    with g:
        st.subheader("Forces et faiblesses")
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
        afficher(radar([("Ton cinq", centiles)], [NOMS[c] for c in VARS]), fige=True)
        st.caption("Part des 30 cinq actuels que ton équipe dépasse. 100 : meilleure que tous.")
    hors = ((moy > np.array(mod["maxima"])) | (moy < np.array(mod["minima"]))).sum()
    note = f"L'estimation se trompe en moyenne d'environ {round(82 * mod['erreur_type'])} victoires, même pour de vraies équipes. Elle ne voit ni le banc, ni l'entente entre les joueurs."
    if hors >= 2:
        note += " Ton cinq sort de ce qu'on observe dans les vraies équipes : prends le résultat comme un jeu."
    st.caption(note)

# ------------------------------------------------ Le marché : recherche par équipe et par profil
st.header("Ou cherche dans toute la ligue")
eq = equipes()
profil = st.pills("Son profil", list(lire("centres.csv")["NOM"]), key="filtre_profil")
if profil:
    st.caption(lire("centres.csv").set_index("NOM").loc[profil, "DESCRIPTION"])
equipe = st.pills("Son équipe", eq.sort_values("ABREV").index.tolist(), key="filtre_equipe",
                  format_func=lambda t: f'![{eq.loc[t, "NOM"]}]({logo(t)}) {eq.loc[t, "ABREV"]}')
c1, c2, c3 = st.columns([1.2, 1.4, 1], gap="medium", vertical_alignment="bottom")
c1.selectbox("Ou ajoute-le par son nom", [p for p in js.index if p not in cinq], index=None, key="nom", on_change=recruter_nom, placeholder="Tape un nom",
             format_func=lambda p: f'{js.loc[p, "PLAYER_NAME"]} ({millions(js.loc[p, "SALAIRE"])})', disabled=len(cinq) == 5)
tri = c2.segmented_control("Trier par", list(TRIS), default="Points", required=True)
abordable = c3.toggle("Dans mon budget", value=True)

t = js[~js.index.isin(cinq)].assign(AFFAIRE=js["SALAIRE_ESTIME"] - js["SALAIRE"])
if profil:
    t = t[t["NOM_GROUPE"] == profil]
if equipe:
    t = t[t["TEAM_ID"] == equipe]
if abordable and len(cinq) < 5:
    t = t[t["SALAIRE"] <= reste * 1e6]
t = t.sort_values(TRIS[tri][0], ascending=TRIS[tri][1])

# On repart de 12 joueurs dès que la recherche change
recherche = (profil, equipe, tri, abordable)
if st.session_state.get("recherche") != recherche:
    st.session_state.recherche, st.session_state.visibles = recherche, 12
if t.empty:
    st.info("Aucun joueur ne correspond. Enlève un filtre, ou décoche « Dans mon budget ».")
else:
    st.markdown(f"**{len(t)} joueur{'s' if len(t) > 1 else ''}**" + (". Ton cinq est complet : retire quelqu'un pour changer." if len(cinq) == 5 else ""))
    with st.container(key="marche"):
        for x, j in t.head(st.session_state.visibles).iterrows():
            with st.container(gap="xsmall"):
                st.html(carte_recrue(j, coin=str(j["POSTE"]) if pd.notna(j["POSTE"]) else ""))
                st.button("Recruter", key=f"recruter_{x}", icon=":material/add:", width="stretch", on_click=recruter, args=(x,), disabled=len(cinq) == 5)
    if len(t) > st.session_state.visibles:
        st.button("Voir plus de joueurs", on_click=lambda: st.session_state.update(visibles=st.session_state.visibles + 12))
    st.caption("En haut à droite, le poste : G pour arrière, F pour ailier, C pour pivot. « Bonnes affaires » : valeur estimée la plus au-dessus du salaire.")
