# Observatoire législatif des Départements — prototype v0.1

Ouvrir `docs/index.html` pour voir l'interface (données initialement vides). Pour charger le JSON localement, exécuter `python -m http.server 8000 --directory docs` puis ouvrir http://localhost:8000.

## Publication gratuite
1. Créer un dépôt public GitHub `observatoire-legislatif`, branche `main`.
2. Y déposer tout le contenu du projet (y compris `.github/workflows/pages.yml`).
3. Settings → Pages → Build and deployment → Source : GitHub Actions.
4. Actions → Collecte et publication → Run workflow. L'adresse sera indiquée par GitHub Pages.

Le workflow propose trois collectes quotidiennes (UTC, horaires indicatifs) et conserve les entrées collectées dans `docs/data.json`. Le flux du Sénat est une source de nouveaux textes et non un historique exhaustif. La classification par mots-clés est indicative, non une qualification juridique. Ne jamais déposer de notes internes, données personnelles ou contenus de presse sous abonnement dans ce dépôt public.

## État réel
- Interface, navigation, filtres et état sans données : fournis.
- Collecteur RSS du Sénat : fourni, testé sur données synthétiques uniquement, non vérifié en conditions réseau réelles.
- Assemblée nationale (dossiers, amendements), agenda, rapprochement entre chambres, presse spécialisée : liens publics présents, collecte à implémenter et tester.
- Pas d'analyse automatique des articles de loi, ni de notification opérationnelle à ce stade.

Sources : https://www.senat.fr/flux-rss.html ; https://data.assemblee-nationale.fr/travaux-parlementaires/dossiers-legislatifs ; https://docs.github.com/fr/pages/getting-started-with-github-pages/creating-a-github-pages-site
