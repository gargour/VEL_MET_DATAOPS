# Rapport de volume historique — Mission 5

Date de vérification : 2026-12-11. Base contrôlée en lecture seule hors des exécutions dbt/ingestion explicitement autorisées. Branche : `feat/dataops-completion`.

## Résultat d’acceptation

**PASS — le seuil de 1 000 000 trajets réels distincts est dépassé.** `main_marts.fct_trips` contient 1 484 733 lignes et 1 484 733 `ride_id` distincts, sans doublon. `raw_data.capital_bikeshare_trips` contient les mêmes 1 484 733 lignes et IDs distincts. Les deux différences symétriques Raw ↔ Mart sont nulles.

| Mesure | Raw | Mart `fct_trips` |
|---|---:|---:|
| Lignes | 1 484 733 | 1 484 733 |
| `ride_id` distincts | 1 484 733 | 1 484 733 |
| Doublons (`count(*) - count(distinct ride_id)`) | 0 | 0 |
| IDs Raw absents du Mart / IDs Mart absents de Raw | 0 / 0 | — |

Les couches dbt staging et intermediate ont également été vérifiées au terme des backfills; leurs volumes ont égalé Raw et Mart. Les nombres des couches ne sont jamais additionnés pour atteindre le seuil.

## Archives vérifiées dans le manifeste

Les quatre archives mensuelles ont le statut `loaded`, 0 rejet chacune et des nombres acceptés égaux aux lignes brutes. Le SHA-256 est celui du fichier ZIP téléchargé.

| Période | Archive | Octets | Lignes acceptées/raw | Rejets | SHA-256 |
|---|---|---:|---:|---:|---|
| Janvier 2024 | `202401-capitalbikeshare-tripdata.zip` | 8 837 907 | 238 834 | 0 | `48d11e148db00bd53c47fe419b166f37862faefac61a1ce9503b87017573ed34` |
| Février 2024 | `202402-capitalbikeshare-tripdata.zip` | 12 038 545 | 318 688 | 0 | `470885c1432d5150f1f1783df0ee1d8238484e5636681f1d67eda6d7b85762d9` |
| Mars 2024 | `202403-capitalbikeshare-tripdata.zip` | 16 315 953 | 436 946 | 0 | `87524c79c508e5989b50d5bbeac198792d3ba4d5be4fdff49b19a47bbc24c674` |
| Avril 2024 | `202404-capitalbikeshare-tripdata.zip` | 18 097 545 | 490 265 | 0 | `b1752b59d3cd174ce65ddb215edc50c727849fb6b8e11f077112cd982f3dfa74` |
| **Total** | **4 fichiers ZIP** | **55 289 950** | **1 484 733** | **0** | — |

L’archive d’avril contient un membre CSV nommé `202004-capitalbikeshare-tripdata.csv`; son contenu couvre bien les dates du 1er au 30 avril 2024. Le chargeur ignore les fichiers AppleDouble `__MACOSX/._*`. Il traite chaque archive séquentiellement et consigne l’état dans le manifeste avant/après chargement.

## Météo ERA5 historique

`raw_data.historical_weather` contient 2 903 timestamps uniques sur les quatre mois, sans valeur NULL pour température, précipitation ou code météo. Les types constatés sont `TIMESTAMP WITH TIME ZONE`, `DOUBLE`, `DOUBLE` et `BIGINT`. Après conversion explicite en `America/New_York`, la couverture est : janvier 744 h, février 696 h, mars 743 h et avril 720 h. Le 10 mars 2024 contient 23 heures, sans heure locale 02:00. Les heures correspondent aux journées locales de la période de trajets. ERA5 est une réanalyse régionale, pas une mesure directe d’une station météo locale.

## Requêtes de preuve

```sql
-- À exécuter dans le contexte dbt/worker, ou après avoir attaché le fichier sous `vel_met`.
select count(*), count(distinct ride_id),
       count(*) - count(distinct ride_id) as duplicate_ride_ids
from vel_met.main_marts.fct_trips;

select count(*) from (
    select ride_id from vel_met.raw_data.capital_bikeshare_trips
    except select ride_id from vel_met.main_marts.fct_trips
);
select count(*) from (
    select ride_id from vel_met.main_marts.fct_trips
    except select ride_id from vel_met.raw_data.capital_bikeshare_trips
);
```

Ces mesures ont été obtenues sur la base DuckDB existante. Aucun nouvel intervalle historique n’a été demandé après avril 2024 dans la Mission 5; aucune donnée synthétique n’entre dans le décompte.

Vérification finale du 2026-12-11 : le manifeste conserve les quatre archives chargées et 0 rejet; aucun backfill ni nouvel intervalle n’a été lancé. Après le build dbt incrémental, les quatre couches ont été recomptées en lecture seule : 1 484 733 lignes et IDs distincts chacune, avec zéro différence symétrique Raw/Mart. Le profil dbt attache le fichier sous le catalogue stable `vel_met`; les requêtes des couches staging/intermediate doivent être exécutées avec ce catalogue attaché.
