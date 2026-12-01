# AN0 Punks scellés

Le protocole scellé conserve les attributions validées par le registre v1
au bloc de référence. Les numéros libres reçoivent des images inédites.
Les types restants sont mélangés entre les numéros libres, en conservant
les quotas de la collection. Le catalogue privé se génère sur la machine
qui garde les fichiers de révélation.

La première transaction inscrit une empreinte salée qui lie le visuel,
le numéro et le manifeste. La seconde associe cette empreinte à l'adresse
du minteur par une signature. Les deux transactions utilisent le patch
wallet RPC existant. Après confirmation, l'opérateur publie le fichier
de révélation correspondant. Une personne peut alors vérifier l'empreinte
et exporter le PNG en lisant son propre nœud. Le manifeste ne contient
aucun pixel ni sel.

## Préparer le manifeste depuis un nœud mainnet synchronisé

Démarre le wallet RPC local comme dans le [guide mainnet](MAINNET.md).
Installe Pillow depuis `extras/punks/requirements.txt` dans ton
environnement Python pour la génération privée. Depuis le clone du dépôt,
renseigne le hash genesis relevé sur ton nœud de confiance. La préparation
fait un relevé de la chaîne et crée les fichiers privés. Elle ne dépense
aucun AN0.

```bash
printf '\033]0;ANzero - Preparation du catalogue scelle\007'
genesis='HASH_MAINNET_DU_BLOC_0'
login="$HOME/.local/state/anzero-punks-rpc/monero-wallet-rpc.19083.login"
private="$HOME/anzero-punks-scelles-prive"
manifest="$HOME/anzero-punks-scelles.json"
python3 extras/punks/sealed.py --wallet-port 19083 --wallet-login-file "$login" \
  --genesis "$genesis" seal --private-dir "$private" --output "$manifest"
```

Vérifie le nombre de Punks conservés et publie le **manifeste** et son hash
ensemble via le canal officiel du projet. Les fichiers du dossier privé
contiennent les visuels et leurs sels. Garde-les privés pour que le mint
reste à l'aveugle. Le dossier privé doit être sauvegardé pour pouvoir
révéler les images plus tard.

## Minter un numéro scellé

Utilise le manifeste et son hash annoncés par le projet. Le programme
vérifie sur ton nœud le bloc de référence et les anciennes attributions.
Si une inscription v1 valide arrive avant une inscription scellée ou
dans le même bloc, l'attribution v1 est conservée. Le registre v1 historique
doit être mis à jour pour reconnaître les inscriptions scellées.

```bash
printf '\033]0;ANzero - Mint scelle\007'
digest='SHA256_DU_MANIFESTE_PUBLIE'
adresse='ADRESSE_PUBLIQUE'
punk=5
python3 extras/punks/sealed.py --wallet-port 19083 --wallet-login-file "$login" \
  --genesis "$genesis" mint "$punk" --manifest "$manifest" --manifest-sha256 "$digest" \
  --address "$adresse" --max-fee-atomic 10000000
```

Saisis `MINT` après avoir vérifié les frais. Relance la même commande après
chaque confirmation. Le journal de reprise est dans
`~/.local/state/anzero-punks-sealed/`.

## Révéler puis afficher le PNG

L'opérateur exécute la commande `reveal` après confirmation. Si la propriété
n'est pas confirmée, le programme n'exporte aucun fichier. L'opérateur
publie uniquement le fichier de révélation du Punk confirmé.

```bash
printf '\033]0;ANzero - Revelation Punk\007'
id=$(printf '%04d' "$punk")
release="$HOME/ANzero-Punk-$id-reveal.json"
python3 extras/punks/sealed.py --wallet-port 19083 --wallet-login-file "$login" \
  --genesis "$genesis" reveal "$punk" --manifest "$manifest" --manifest-sha256 "$digest" \
  --opening "$private/$id.json" --output "$release"
```

Tout détenteur du fichier de révélation peut vérifier le visuel et
l'exporter. La révélation est un fichier public vérifiable, conservé par
l'opérateur puis distribué après le mint.

```bash
python3 extras/punks/sealed.py --wallet-port 19083 --wallet-login-file "$login" \
  --genesis "$genesis" show "$punk" --manifest "$manifest" --manifest-sha256 "$digest" \
  --opening "$release" --output "$HOME/ANzero-Punk-$id.png"
```
