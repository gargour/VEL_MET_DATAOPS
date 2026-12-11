# Mission 5 — rapport d’acceptation finale

Date : 2026-12-11. Branche conservée : `feat/dataops-completion` (un commit local en avance sur `origin/main`, aucun nouveau commit créé). Les changements antérieurs du worktree ont été préservés. Aucun push, merge, tag ou release n’a été effectué. La base DuckDB a été conservée; aucun full-refresh, aucune suppression de table et aucun `docker compose down -v` n’ont été exécutés.

## Résumé

Le volume métier requis est atteint avec quatre archives authentiques Capital Bikeshare de janvier à avril 2024 : **1 484 733 trajets distincts** dans `main_marts.fct_trips`, sans doublon et avec parité exacte des IDs Raw/Mart. ERA5 couvre les mêmes quatre mois en heures locales DST-correctes. Le build dbt réel, le pipeline de bootstrap, MinIO/DVC, Prefect, Prometheus/Grafana et Evidence ont tous été exécutés ou interrogés sur leurs services locaux. Les limites restantes concernent surtout l’absence d’un endpoint de notification configuré, l’absence d’une exécution planifiée à l’heure prévue, les snapshots GBFS historiques et la CI distante non déclenchée.

### Contrôle final du 2026-12-11

- Lecture SQL en lecture seule après le build : 1 484 733 lignes et IDs distincts dans les quatre couches; 0 doublon; 0 ID manquant dans chaque direction Raw ↔ Mart.
- Aucun nouveau backfill; manifeste inchangé pour janvier–avril. Météo ERA5 : 2 903 timestamps uniques, 0 valeur NULL pour les variables requises, et 23 heures locales le 2024-03-10.
- `dbt debug` passait sur Windows et dans le worker. Le profil dbt attache désormais la base existante sous le catalogue stable `vel_met`, ce qui a résolu le 404 de source Evidence après un build dbt hôte.
- Dernier dbt : fraîcheur 2/2, build 36/36 (13 modèles, 21 tests de données, 2 unit tests), docs générées; aucune erreur, alerte dbt ou skip.
- Pytest 23/23, Ruff, cinq contrats JSON et `pip check` passés.
- Evidence `npm run build` et `sources --strict` passés. Le serveur a été redémarré après le build et `/` renvoie HTTP 200.
- DVC/MinIO : remote en sync, `dvc push` à jour; un pull dans un cache isolé a reproduit la somme SHA-256 du sample agrégé.
- Le worker signale aucun webhook configuré; aucune notification externe n’a été envoyée. La CI GitHub distante n’a pas été déclenchée.

## Architecture et sources réelles

Capital Bikeshare S3 public (ZIP mensuels), GBFS (statuts et informations de stations), Open-Meteo (observation courante et ERA5 historique) → dlt → `raw_data` DuckDB existant → dbt staging/intermediate/marts → Prefect. Prometheus lit l’exporter HTTP, Grafana interroge Prometheus, Evidence lit les marts via DuckDB en lecture seule, et MinIO héberge le cache distant DVC.

Les modèles quotidiens et historiques demeurent séparés. La planification quotidienne exécute les sources courantes; le backfill historique est une commande/flow à dates explicites et reste idempotent au moyen du manifeste.

## Matrice de conformité

