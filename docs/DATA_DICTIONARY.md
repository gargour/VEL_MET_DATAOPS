# Dictionnaire des données

| Relation | Grain | Champs clés | Provenance |
|---|---|---|---|
| `raw_data.stations_gbfs` | station × campagne | statuts, `last_reported`, `observed_at`, `ingestion_run_id` | GBFS station_status |
| `raw_data.station_information` | station | nom, coordonnées, capacité | GBFS station_information |
| `raw_data.meteo_open_meteo` | observation courante × exécution | temps, température, pluie, code météo | Open-Meteo forecast |
| `raw_data.capital_bikeshare_trips` | trajet historique | temps, stations, durée, adhérent, archive et ligne | Archives Capital Bikeshare |
| `fct_stations_status` | station × campagne | mesures de disponibilité et timestamp d'observation | Statut + descriptif station |
| `fct_trips` | trajet | dates, durée, stations, provenance | Source historique |
| `fct_meteo` | observation météo | timestamp et mesures | Open-Meteo |
| `dim_stations` | station | descriptif GBFS | station_information |
| `dim_datetime` | date/heure observée dans les trajets | date, heure, jour, période | timestamp de départ |

Confirmez les noms de schéma réels avec `dbt ls` et DuckDB après le build; dbt peut préfixer les schémas personnalisés avec le schéma cible.
