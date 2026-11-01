# Publication sur GitHub

Créer un dépôt vide nommé ANzero dans le compte voulu, initialement privé, sans README généré. Le compte connecté lors de la préparation était duppiesbtc ; vérifier que c'est bien le compte souhaité.

Extraire cette archive dans un dossier neuf. Depuis Ubuntu WSL, entrer dans ce dossier ANzero. Ne jamais faire git add dans le dossier contenant vos wallets.

Configurer une identité Git de projet et l'adresse noreply fournie dans vos paramètres GitHub. Ne pas utiliser automatiquement votre adresse personnelle.

```bash
git init -b main
```

Configurer ensuite git config user.name et git config user.email avec votre identité choisie. Puis :

```bash
python3 scripts/verify-package.py
git add .
git diff --cached --stat
git commit -m "Initial ANzero experimental node and wallet sources"
```

Ajouter l'URL exacte du dépôt comme remote origin et pousser main avec votre authentification GitHub. Ne jamais coller un jeton d'accès dans une commande ou ici. Ne pas forcer un push sur un dépôt existant.

Le dossier inclut source/, scripts/, docs/ et tests/. Les fichiers ne doivent pas être téléchargés un par un via l'interface web. Conserver les licences. Le passage en public doit suivre la vérification du contenu du commit et de l'identité de son auteur.
