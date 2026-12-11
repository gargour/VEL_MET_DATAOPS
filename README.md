# VEL_MET_DATAOPS

Plateforme ELT locale pour étudier la disponibilité des vélos Capital Bikeshare et ses associations descriptives avec météo et trajets historiques.

## Architecture

GBFS station status/information, Open-Meteo forecast/archive et archives mensuelles Capital Bikeshare → dlt → DuckDB `raw_data` → dbt staging/intermediate/marts → Prefect 3. Prometheus scrute un exporter JSON/HTTP sans ouvrir DuckDB; Grafana affiche les métriques; Evidence lit uniquement les marts en lecture seule; MinIO héberge le cache DVC.

Les snapshots de stations distinguent `last_reported` (heure source) et `observed_at` (collecte UTC). `INGESTION_RUN_ID` et `OBSERVED_AT` rendent un retry de même campagne idempotent. Les trajets anciens sans ride ID reçoivent une clé SHA-256 basée sur fichier et ligne source.

## Prérequis et démarrage

- Docker Desktop avec Docker Compose
- Git

```powershell
git clone https://github.com/gargour/VEL_MET_DATAOPS.git
cd VEL_MET_DATAOPS
Copy-Item .env.example .env
docker compose up --build
```

Services : Prefect `http://localhost:4200`, Evidence `http://localhost:3000`, Grafana `http://localhost:3001`, Prometheus `http://localhost:9090`, MinIO Console `http://localhost:9001`, métriques `http://localhost:8000/metrics`. Les identifiants d'exemple sont réservés au poste local; remplacez-les avant exposition réseau.

Le bootstrap exécute l'ingestion courante puis dbt; le worker enregistre le déploiement quotidien. Dans l'environnement de validation Mission 5, Docker Compose est opérationnel, le bootstrap a terminé avec le code 0, MinIO et Prefect Server sont sains, et le déploiement `daily` est actif avec le cron `15 5 * * *` en `America/New_York`. Aucun webhook n'est configuré et une exécution à l'heure planifiée n'a pas été attendue.

## Exécution manuelle

```powershell
python -m dlt_pipeline.ingestion
dbt source freshness --project-dir dbt_transform --profiles-dir dbt_transform
dbt build --project-dir dbt_transform --profiles-dir dbt_transform
pytest -q
python scripts/validate_contracts.py
python scripts/backfill.py --start-date 2024-01-01 --end-date 2024-01-31
```

Pour garder le même identifiant de campagne lors d'une relance manuelle, définissez `OBSERVED_AT` et `INGESTION_RUN_ID` à l'identique. Les backfills téléchargent les archives correspondant à la plage demandée et filtrent les lignes par date.

## dbt et qualité

Le projet contient les couches `staging`, `intermediate`, `marts`, deux dimensions, des faits de statut/météo/trajets, un fait incrémental, contrats JSON Schema, deux tests SQL singuliers et deux unit tests dbt. Génération de documentation :

```powershell
dbt docs generate --project-dir dbt_transform --profiles-dir dbt_transform
```

La validation finale a réussi le build dbt réel à 36/36 sans full-refresh; Evidence construit son site et utilise les vrais marts. Pytest : 23 passés; Ruff, contrats JSON et Gitleaks locaux passent. La CI hébergée GitHub n'a pas été déclenchée et aucun tag/release n'a été publié. Voir le [rapport d'acceptation Mission 5](reports/MISSION5_FINAL_ACCEPTANCE_REPORT.md).

## Données historiques

Le manifeste confirme quatre archives officielles Capital Bikeshare chargées (janvier–avril 2024), 1 484 733 lignes acceptées et aucun rejet. `main_marts.fct_trips` contient 1 484 733 `ride_id` distincts, sans doublon et avec parité Raw/Mart exacte; le seuil du million est dépassé. Le flow quotidien n'appelle pas le backfill, qui reste une opération explicite et bornée. ERA5 fournit les heures météorologiques historiques avec correction DST; ces données sont une réanalyse régionale, pas des mesures de station locale. GBFS courant ne constitue pas un historique de disponibilité. Voir le [rapport de volume](reports/DATA_VOLUME_REPORT.md).

Un agrégat authentique DVC de 7 jours est stocké dans MinIO sans ride-level IDs; son manifeste de provenance est dans `data/reference/`. `data/reference/trips_sample.csv` reste un petit fixture synthétique et n'est pas inclus dans les statistiques réelles.

## Maintenance

- Architecture : [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- Questions métier : [docs/BUSINESS_QUESTIONS.md](docs/BUSINESS_QUESTIONS.md)
- Gouvernance : [docs/DATA_GOVERNANCE.md](docs/DATA_GOVERNANCE.md)
- Runbook : [docs/RUNBOOK.md](docs/RUNBOOK.md)
- CI/CD : [docs/CI_CD.md](docs/CI_CD.md)
- DVC/MinIO : [docs/DVC_GUIDE.md](docs/DVC_GUIDE.md)
- Monitoring : [docs/MONITORING.md](docs/MONITORING.md)
- Décisions : [docs/ADR/](docs/ADR/)
- Audit : [reports/INITIAL_REPOSITORY_AUDIT.md](reports/INITIAL_REPOSITORY_AUDIT.md)
- État final : [reports/FINAL_IMPLEMENTATION_REPORT.md](reports/FINAL_IMPLEMENTATION_REPORT.md)
- Acceptation Mission 5 : [reports/MISSION5_FINAL_ACCEPTANCE_REPORT.md](reports/MISSION5_FINAL_ACCEPTANCE_REPORT.md)
- Post-mortem Game Day : [reports/GAME_DAY_POSTMORTEM.md](reports/GAME_DAY_POSTMORTEM.md)
- Audit conformité : [reports/MISSION3_COMPLIANCE_AUDIT.md](reports/MISSION3_COMPLIANCE_AUDIT.md)
