# Observatoire législatif des Départements — v0.2

L’interface est un site statique hébergé gratuitement sur [GitHub Pages](https://apinhocontact-web.github.io/observatoire-legislatif/). Pour la consulter localement, exécuter `python3 -m http.server 3000 --directory docs` puis ouvrir `http://localhost:3000`.

## Actualiser les données

Depuis la racine du dépôt, exécuter `python3 scripts/collect.py`. Le collecteur utilise la bibliothèque standard de Python et écrit `docs/data.json`. Chaque source est traitée indépendamment. Les entrées déjà collectées sont conservées et mises à jour par URL. Si toutes les sources échouent, la commande se termine en erreur et conserve la date de la dernière collecte réussie. Le fichier fourni permet de consulter l’interface dès le premier lancement.

| Source | Périmètre et date affichée |
| --- | --- |
| [Assemblée nationale](https://data.assemblee-nationale.fr/travaux-parlementaires/dossiers-legislatifs) | Projets et propositions de la XVIIᵉ législature. Premier dépôt daté dans les actes du dossier. |
| [Sénat — DOSLEG](https://data.senat.fr/dosleg/) | Projets et propositions dont la date de dépôt initial est au moins le 18 juillet 2024, date de début de la XVIIᵉ législature. |
| [Sénat — RSS](https://www.senat.fr/flux-rss.html) | Derniers textes déposés. Date de publication dans le flux. |

L’observatoire sélectionne les dossiers budgétaires et les textes dont le titre correspond à ses thèmes de veille. Les catégories et thèmes sont indicatifs. Un même texte peut figurer sous plusieurs liens officiels. Les rubriques Agenda et Revue de presse restent des points d’accès aux sources publiques. Les amendements figurent dans le répertoire des sources.

## Tests

`python3 -m unittest discover -s tests -v` vérifie les parseurs, la conservation de l’historique et la gestion des échecs sans connexion réseau.
