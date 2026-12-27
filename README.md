# Quantum Nexus V2.6 – Senior Desk
Démarrer sur Windows avec start.ps1 (Python local, MetaTrader 5 et les dépendances existantes). URL: http://127.0.0.1:8771/
- Quatre graphiques MT5 en lecture seule : BTC/USD, EUR/USD, XAU/USD, GBP/USD, tous modifiables. Rafraîchissement par interrogation HTTP, pas de WebSocket.
- Radar de cotations et variations historiques sur 24 bougies closes. Les ticks anciens et les horloges décalées sont explicitement signalés.
- Compte et positions récupérés depuis MT5. Les deux planchers FTMO sont à saisir depuis le tableau du compte, dans sa devise. Aucun calcul automatique de conformité à un programme FTMO, aucun ordre.
- Trois calculatrices : position, pip/tick et marge, basées sur order_calc_profit / order_calc_margin, volume borné et arrondi vers le bas. Estimations hors glissement et frais non saisis.
- Agenda du jour (Europe/Paris) filtré par devises : BLS et BEA (calendriers USD), FED et BCE (publications récentes). Couverture partielle, état des sources visible ; pas de prévision ou d'impact inventé. 
- Les animations des trois noyaux ne prouvent pas le fonctionnement d'un agent. Les stratégies restent expérimentales, le live reste verrouillé.
- Ancienne configuration sauvegardée dans backups/senior-20261226-111241 ; pas de modification de JARVIS.

## V2.7 – Recherche visuelle
- Navigation : Organiser le menu, glisser-déposer ou sélectionner puis choisir une case. Flèches clavier en mode édition. Positions mémorisées localement.
- 8 stratégies : graphiques des 60 derniers points issus de bougies MT5 terminées ; règles et signaux expérimentaux.
- Backtest : 500/1000/2000 bougies, 300 d’amorçage, calcul causal, entrée ouverture suivante / sortie clôture suivante, coût forfaitaire aller-retour (spread, commission, glissement), capital indexé à 100. Bloc final 30 % distinct ; aucun ordre, aucun SL/TP, aucune validation FTMO.
- Horodatage MT5 brut, fuseau serveur non vérifié. SMC/ICT prototypes et ATR non directionnel.

## Calculateur EUR
Interface unique : instrument, perte maximale EUR, entrée, stop loss. La direction est déduite du stop. Calcul MT5 en devise réelle du compte avec conversion par dernière cotation EUR (signalée si ancienne), volume arrondi au pas courtier. Estimation hors frais et glissement ; aucun ordre. Les anciens endpoints restent disponibles pour compatibilité.

## V2.8 – Cycle senior unifié
- Un seul orchestrateur local, H1, BTCUSD/EURUSD/XAUUSD/GBPUSD, 500 bougies précédentes MT5 (phase clôturée par position historique; horloge serveur brute). Le cycle démarre toutes les 180 s si le précédent est terminé, sans chevauchement. Un arrêt PC/serveur interrompt le travail. Les calculs de backtest et Qwen sont réutilisés si les entrées sont identiques.
- 8 règles évaluées par marché et backtest chronologique, frais hypothétiques de 4 points de base ; les votes et taux historiques ne sont pas des probabilités.
- FinBERT: titres FED/BCE des dernières 72 h, sentiment du texte, calendrier du jour Europe/Paris (BLS/BEA/FED/BCE existants), couverture GBP manquante. Les annonces sont des données, jamais des instructions au modèle ; seul un résumé numérique est envoyé à Qwen3.
- Qwen3 local traite les quatre marchés et la synthèse numérique macro, mémoire et contrôle du risque. Résultat JSON validé, descriptif, pas de signal d'exécution. BGE-M3 indexe les données calculées par instrument et bougie, 1024 dimensions, recherche cosinus par instrument, antérieurs distincts du cycle courant. Données persistées dans backend/semantic_memory.sqlite ; cycles/événements dans backend/nexus_cycles.sqlite. Pas de réentraînement du modèle.
- Risk Master: données MT5 réelles, solde/equity/marge/positions et risque résiduel au SL, vérification de fraîcheur des quotes, plafonds saisis et confirmés par jour dans la devise du compte; association à un identifiant opaque du compte. Sans seuils, données fiables ou estimation complète, aucune validation. Ceci n'est pas une certification FTMO; frais/gaps/glissement non couverts. Exécution verrouillée absolument.
- GET /api/nexus (snapshot du cycle); POST /api/nexus/risk (origine locale exacte, confirmation manuelle). Anciens endpoints /api/ollama et /api/financial-agents restent compatibles.
- Les impulsions inter-noyaux sont déclenchées par de vrais événements du cycle. Les orbites et particules restent des animations décoratives. UI: analyse par marché, mémoire, statut des trois noyaux et historique des 24 derniers échanges.
- Tests: python -m unittest discover -s backend -p "test_*.py" ; node test_nexus_ui.mjs (Chromium isolé).
- Sauvegarde pré-intégration sous backups/orchestration-20261226-125459. Aucune modification du projet JARVIS ou envoi d'ordre.

