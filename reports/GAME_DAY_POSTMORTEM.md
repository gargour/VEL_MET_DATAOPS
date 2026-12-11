# Game Day — post-mortem contrôlé

Date de vérification : 2026-12-11. Environnement : stack locale Docker Compose / Prefect. Aucun incident n'a été déclenché sur une API externe et le test de panne n'a pas écrit dans DuckDB.

## Résultat

**PASS —** Prefect a exercé les retries d'une panne transitoire et la terminaison d'une panne persistante; une exécution de réparation a réussi. Le flow quotidien a ensuite terminé, dbt a passé 36/36, et les Marts ont conservé 1 484 733 trajets distincts sans doublon.

**PARTIAL —** aucun webhook Discord/Slack n'est configuré dans le conteneur worker; le hook a donc retourné sans envoyer de message. Le signal Prometheus a été observé, mais l'horodatage précis de son injection précédente n'est pas corrélé à un run unique; la latence de détection ne peut pas être calculée.

## Chronologie et preuves Prefect

L'API Prefect a retourné les runs ci-dessous. Les durées sont calculées à partir des timestamps d'exécution enregistrés.

| Étape | Flow / run ID | Résultat observé |
|---|---|---|
| Source simulée indisponible, puis reprise | `mission5-game-day-transient-recovery` / `b891f46d-2a28-43e3-bae1-0639e57bc1a2` | Task `simulated-transient-source` : `run_count=3`, état final Completed; 2026-12-10 21:03:24.430–21:03:26.438 UTC (≈2,01 s). |
| Panne persistante contrôlée | `mission5-game-day-failure-control` / `cae7740f-850d-4356-a0fb-99da4dbca57f` | Task `simulated-source-unavailable` : `run_count=2`, état final Failed; le flow a terminé Failed à 21:03:29.553 UTC (≈2,08 s depuis le démarrage du flow). |
| Réparation simulée | `mission5-game-day-repair` / `c1c70f2c-2de7-46e7-9f50-416a6ace3f5c` | Flow Completed à 21:03:29.674 UTC; contrôle sain retourné. |
| Reprise réelle du workflow courant | `vel_met_data_current` / exécution du 2026-12-11 14:57:46–14:58:19 UTC | `validate_configuration`, ingestion, dbt build et publication des métriques ont terminé; flow Completed. |

Le temps de réparation du contrôle simulé est inférieur à une seconde d'après les timestamps du flow de réparation. Cette mesure ne comprend pas de restauration de source externe, puisqu'aucune panne réelle n'a été provoquée.

## Surveillance et état final

- Cible Prometheus `dataops` : `UP`.
- `DataOpsPipelineFailure` : état `firing`, actif depuis `2026-12-10T21:35:19Z`; expression `increase(dataops_pipeline_failures_total[1d]) > 0`.
- Compteur courant `dataops_pipeline_failures_total` : 0. L'alerte demeure active pendant la fenêtre glissante de 24 heures après le signal de test; son état firing n'indique pas une panne actuelle du flow.
- Fraîcheur GBFS/Open-Meteo, métriques d'ingestion et qualité dbt disponibles; `dataops_quality_test_failures=0`.
- Dernier build dbt réel : 36/36 PASS, aucun full-refresh.
- Trips Raw/Staging/Intermediate/Marts : 1 484 733 lignes et IDs distincts dans chaque couche, zéro doublon, parité Raw/Mart exacte.
- ERA5 historique : 2 903 timestamps distincts, zéro NULL pour température, précipitation et weather code; le 10 mars 2024 comporte 23 heures locales.
- Aucun webhook n'est défini dans le conteneur worker; aucune URL ni notification externe n'a été utilisée.

## Actions de suivi

1. Configurer un webhook uniquement si le propriétaire de l'espace de notification l'autorise, puis vérifier sa livraison sans journaliser sa valeur.
2. Laisser expirer la fenêtre de 24 h de `DataOpsPipelineFailure` et confirmer le retour automatique à `inactive`.
3. Conserver l'usage d'un seul writer DuckDB; le Game Day n'a pas écrit dans la base.
4. Répéter le contrôle de notification et de détection dans un environnement de démonstration isolé si une latence MTTD précise est exigée.
