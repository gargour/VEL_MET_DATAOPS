# Architecture et lignage

```text
Capital Bikeshare GBFS courant ─┐
Open-Meteo courant ─────────────┼─> dlt ─> DuckDB raw_data
Archives historiques publiques ┘                 │
                                                  └─> dbt staging -> intermediate -> marts
Prefect 3 planifie l'ingestion quotidienne, le backfill optionnel, la fraîcheur dbt et le build.
Prefect écrit un instantané JSON des métriques après les flows. Prometheus scrute l'exporter HTTP, qui lit cet instantané et `run_results.json` sans ouvrir DuckDB; Grafana provisionne le dashboard opérationnel.
MinIO fournit le stockage objet S3 local; DuckDB reste l'entrepôt analytique obligatoire.
```

`last_reported` est l'heure déclarée par GBFS; `observed_at` est l'heure UTC de collecte. Les trajets conservent le nom d'archive et le numéro de ligne d'origine. Les données brutes sont conservées localement et les marts sont reconstructibles. Le dashboard métier ne doit lire que les marts.

Les timestamps de trajets et les timestamps horaires Open-Meteo/ERA5 sont interprétés dans le fuseau `America/New_York` pour les jointures métier. ERA5 est utilisé pour obtenir des valeurs horaires de précipitation et de code météo, indisponibles (nulles) avec le modèle ERA5-Land testé. Les métriques de fraîcheur convertissent les timestamps météo locaux en instants UTC avant comparaison. Les heures GBFS `observed_at` restent UTC.

La base hôte `velos_meteo_pipeline.duckdb` est montée par bind dans les conteneurs sous `/data/vel_met.duckdb`. Le profil dbt ouvre une connexion mémoire et attache le fichier sous l'alias stable `vel_met`; cela garde les vues valides sur Windows et dans Docker, malgré les noms de fichier différents. dlt et Prefect utilisent le même fichier. Evidence monte la base en lecture seule. Le volume de métriques est distinct et l'exporter ne lit jamais DuckDB, évitant les lecteurs concurrents du fichier.

Le sample DVC MinIO est une agrégation publique journalière/stationnaire sans identifiants de trajet; sa provenance est enregistrée dans `data/reference/`. Le manifeste de backfill conserve l'état des archives mensuelles pour permettre une reprise idempotente.
