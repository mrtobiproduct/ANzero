# Inscrire un ANzero Punk sur le mainnet

[Préparation et mint des Punks scellés](SEALED.md). Le guide ci-dessous couvre le catalogue d’origine.

Le CLI prépare deux transactions ANzero. La première inscrit les pixels du
Punk. La seconde associe l'image à une adresse par une signature de dépense.
Les deux transactions renvoient 1 AN0 à l'adresse choisie et paient les frais
affichés. Le registre local retient la première revendication valide d'un
numéro sur la chaîne du nœud. Deux personnes qui tentent le même numéro peuvent
payer des frais alors qu'une seule revendication sera retenue.

Le CLI utilise le format de la revendication mainnet confirmée du Punk #0002.
Il peut relire l'attribution initiale et exporter les pixels confirmés en PNG.
Les transferts ultérieurs et l'affichage dans ANzero Desktop restent à
implémenter.

## Préparer le nœud et le wallet

Utilise un nœud ANzero mainnet synchronisé dont le RPC écoute sur
`127.0.0.1:19081`. Compile le wallet RPC avec le patch d'inscription dans un
clone dédié. Les dépendances sont décrites dans le
[guide de compilation](../../docs/BUILD.md).

```bash
git apply --check extras/punks/wallet-rpc.patch &&
git apply extras/punks/wallet-rpc.patch &&
bash scripts/build.sh all
```

Dans une fenêtre Bash, lance le wallet RPC depuis un dossier privé et saisis
ton mot de passe à son invite. Remplace la valeur de `wallet` par le chemin
WSL du wallet existant, sans extension `.keys`. Ferme ce wallet dans toute
autre application avant de l'ouvrir ici.

```bash
printf '\033]0;ANzero - Wallet RPC inscriptions\007'
umask 077
repo="$PWD"
rpc_dir="$HOME/.local/state/anzero-punks-rpc"
wallet="$HOME/CHEMIN_DU_WALLET"
mkdir -p "$rpc_dir"
cd "$rpc_dir" &&
"$repo/build/native/bin/monero-wallet-rpc" --wallet-file "$wallet" \
  --daemon-address http://127.0.0.1:19081 --untrusted-daemon \
  --rpc-bind-ip 127.0.0.1 --rpc-bind-port 19083 --prompt-for-password
```

## Choisir un numéro et minter

Le mint présente les **128 Punks** par numéro, de #0001 à #0128. Les aperçus
sont masqués pendant la sélection et pendant l'attente de confirmation.
Le CLI utilise Python 3 et curl.

Depuis la racine du clone, renseigne le hash du bloc 0 de ton nœud de confiance
et l'adresse publique principale du wallet. L'exemple fixe un plafond de
**0,10 AN0 par transaction**.

```bash
printf '\033]0;ANzero - Mint mainnet Punk\007'
adresse='ADRESSE_PUBLIQUE'
genesis='HASH_MAINNET_DU_BLOC_0'
login="$HOME/.local/state/anzero-punks-rpc/monero-wallet-rpc.19083.login"
```

La commande `list` affiche les numéros attribués (`claimed`) et disponibles
(`available`) au bloc examiné par ton nœud. Elle vérifie les signatures
avec le wallet RPC local.

```bash
python3 extras/punks/mainnet.py --wallet-port 19083 \
  --wallet-login-file "$login" --genesis "$genesis" list
```

Choisis un numéro disponible de 1 à 128, puis lance la commande.

```bash
punk=5
png=$(printf '%s/ANzero-Punk-%04d.png' "$HOME" "$punk")
python3 extras/punks/mainnet.py --wallet-port 19083 \
  --wallet-login-file "$login" --genesis "$genesis" \
  mint "$punk" --address "$adresse" --max-fee-atomic 10000000 --output "$png"
```

Tu peux relever le hash du bloc 0 avec cette requête locale et lire
`result.block_header.hash`.

```bash
curl -fsS --noproxy '*' -H 'Content-Type: application/json' \
  --data-binary '{"jsonrpc":"2.0","id":1,"method":"get_block_header_by_height","params":{"height":0}}' \
  http://127.0.0.1:19081/json_rpc
```

Le CLI affiche le TXID, l'adresse et les frais avant chaque soumission.
Saisis `MINT` pour autoriser l'envoi. Relance la **même commande** après
chaque confirmation. Le journal de reprise est sous
`~/.local/state/anzero-punks-mainnet/`. Le PNG est révélé après confirmation
de la revendication de propriété.

## Relire une inscription confirmée

```bash
python3 extras/punks/mainnet.py --wallet-port 19083 \
  --wallet-login-file "$HOME/.local/state/anzero-punks-rpc/monero-wallet-rpc.19083.login" \
  --genesis "$genesis" show "$punk" --output "$png"
```

`show` lit la chaîne et utilise le wallet RPC local pour vérifier la signature
de la revendication. Il affiche l'adresse, le bloc et les deux TXID.
