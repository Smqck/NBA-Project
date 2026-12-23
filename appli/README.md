# Application NBA

## Lancer l'application
Depuis le dossier du projet :

    ~/.venvs/nba-app/bin/streamlit run appli/app.py

L'environnement Python est rangé hors de Documents, car iCloud retire du disque les fichiers
du `.venv` du projet et rend Python très lent. Pour le créer sur un autre ordinateur :

    python3 -m venv ~/.venvs/nba-app
    ~/.venvs/nba-app/bin/pip install -r appli/requirements-donnees.txt

## Mettre les données à jour

    ~/.venvs/nba-app/bin/python appli/telecharger_donnees.py
    ~/.venvs/nba-app/bin/python appli/preparer_donnees.py

Il faut aussi les tables nettoyées de `donnees/propre/` (créées par `nettoyage.py`).

Pour que la version en ligne change aussi, il faut ensuite commiter et pousser `donnees/appli/`.

## Mise en ligne (Streamlit Community Cloud)
Réglages : dépôt `Smqck/NBA-Project`, branche `main`, fichier `appli/app.py`, Python 3.13.
Le site installe `appli/requirements.txt` et lit le style dans `.streamlit/config.toml`.
Il se met à jour tout seul à chaque push.

## Les fichiers
- `telecharger_donnees.py` : récupère les saisons récentes, les effectifs et les salaires dans `donnees/recent/`.
- `preparer_donnees.py` : fait tous les calculs (prédiction, groupes, salaires, niveau d'un cinq) et écrit de petits fichiers dans `donnees/appli/`.
- `app.py` : point d'entrée et menu. `commun.py` : lecture des données, style, blocs partagés.
- `vues/` : une page par fichier. Les pages affichent, elles n'entraînent aucun modèle.
