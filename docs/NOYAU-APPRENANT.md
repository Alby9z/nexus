# Noyau apprenant (V4.2, M15)

**Avant** : aucun modèle n'apprenait. XGBoost était réentraîné puis jeté à chaque cycle, sur une cible sans usage. Les poids proposés n'étaient jamais appliqués. Qwen3, FinBERT et BGE-M3 sont figés.

**Maintenant**
1. Lecture de 21 instruments en M15 (jusqu'à 50 000 bougies chacun) et de 23 séries officielles.
2. Quatre modèles (linéaire ou arbres, avec ou sans macro) et un témoin sans modèle estiment la probabilité de hausse à 16 bougies M15, soit 4 h.
3. Chaque prédiction est inscrite avant le résultat, jamais modifiée, puis vérifiée.
4. Réentraînement environ une fois par jour. Les modèles qui se trompent perdent du poids.
5. « Avantage prouvé » exige une borne basse à 99 % positive, sur des jours jamais vus à l'entraînement.

**Faux avantage écarté le 27/12/2026**
Le premier entraînement réel annonçait un avantage prouvé (bonne direction 51,9 %, témoin 51,1 %). Il venait du changement de jour, de 22 h à 2 h heure du courtier : le spread s'élargit, le Bid plonge puis remonte. Hors de cette plage, rien n'était prouvé. Ces heures sont maintenant exclues, et la preuve exige aussi un gain net de spread positif par signal.

**Limites**
- Il ajuste ses paramètres, il ne réécrit pas son code source. C'est volontaire : un programme financier qui se modifie seul n'est plus vérifiable.
- Il n'influence ni les stratégies, ni le Risk Master, ni aucun ordre.
- Le contrôle est refait chaque jour : une preuve isolée peut être un hasard. Le journal en direct sert de confirmation.
- Les rendements à 16 bougies se chevauchent et les instruments sont liés : le test regroupe donc par jour.
- FRED peut réviser ses séries. La première valeur lue est conservée, mais l'historique initial est déjà révisé.

Sources : FRED (6 séries), BCE (3), CFTC (13), Alternative.me (1). Délais de publication dans `data_sources.py`. Banque d'Angleterre et Banque du Japon alimentent FinBERT.
Fichiers : `learner_core.py` (calcul), `learner.py` (pilote), `data_sources.py`. Tests : `.research-venv\Scripts\python backend\test_learner.py`.
