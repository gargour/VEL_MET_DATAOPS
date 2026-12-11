# Mission 4 — réparation dbt après le premier backfill réel

Date d'exécution : 2026-12-10. Branche : `feat/dataops-completion`. Base visée explicitement : `C:\Users\Asus\VEL_MET_DATAOPS\velos_meteo_pipeline.duckdb` via `DUCKDB_PATH`.

La base préexistante a été conservée. Aucun `full-refresh`, suppression de table, remplacement de fichier DuckDB ou chargement d'une période supplémentaire n'a été effectué. Le rejeu s'est limité à janvier 2024, période déjà inscrite au manifeste.

## Mise à jour Mission 5 — validation finale (2026-12-11)

- Le volume chargé est maintenant de 1 484 733 `ride_id` réels et distincts dans Raw, Staging, Intermediate et `main_marts.fct_trips`; aucun doublon ni écart d'IDs Raw/Mart. Les nouvelles périodes février–avril sont détaillées dans [DATA_VOLUME_REPORT.md](DATA_VOLUME_REPORT.md).
- Un dernier `dbt debug`, `dbt source freshness`, `dbt build` et `dbt docs generate` a réussi sur le fichier DuckDB existant : fraîcheur 2/2, build 36/36, 0 avertissement/erreur/skip, sans `--full-refresh`.
- Le build Evidence avait révélé que le nom de catalogue dérivé du fichier Windows différait de celui du montage Docker. `profiles.yml` ouvre désormais DuckDB en mémoire et attache le fichier existant sous le nom stable `vel_met`; le debug a aussi été vérifié dans le conteneur Prefect. Evidence a ensuite compilé ses sources et son build.
- `scripts/backfill.py` lit maintenant les quatre couches à travers un attachement `vel_met` en lecture seule. Le test couvre des vues intermédiaires dont les références utilisent ce catalogue; le rapport de volume en production retourne les mêmes 1 484 733 IDs à chaque couche.
- Aucun nouvel intervalle historique n'a été chargé pendant cette vérification finale. DVC/MinIO, Prefect, Prometheus/Grafana et la disponibilité HTTP Evidence sont documentés dans [MISSION5_FINAL_ACCEPTANCE_REPORT.md](MISSION5_FINAL_ACCEPTANCE_REPORT.md).

## Erreurs dbt initiales

Le dernier build avant réparation avait échoué sur quatre modèles :

1. `stg_historical_meteo` : DuckDB rejetait la référence non qualifiée `precipitation` dans le `SELECT`; l'alias de sortie du même nom créait une référence ambiguë. En outre, la table météo existante ne possédait pas cette colonne.
2. `stg_meteo` : `raw_data.meteo_open_meteo` était absent, car seule l'ingestion historique avait été exécutée.
3. `stg_station_information` : `raw_data.station_information` était absent pour la même raison.
4. `stg_stations` : `raw_data.stations_gbfs` était absent pour la même raison.

Les tables historiques et les données trips étaient déjà présentes. Le défaut du build provenait du mélange entre un build global dépendant des sources courantes et un backfill historique exécuté isolément, plus l'incompatibilité du modèle météo avec le schéma réel.

## Corrections

- `stg_historical_meteo.sql` qualifie toutes les colonnes avec `hw.` et examine les colonnes disponibles. Les variables historiques optionnelles absentes restent `NULL`; aucune valeur métier n'est remplacée par zéro.
- Les modèles `stg_meteo`, `stg_stations` et `stg_station_information` produisent un résultat vide, typé, uniquement quand leur table source n'existe pas. Le workflow complet a ensuite été exécuté avec les trois tables courantes présentes et leurs tests dbt actifs.
- `historical_weather.py` vérifie que les quatre séries attendues sont des tableaux, alignées et non vides. Les hints dlt déclarent `temperature_2m DOUBLE`, `precipitation DOUBLE`, `weather_code BIGINT`, `time TIMESTAMP` et `model TEXT`. L'absence d'une variable provoque une erreur de validation et n'est pas cachée par ces hints.
- Inspection réelle de l'API Open-Meteo pour `2024-01-01`, Washington, timezone `America/New_York` : avec `models=era5_land`, les quatre tableaux et unités étaient présents, mais précipitation et codes météo avaient 0 valeur non nulle sur 24. Avec `models=era5`, les quatre tableaux avaient 24 valeurs non nulles sur 24. Le chargeur utilise désormais `era5` pour fournir ces champs. Les données sont une réanalyse, pas des mesures d'une station locale. Le fournisseur documente la précipitation comme indisponible pour ERA5-Land et disponible pour ERA5 : [Open-Meteo Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api).
- Le workflow quotidien Prefect exécute uniquement les sources courantes puis la fraîcheur et le build global. Le workflow historique séparé requiert des dates; il charge les archives/météo, exécute seulement `dbt build --select +fct_trips +fct_meteo` (tests conservés, fraîcheur courante omise), puis imprime des comptages lecture seule par couche.
- `scripts/backfill.py` et `orchestration/flows.py` résolvent `dbt.exe` à côté du Python actif si dbt n'est pas sur PATH Windows. Ce défaut a été révélé par la première exécution après chargement; il est corrigé et la commande finale a abouti.