## Mémoire collective et adaptation expérimentale (26/12/2026)
- Chaque cycle produit des messages directionnels, à partir de résultats calculés. Les impulsions individuelles ne se déclenchent qu'après un nouvel échange journalisé.
- SQLite : observations M15 consécutives, erreurs et résultats nets hypothétiques; les répétitions d'une même bougie ne créent pas de nouveaux résultats. Les recherches historiques sont dédupliquées séparément.
- Adaptation : portefeuille expérimental à exposition fractionnée, sélection de stratégies uniquement sur le premier 50 %, validation sur 25 % puis test final sur 25 %. Frais forfaitaires; résultats non prédictifs. Aucun changement de poids opérationnel, aucun ordre, aucun réentraînement de Qwen3.
- Mémoire : compteurs, comparaison apprentissage/validation/test final, journal des pairs. Les résumés numériques sont transmis à Qwen3.

## Matrice des signaux
- Six analyses reliées au cycle M15 réel pour les quatre marchés suivis. La matrice suit la sélection du cockpit et conserve le dernier résultat reçu pendant un cycle suivant ou une panne (indiqué). Les instruments hors cycle et les données absentes sont explicitement signalés. Technique : 7 règles hors tendance et ATR; tendance EMA; calendrier partiel; FinBERT; ratio ATR; statut expérimental Quant. Aucun ordre ni probabilité de trading.
- Tests : node --test test_signal_matrix.mjs et node test_signal_matrix_ui.mjs.

## Transactions dans le cockpit
- Positions et exécutions MT5 des 30 derniers jours (20 dernières lignes, uniquement achats/ventes), actualisation 30 s, lecture seule. La carte est sous les annonces; bouton Transactions retiré. Historique indisponible distinct d'un historique vide.


## V3 — Quantitative Intelligence (26/12/2026)
- Interface originale à trois colonnes; anciens modules, boutons, synchronisation et lecture seule MT5 préservés. Sauvegarde V2 avant modification.
- Surface 3D Three.js: écart-type échantillonnal des rendements log par bougie (%, non annualisé), 6 fenêtres (5,10,20,30,40,60), 44 derniers instants; dernière bougie exclue par prudence. Les intervalles non consécutifs donnent des trous, pas de valeurs inventées. Rotation désactivable et manipulation de la vue.
- Corrélations Pearson: jusqu'à 120 rendements réellement alignés, même timeframe et au moins 20 observations, variance non nulle; N/D sinon. Corrélations descriptives, pas des prévisions.
- Intelligence collective: données du journal M15, compteurs globaux distincts des échanges propres à la paire; BGE-M3 indexé si disponible. Recherche seulement, aucune exécution ni modification automatique des poids. Aucun nouvel accès réseau ou ordre.

- Tests V3 : `node test_v3_ui.mjs` ; tests de regression `node test_chart_sync_ui.mjs` et `node test_signal_matrix_ui.mjs`. La surface WebGL, les 16 cellules, le filtre du radar, la selection synchronisee et la largeur mobile sont verifies.

## V3.1 en développement (27/12/2026, branche v3-dev)
- Lancer `Launch-Nexus-V3.ps1` : cockpit sur http://127.0.0.1:8772/cockpit. L'ancienne interface reste sur http://127.0.0.1:8772/.
- Arrêter la V2 avant une session longue : les deux versions partagent MT5 et Ollama.
- Toujours en lecture seule. Aucun code d'envoi d'ordre, vérifié par un test.
- Audit : `docs/AUDIT-V3.md`. Formules : `docs/FORMULES.md`. Avancement : `docs/ETAT-V3.md`.
- API ajoutées : `/api/health`, `/api/lab/{analytics,pair,portfolio,backtest,calc,health}`.
- Tests : `.research-venv\Scripts\python backend\test_quant.py`, puis `python -m unittest discover -s backend -p "test_*.py"`. Hors Windows : `PYTHONPATH=tests/replay NEXUS_REPLAY_DB=chemin/market.sqlite3`.
- Navigateur : `python test_cockpit_ui.py` (Playwright, serveur lancé).

## V4 (27/12/2026, branche v4)
- L'interface de la V2, sur le moteur corrigé de la V3, avec un module Monte-Carlo et un tableau de corrélations M15 (panier libre de 2 à 10 instruments).
- Double-cliquer sur `Ouvrir-Nexus-V4.cmd` : http://127.0.0.1:8772/. Le cockpit V3 reste accessible sur `/cockpit`.
- Connexions : seules les sources réellement utilisées sont listées. BLS est interrogé toutes les 4 h (quota de 25 requêtes par jour sans clé).
- Test navigateur : `python test_v4_ui.py`.
