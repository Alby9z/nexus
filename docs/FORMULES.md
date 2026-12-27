# Formules et vérifications

Code dans `backend/quant/`, tests dans `backend/test_quant.py`.

| Domaine | Calcul | Vérifié contre |
|---|---|---|
| Statistiques | Moyennes, variance, asymétrie, kurtosis, Jarque-Bera, intervalle de Student, bootstrap circulaire par blocs | Valeurs analytiques |
| Séries temporelles | ADF (constante, retard AIC), Ljung-Box, cointégration Engle-Granger, régression multiple | statsmodels |
| Volatilité | EWMA 0,94, GARCH(1,1) par maximum de vraisemblance | arch (GARCH) |
| Volatilité | Parkinson, Garman-Klass | Non comparés à une référence |
| Options | Black-Scholes-Merton, cinq grecques, volatilité implicite | Hull, QuantLib, différences finies |
| Obligations | Prix, rendement, durations, convexité, DV01 | Différences finies |
| Valeur temps | Valeurs actuelle et future, TRI, change à terme | Valeurs analytiques (change à terme non testé) |
| Risque | VaR historique, normale et Cornish-Fisher, Expected Shortfall, repli, Sharpe, Sortino, Calmar, Omega, Kelly, risque de ruine, Monte-Carlo | Valeurs analytiques et loi normale simulée. Sortino et Calmar non testés |
| Portefeuille | Variance minimale, Sharpe maximal, parité des risques, contributions, frontière, CAPM | Solutions fermées, scikit-learn (Ledoit-Wolf). CAPM non testé |

## Conventions

- Rendements simples pour la performance et la VaR, logarithmiques pour la volatilité.
- Annualisation selon le nombre de bougies réellement observées par an, pas 252 par défaut.
- VaR, ES et repli sont des pertes positives. Vega et rho pour 1,00 ; l'interface affiche 1 point.
- Un TRI à plusieurs changements de signe est refusé, car il n'est pas unique.

## Backtest événementiel

Signal à la clôture, entrée à l'ouverture suivante. Les bougies sont en Bid : un achat paie le spread à l'entrée, une vente à la sortie. Si le stop et l'objectif sont touchés dans la même bougie, le stop est retenu. Un gap au-delà du stop est exécuté à l'ouverture. Découpage 70/30 avec exclusion des trades à cheval. Test de Student unilatéral à partir de 20 trades, corrigé par Holm pour huit stratégies. Les swaps ne sont pas modélisés.