## Ingestion courante réellement exécutée

Avec le `DUCKDB_PATH` explicite ci-dessus, le run réel `python -m dlt_pipeline.ingestion` a retourné :

- `station_status` : 879 acceptés, 0 rejeté.
- `station_information` : 879 acceptés, 0 rejeté.
- Open-Meteo courant : 1 observation chargée.
- Destination dlt : le même fichier DuckDB que celui utilisé par dbt.

Après ce run, les cinq tables brutes attendues existent : `stations_gbfs`, `station_information`, `meteo_open_meteo`, `historical_weather` et `capital_bikeshare_trips`.

## Rejeu et idempotence du backfill

Avant rejeu, `data/historical/manifest.json` indiquait déjà l'archive `202401-capitalbikeshare-tripdata.zip` chargée pour `2024-01-01..2024-01-31`, SHA-256 `48d11e148db00bd53c47fe419b166f37862faefac61a1ce9503b87017573ed34`, 238 834 lignes acceptées et aucun rejet. Aucun téléchargement/réinsertion de trajets n'était nécessaire.

Le rejeu explicite a retourné :

```json
{
  "files": 0,
  "rows": 0,
  "skipped": 1,
  "raw_rows": 0,
  "rejected_rows": 0
}
```

La météo ERA5 de janvier a été rechargée par merge sur `time`. Après les rejeux, il y a toujours 744 timestamps uniques et aucun doublon; les 744 lignes ont chacune une température, une précipitation et un code météo. Les types DuckDB sont `temperature_2m DOUBLE`, `precipitation DOUBLE`, `weather_code BIGINT`.

## Volumes SQL mesurés

Les mêmes résultats ont été vérifiés en lecture seule après le build complet et imprimés par le script après le build historique :

| Couche | Lignes | `ride_id` distincts | Doublons |
|---|---:|---:|---:|
| `raw_data.capital_bikeshare_trips` | 238 834 | 238 834 | 0 |
| `main_staging.stg_trips` | 238 834 | 238 834 | 0 |
| `main_intermediate.int_trip_enriched` | 238 834 | 238 834 | 0 |
| `main_marts.fct_trips` | 238 834 | 238 834 | 0 |

La différence symétrique des `ride_id` entre Raw et `fct_trips` est de zéro. Le volume total reste inférieur au seuil d'un million.

## Modèles construits et validation

- Build historique ciblé `+fct_trips +fct_meteo` : **15/15 PASS**, zéro `ERROR`, zéro `SKIP`.
- `dbt source freshness` après ingestion courante : **2/2 PASS**.
- Build global contre la base existante, sans `--full-refresh` : **36/36 PASS**, 13 modèles, 21 tests de données et 2 tests unitaires; zéro `ERROR`, `WARN` ou `SKIP`.
- `dbt docs generate` : catalogue produit.
- `pytest -q` : **21 passés**.
- `python scripts/validate_contracts.py` : 5 contrats validés.
- Ruff : toutes les vérifications passent.
- `git diff --check` : passe; seuls les avertissements habituels de fins de ligne Git Windows sont affichés.

## Limites et suite

Le réseau a permis, dans l'exécution autorisée, les appels live utilisés pour l'ingestion courante, la comparaison de modèles et le rejeu météo. Aucun mois supplémentaire n'a été chargé. Le million n'est pas atteint (238 834 trajets réels mesurés). Avant chaque période future, inspecter manifeste, taille d'archive, espace disque et couverture; ne pas utiliser `--full-refresh`.

Docker Engine, MinIO, déploiement quotidien Prefect, scrape Prometheus/Grafana et build frontal Evidence n'ont pas été validés dans cette Mission 4.
