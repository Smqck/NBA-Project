"""Étape 2 : les meilleurs joueurs du moment, et leur salaire face à leur niveau."""
import plotly.graph_objects as go
import streamlit as st

from commun import ORANGE, afficher, barres_joueurs, carte_star, chercher, fil, joueurs, millions, mise_en_forme, suite

js = joueurs().set_index("PLAYER_ID", drop=False)
fil(2)
st.title("Qui sont-ils, et que valent-ils ?")
chercher("Aller à un joueur", js.index, lambda p: f'{js.loc[p, "PLAYER_NAME"]} ({js.loc[p, "ABREV"]})', "Tape le nom d'un joueur", "vues/joueur.py")
st.markdown("Les joueurs qui portent la ligue cette saison. Clique sur l'un d'eux, ou cherche un nom.")
ok = js[js["MIN"] >= 200]
st.html('<div class="grille stars">' + "".join(carte_star(j) for _, j in ok.nlargest(4, "PTS_MATCH").iterrows()) + "</div>")
for col, (titre, c, u) in zip(st.columns(3, gap="medium"), [("Rebonds", "REB_MATCH", "reb"), ("Passes", "AST_MATCH", "pas"), ("Contres", "BLK_MATCH", "ctr")]):
    with col:
        st.subheader(titre)
        st.html(barres_joueurs(ok.nlargest(5, c), c, u))

st.header("Leur salaire colle-t-il à leur niveau ?")
st.markdown("Chaque point est un joueur. Au-dessus de la ligne, il produit plus que ce que son salaire laisse attendre.")
t = ok.dropna(subset=["SALAIRE", "SALAIRE_ESTIME"])
x, y = t["SALAIRE"] / 1e6, t["SALAIRE_ESTIME"] / 1e6
fig = go.Figure(go.Scatter(x=[0, 63], y=[0, 63], mode="lines", line=dict(color="#7b8292", width=2), hoverinfo="skip"))
fig.add_trace(go.Scatter(x=x, y=y, mode="markers", marker=dict(size=10, color=ORANGE, opacity=.75, line=dict(color="#111318", width=1.5)),
                         customdata=[f"{n} ({a})<br>Salaire : {millions(s)}<br>Valeur estimée : {millions(v)}" for n, a, s, v in
                                     zip(t["PLAYER_NAME"], t["ABREV"], t["SALAIRE"], t["SALAIRE_ESTIME"])], hovertemplate="%{customdata}<extra></extra>"))
# On nomme seulement les écarts les plus forts
ecart = (y - x).sort_values()
for p in list(ecart.index[:3]) + list(ecart.index[-3:]):
    fig.add_annotation(x=x[p], y=y[p], text=t.loc[p, "PLAYER_NAME"], showarrow=False, yshift=15, font=dict(size=13))
mise_en_forme(fig, 460, "Valeur estimée (M$)")
fig.update_xaxes(title="Salaire réel (M$)", range=[-3, 68])
afficher(fig)
st.caption("Beaucoup de joueurs très « sous-payés » sont en début de carrière : un barème limite leur salaire.")
suite(2, "Des équipes, des joueurs : est-ce assez pour deviner le résultat d'un match ?")
