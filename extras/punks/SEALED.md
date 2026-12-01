# Mint scellé AN0 Punks

Le **catalogue scellé est actif** à partir du relevé du bloc **18 263**. Les
Punks **#0002, #0003 et #0004** gardent leurs visuels d'origine. Les autres
**125 numéros** ont une empreinte publique et un visuel inédit gardé en privé.
Le [manifeste actif](active-sealed.json) est sélectionné et vérifié par défaut
par le CLI.

La première transaction inclut l'empreinte du visuel. La seconde associe cette
empreinte à ton adresse par une signature. Le visuel peut être révélé après
confirmation de l'attribution.

## Démarrer

Depuis la racine du dépôt, lance ton nœud mainnet synchronisé et ton wallet RPC
avec le patch d'inscription. Suis la section de préparation du
[guide d'origine](MAINNET.md#préparer-le-nœud-et-le-wallet).

```bash
printf '\033]0;ANzero - Mint scelle\007'
login="$HOME/.local/state/anzero-punks-rpc/monero-wallet-rpc.19083.login"
python3 extras/punks/sealed.py --wallet-port 19083 --wallet-login-file "$login" list
```

La commande affiche les numéros disponibles au bloc contrôlé. Choisis l'un
d'eux et renseigne l'adresse principale de ton wallet.

```bash
punk=5
adresse='ADRESSE_PUBLIQUE'
python3 extras/punks/sealed.py --wallet-port 19083 --wallet-login-file "$login" \
  mint "$punk" --address "$adresse" --max-fee-atomic 10000000
```

Vérifie les frais et saisis `MINT` pour chaque transaction. Relance la même
ligne après chaque confirmation. Le journal de reprise est dans
`~/.local/state/anzero-punks-sealed/`.

## Révéler puis afficher le PNG

L'opérateur publie le fichier de révélation après confirmation de la propriété.
La commande vérifie l'attribution et l'empreinte sur le nœud avant d'exporter
ce fichier. Remplace la valeur de `prive` par le dossier qui contient les
ouvertures privées du catalogue actif.

```bash
id=$(printf '%04d' "$punk")
prive="$HOME/CHEMIN_DU_DOSSIER_PRIVE"
release="$HOME/ANzero-Punk-$id-reveal.json"
python3 extras/punks/sealed.py --wallet-port 19083 --wallet-login-file "$login" \
  reveal "$punk" --opening "$prive/$id.json" --output "$release"
```

Une fois la révélation publiée, chacun peut vérifier le visuel puis exporter
son PNG.

```bash
python3 extras/punks/sealed.py --wallet-port 19083 --wallet-login-file "$login" \
  show "$punk" --opening "$release" --output "$HOME/ANzero-Punk-$id.png"
```

## Format et vérification

Le SHA-256 canonique du manifeste actif est
`a2573a36fa276ef78e6aeef1ceb974c7566552cbfd16251fd773538e6be4e219`.
Le CLI vérifie le bloc de référence, les anciennes attributions et les
signatures. Le choix du catalogue se fait dans le CLI. Une inscription v1
valide arrivée avant une inscription scellée ou dans le même bloc conserve
la priorité, ce qui protège les inscriptions faites par les anciens clients.

La commande `seal` reste disponible pour la préparation privée. Les commandes
`list`, `mint`, `reveal` et `show` acceptent un manifeste explicite avec
`--manifest` et `--manifest-sha256`.
