# Audit du 27/12/2026 (commit 9c62ebe)

Code local et GitHub identiques. 48 fichiers suivis, environ 3 400 lignes. Aucun secret trouvé dans l'historique Git.

## Défauts corrigés sur la branche v3-dev

| Gravité | Constat | Preuve | Correction |
|---|---|---|---|
| Critique | L'heure MT5 (UTC+2 en hiver) était lue comme de l'UTC. Avec un marché ouvert, chaque tick semblait venir de 2 h dans le futur : le Risk Master ne pouvait jamais valider et le risque des positions n'était jamais chiffré. | Bougie BTCUSD M1 en avance de 7 145 s sur l'horloge du PC | `server_clock.py` : décalage mesuré sur des ticks réels, avec changement d'heure |
| Critique | Lecture de n'importe quel fichier du projet, dont `.env.txt`, par `/node_modules/three/build/..%2f..%2f..%2f` | Reproduit avec un faux secret | `http_guard.py` : liste blanche après décodage, contrôle de l'hôte |
| Majeur | Kill zones ICT décalées de 2 h | Même cause | Conversion UTC avant calcul |
| Majeur | Backtest historique : position fermée et frais payés à chaque bougie | `backtest_engine.simulate` | `event_backtest.py`, ancien moteur conservé pour comparaison |
| Majeur | Mémoire collective : 17 696 messages pour 4 observations, marché fermé | Base du PC | Un état identique n'est plus journalisé |
| Majeur | Archive des cycles : 33 Mo en 20 h | Base du PC | Un cycle inchangé n'est plus archivé |
| Moyen | GER40 classé Forex : spread « 469 pips » pour 4,69 points | API en direct | `units.py` : devise de base et de profit doivent différer |
| Mineur | Traces d'erreur à chaque onglet fermé, journaux remplis de requêtes réussies | `transactions-error.log` | Déconnexions gérées, seules les erreurs sont journalisées |

## Points relevés, non corrigés

- `financial_agents.py` et `ollama_reader.py` ne sont plus appelés par le serveur. Conservés.
- BLS, BEA, FED et BCE couvrent USD et EUR. GBP et JPY n'ont aucune source.
- Le backtest Backtrader de `quant_worker.py` rejoue une valeur liquidative, pas des ordres.
- MT5 est ouvert et fermé à chaque requête. Fonctionne, mais limite la cadence.
- Les 500 bougies M15 du cycle couvrent environ une semaine : trop court pour conclure sur une stratégie.