| Exigence | Statut | Preuve |
|---|---|---|
| Au moins 1 000 000 de trajets réels distincts | **PASS** | `main_marts.fct_trips`: 1 484 733 lignes, 1 484 733 IDs distincts, 0 doublon. Raw: mêmes comptes. Deux `EXCEPT` symétriques: 0. Détail et SHA dans [DATA_VOLUME_REPORT.md](DATA_VOLUME_REPORT.md). |
| Archives historiques authentiques, reprenables et traçables | **PASS** | Quatre ZIP janvier–avril 2024, 1 484 733 lignes acceptées, 0 rejet; chaque taille, nom et SHA documentés. Manifeste inspecté avant chargement; aucune période déjà chargée n’a été retéléchargée pour cette mission. |
| ERA5 historique, NULL, types, couverture et DST | **PASS** | 2 903 heures uniques, variables complètes; 744/696/743/720 heures en `America/New_York`; 23 heures le 10 mars 2024. Modèle régional documenté comme réanalyse. |
| Protection de la base et des tables existantes | **PASS** | Base initiale conservée et montée en lecture seule pour Evidence; dbt a construit incrémentalement, sans `--full-refresh`. Le conteneur bootstrap a utilisé le même fichier hôte. Aucun volume ni table supprimé. |
| dbt réel | **PASS** | `dbt debug` connexion OK; source freshness 2/2 PASS; dbt build réel 36/36 (13 modèles, 21 tests de données, 2 unit tests; 0 erreur, avertissement ou skip); docs générées. Build réel également réussi dans `dataops-bootstrap`. |
| dbt fixtures et contrats | **PASS** | Build offline sur `.tmp/mission5-ci.duckdb`: 36/36. 5 JSON Schemas valides. Le build fixture a trouvé puis corrigé une incompatibilité `TIMESTAMPTZ`/`VARCHAR` du staging météo. |
| Tests Python et style | **PASS** | Pytest 23/23; Ruff `check .` sans erreur; 5 contrats JSON et `pip check` passent. |
| Docker et persistance locale | **PASS** | Compose validé et services persistants démarrés. Prefect Server healthy; MinIO healthy; worker, exporter, Prometheus, Grafana et Evidence Up. Bootstrap exit 0 après ingestion courante et dbt. Les volumes Docker existants n’ont pas été supprimés. |
| MinIO et DVC | **PASS** | Bucket `vel-met-dataops-dvc` créé. Un agrégat authentique de 7 jours (3 816 lignes station/jour, aucun ride ID individuel) est suivi par DVC. Remote en sync; un pull dans un dépôt/cache isolé a récupéré le fichier avec SHA-256 identique : `06d2e63f227ce218e0e6e084e2fd46f28ccfd2678b850c6738d9c1a722ce0538`. Les commandes actuelles `dvc push` indiquent que tout est déjà à jour. |
| Prefect | **PASS** | Pool `default` active; worker connecté. L’API confirme le déploiement `daily`, cron `15 5 * * *`, fuseau `America/New_York`, actif. Plusieurs exécutions bootstrap réelles ont terminé avec succès. La première échéance planifiée n’a pas été attendue. |
| Prometheus / exporter | **PASS** | API Prometheus renvoie `up{job="dataops"}=1`; exporter publie les comptes réels, 0 rejet, 0 échec dbt, durée, dernière réussite et fraîcheur. Les règles d’alerte sont chargées et saines. Test d’alerte contrôlé documenté ci-dessous. |
| Grafana | **PASS** | API retourne datasource Prometheus et dashboard `VEL_MET_DATAOPS overview`; proxy Grafana → Prometheus retourne `up=1`. Les expressions de dashboard ont été alignées sur les noms réels des métriques. |
| Evidence | **PASS** | `npm ci` avec lockfile, `sources --strict` et `npm run build` ont terminé. Les requêtes des trois questions métier ont été exécutées sur les vrais marts; le modèle agrégé de trajets contient 514 489 groupes. Le service a été redémarré après le build et `/` renvoie HTTP 200. Les requêtes agrègent les trajets par jour/station/période au lieu d'exporter 1,48 M de lignes. |
| CI/CD locale et Gitleaks | **PASS local** | Ruff, pytest, contrats, dbt offline et Gitleaks v8.24.2 ont réussi; aucun secret détecté dans les fichiers versionnables/non ignorés. |
| GitHub Actions distante / publication | **PARTIAL** | Workflows inspectés; CI n’a pas été déclenchée sur GitHub. Le workflow de publication est limité aux tags `v*.*.*`; aucun tag ou push n’a été créé. |
| Notifications de panne | **PARTIAL** | Les deux variables webhook sont absentes du worker; le hook revient sans requête. Aucune notification externe n’a été envoyée ni validée. |
| Historique de disponibilité des stations | **PARTIAL** | Les questions de disponibilité utilisent le dernier snapshot GBFS et indiquent s’il a été pris pendant les heures de pointe. Le projet ne possède pas encore de série GBFS historique pour relier disponibilité quotidienne et météo/trajets passés. |

## Game Day contrôlé

Simulation Prefect exécutée dans le conteneur worker, sans accès DuckDB ni appel à une API réelle :

- La tâche de la panne transitoire a `run_count=3` et termine Completed en ≈2,01 s selon les timestamps Prefect.
- La panne permanente a `run_count=2`; la tâche et le flow terminent Failed, le flow en ≈2,08 s. Aucun hook n'a pu envoyer de notification car les deux variables webhook sont absentes du worker.
- Réparation : flow Completed en ≈0,05 s selon les timestamps Prefect.
- Validation dbt après réparation : build réel 36/36; le jeu de données de trajets conserve sa clé et son volume vérifiés.

L'API Prefect confirme les flows `mission5-game-day-transient-recovery`, `mission5-game-day-failure-control` et `mission5-game-day-repair` terminés le 2026-12-10. Les tentatives task enregistrées sont 3 pour la panne transitoire (succès final) et 2 pour la panne permanente (état Failed). Le flow de réparation est Completed. Un flow réel ultérieur `vel_met_data_current` est aussi Completed; le dbt final 36/36 et les volumes inchangés valident le retour à l'état sain.

Prometheus confirme `DataOpsPipelineFailure` en état `firing` depuis `2026-12-10T21:35:19Z`, avec `increase(dataops_pipeline_failures_total[1d])` proche de 1. Le compteur courant exposé par l'exporter est 0 : l'alerte reflète encore l'événement de test présent dans sa fenêtre glissante de 24 h et devrait s'inactiver lorsque cet échantillon en sort. Aucune donnée réelle n'a été ajoutée pour provoquer l'alerte. L'instant exact de l'injection précédente n'est pas corrélé à un run unique, donc aucune latence MTTD n'est annoncée.

## Limites restantes

- Pas d’archive au-delà d’avril 2024 chargée : le million est déjà satisfait; une extension demanderait une nouvelle décision de périmètre.
- Aucun événement quotidien Prefect déclenché à l’heure du cron dans cette fenêtre de vérification.
- Aucun webhook de notification configuré dans le worker; notification externe non vérifiée.
- `DataOpsPipelineFailure` restera possiblement firing jusqu'à la fin de sa fenêtre de 24 h, bien que le compteur courant soit revenu à zéro.
- Les statuts GBFS historiques ne sont pas archivés; les associations par date avec la météo sont donc indisponibles pour la disponibilité passée.
- CI GitHub distante non exécutée; aucun code poussé.
- L’export Evidence agrège les données à 514 489 groupes; vérifier les temps de chargement sur un poste de présentation représentatif.

## Rapports associés

- [Volume et provenance](DATA_VOLUME_REPORT.md)
- [Tests et exécution locale](TEST_EXECUTION_REPORT.md)
- [Réparation dbt Mission 4](MISSION4_DBT_REPAIR_REPORT.md)
- [Audit Mission 3 actualisé](MISSION3_COMPLIANCE_AUDIT.md)
- [Post-mortem Game Day](GAME_DAY_POSTMORTEM.md)
