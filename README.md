# R-servation

Application Django de découverte de lieux et de réservation de créneaux, avec un
moteur de recommandations hybride.

## Recommandations

L’application `recommendations` combine :

- les notes des avis et les réservations confirmées dans une matrice creuse ;
- la popularité bayésienne, le profil de contenu TF-IDF et la similarité cosinus ;
- le filtrage collaboratif item-item kNN et TruncatedSVD ;
- la distance de Haversine lorsque la position est disponible.

Les nouveaux utilisateurs reçoivent des recommandations basées sur le contenu et
la popularité. Les résultats sont ensuite limités aux lieux ayant au moins un
créneau libre dans les sept prochains jours. Les raisons sont renvoyées avec les
résultats pour être affichées dans l’interface.

## Installation et jeu de démonstration

Depuis la racine du dépôt :

```powershell
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py seed_recommendation_data
```

Le seed utilise une graine fixe et génère environ 200 utilisateurs, 60 lieux
autour du Grand Tunis, des préférences latentes, des avis et des réservations.
Chaque utilisateur reçoit entre 3 et 25 interactions. Pour supprimer puis
recréer uniquement les données synthétiques :

```powershell
python manage.py seed_recommendation_data --reset
```

Entraîner le moteur et sauvegarder l’artefact local :

```powershell
python manage.py train_recommender
```

L’artefact est écrit dans `recommendations/artifacts/` et exclu de Git. Le moteur
le charge paresseusement et le garde en cache ; en son absence, l’API retombe sur
la popularité (et la proximité lorsque des coordonnées sont fournies).

## API et interface

- `GET /recommendations/api/?lat=36.8&lng=10.2&k=10` : recommandations
  personnalisées ; les paramètres GPS sont facultatifs mais doivent être fournis
  ensemble.
- `GET /recommendations/api/similar/<place_id>/?k=4` : lieux similaires.
- `POST /recommendations/api/click/` : enregistre un clic avec `place_id` et
  `position` dans un corps JSON. La protection CSRF Django reste active.

La page de découverte affiche « Recommandé pour vous » ; la fiche d’un lieu
affiche « Lieux similaires ». Les impressions et clics sont consultables dans
l’administration Django, qui présente le taux de clic (CTR).

## Évaluation reproductible

Après avoir généré les données et entraîné le moteur :

```powershell
python manage.py evaluate_recommender --k 10
```

Le découpage temporel réserve la dernière interaction des utilisateurs ayant au
moins deux événements. La commande compare popularité, contenu, filtrage
collaboratif et hybride avec Precision@K, Recall@K, NDCG@K, MAP@K, couverture du
catalogue et diversité, ainsi que RMSE/MAE pour les prédictions SVD. Les métriques
sont ventilées par niveau d’activité (`0-2`, `3-10`, `>10`). Une recherche sur
une grille de poids exporte également les meilleurs compromis.

Les fichiers `evaluation_metrics.csv`, `evaluation_metrics.md`,
`evaluation_metrics.png` et `weight_search.csv` sont créés dans
`recommendations/reports/`.

## Tests

```powershell
python manage.py test recommendations places
```
