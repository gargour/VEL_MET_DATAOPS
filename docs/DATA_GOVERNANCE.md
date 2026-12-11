# Gouvernance et sécurité

| Source / mart | Responsable | Actualisation | Conservation | Sensibilité et règles |
|---|---|---|---|---|
| GBFS status et information | Équipe plateforme données | Status quotidien; descriptif selon le flux | Raw retenu localement | Données opérationnelles publiques; identifiants et nombres vérifiés |
| Open-Meteo courant | Équipe plateforme données | Quotidienne | Raw retenu localement | Mesures météo publiques, non personnelles |
| Trajets Capital Bikeshare | Publication opérateur; chargement équipe plateforme | Archives publiées mensuellement | Archives retenues localement selon licence | Données temps/localisation potentiellement sensibles; bike number supprimé; aucune anonymisation revendiquée |
| Marts dbt | Équipe Analytics | À chaque build réussi | Reconstructibles depuis raw | Grain et règles documentés dans dbt YAML |

Les secrets restent dans `.env` ignoré par Git. Les mots de passe Compose d'exemple sont réservés au développement local et doivent être remplacés avant exposition réseau. Vérifiez la licence Capital Bikeshare avant toute redistribution des trajets bruts.
