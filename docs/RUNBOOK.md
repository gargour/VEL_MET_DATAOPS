# Runbook

- **API indisponible :** inspecter les logs Prefect, tentatives et endpoint; les requêtes ont des timeouts et retries transitoires. Réparer le réseau/fournisseur puis relancer le flow.
- **Échec d'ingestion :** inspecter les logs dlt et `DUCKDB_PATH`; conserver la base existante. Pour rejouer le même snapshot, fournir les mêmes `INGESTION_RUN_ID` et `OBSERVED_AT`.
- **Échec historique :** consulter `data/historical/manifest.json`; les téléchargements partiels `.part` sont supprimés. Rejouer les mêmes dates; la clé merge empêche les doublons.
- **Quarantaine en hausse :** examiner `data/quarantine_records.jsonl`, le payload et la raison avant de modifier les règles.
- **Source ancienne :** vérifier le maximum brut `observed_at`/weather `time`, le réseau et le schedule Prefect. Le hook de panne peut notifier Discord/Slack.
- **dbt échoue :** lancer `dbt build --project-dir dbt_transform --profiles-dir dbt_transform`, puis examiner les SQL compilés et lignes retournées par les tests singuliers.
- **DuckDB verrouillé :** arrêter les writers concurrents, vérifier `DUCKDB_PATH` et sauvegarder avant toute réparation. Ne pas supprimer le volume.
- **Worker Prefect arrêté :** vérifier `docker compose logs prefect-worker prefect-server`, le pool `default`, l'URL API; redémarrer le worker.
- **Monitoring/dashboard inaccessible :** contrôler Prometheus, Grafana et `http://localhost:8000/metrics`; l'exporter doit monter le même volume DuckDB.
- **CI rouge :** reproduire `pytest`, `python scripts/validate_contracts.py`, puis dbt build avec les fixtures hors ligne. Examiner le rapport Gitleaks.

## Game day / postmortem

Dans un environnement de test, simuler une indisponibilité API via un mock, observer retries/échec/alerte Prefect, rétablir le mock, relancer et vérifier fraîcheur et marts. Noter chronologie, impact, cause, correction et preuves dans un postmortem daté. Aucun game day n'a été réalisé dans cet environnement.
