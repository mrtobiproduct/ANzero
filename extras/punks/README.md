# ANzero Punks en ligne de commande

[Guide du mint sur le mainnet ANzero](MAINNET.md).

Kit de laboratoire pour inscrire un Punk localement et relire le registre des
propriétaires. Le wallet signe l'inscription et le nœud de test confirme les
deux transactions. Le registre reconnaît les revendications et les transferts
signés du protocole de labo existant, `ANZERO-PUNKS-v1` / `lab-v1`.

Le CLI exige un nœud local en mode `--regtest`. Le catalogue de 128 visuels est
généré localement. Le premier claim valide observé pour un numéro fixe son
attribution dans le registre du labo. Le registre ne vérifie ni l'identité
d'un mineur ni la correspondance entre un numéro et un visuel du catalogue.
L'éligibilité des mineurs et les attributions sur le réseau principal restent
à établir. Le minage d'AN0 avec XMRig utilise le
[guide du projet](../../docs/DEMARRAGE.md).

## 1. Compiler le kit

Depuis la racine d'un clone dédié au labo, avec les
[dépendances de compilation](../../docs/BUILD.md) installées sous Ubuntu ou WSL.

```bash
git apply --check extras/punks/wallet-rpc.patch &&
git apply extras/punks/wallet-rpc.patch &&
bash scripts/build.sh all
```

Le patch opt-in ajoute `an0_inscription_hex` au RPC `transfer` du wallet. Il
demande une transaction préparée sans diffusion automatique. Le daemon et
les règles de consensus sont ceux du dépôt ANzero.

## 2. Démarrer le nœud local

Lance ce bloc depuis la racine du clone dans la fenêtre du nœud.

```bash
printf '\033]0;ANzero - Noeud Punks\007'
umask 077
mkdir -p "$HOME/anzero-punks-cli-lab"
build/native/bin/an0crimed --regtest --keep-fakechain --offline \
  --fixed-difficulty 1 --data-dir "$HOME/anzero-punks-cli-lab/node" \
  --p2p-bind-ip 127.0.0.1 --p2p-bind-port 19280 \
  --rpc-bind-ip 127.0.0.1 --rpc-bind-port 19281 \
  --no-igd --no-zmq --disable-dns-checkpoints --check-updates disabled
```

## 3. Créer le wallet de test puis lancer son RPC

Dans une autre fenêtre, depuis la racine du clone, crée un wallet dédié au
labo. Saisis son mot de passe dans le wallet. Tape `address` pour relever
l'adresse publique, puis `exit`.

```bash
printf '\033]0;ANzero - Wallet Punks\007'
umask 077
lab="$HOME/anzero-punks-cli-lab"
mkdir -p "$lab/ringdb"
build/native/bin/an0crime-wallet-cli --offline --restore-height 0 \
  --shared-ringdb-dir "$lab/ringdb" --generate-new-wallet "$lab/punks-lab"
```

Dans la même fenêtre, lance le RPC. Il écrit son fichier d'authentification
dans le dossier du labo. Laisse la fenêtre ouverte après la saisie.

```bash
printf '\033]0;ANzero - Wallet RPC Punks\007'
repo="$PWD"
cd "$HOME/anzero-punks-cli-lab" &&
"$repo/build/native/bin/monero-wallet-rpc" --wallet-file "$PWD/punks-lab" \
  --shared-ringdb-dir "$PWD/ringdb" --daemon-address http://127.0.0.1:19281 \
  --rpc-bind-ip 127.0.0.1 --rpc-bind-port 19283 --prompt-for-password
```

## 4. Générer les visuels et inscrire le premier Punk

Dans une troisième fenêtre, depuis la racine du clone. Remplace la valeur
d'`adresse` par l'adresse publique du wallet de test. Sur un labo neuf, les
80 premiers blocs donnent au wallet des sorties de minage arrivées à
maturité. Vérifie que le RPC renvoie `"status": "OK"`.

```bash
printf '\033]0;ANzero - Inscriptions Punks\007'
lab="$HOME/anzero-punks-cli-lab"
adresse='ADRESSE_PUBLIQUE_DU_WALLET_DE_TEST'
curl --fail-with-body --silent --show-error --max-time 600 \
  --json "$(printf '{"jsonrpc":"2.0","id":1,"method":"generateblocks","params":{"wallet_address":"%s","amount_of_blocks":80}}' "$adresse")" \
  http://127.0.0.1:19281/json_rpc
```

Pour générer les 128 visuels, utilise Python avec Pillow dans un environnement
virtuel. La génération n'est nécessaire qu'une fois par dossier.

```bash
python3 -m venv "$lab/venv" &&
"$lab/venv/bin/python" -m pip install -r extras/punks/requirements.txt &&
"$lab/venv/bin/python" extras/punks/generate.py --out "$lab/collection"
```

`mint` prépare deux transferts de 1 AN0 vers le même wallet de test, paie
leurs frais en AN0 de test et mine un bloc local si la transaction doit être
confirmée. `--broadcast` autorise les deux soumissions. En cas d'interruption,
réexécute la même commande avec le même dossier d'état pour retrouver les
transactions déjà préparées.

```bash
python3 extras/punks/punks.py --wallet-login-file "$lab/monero-wallet-rpc.19283.login" \
  mint 2 "$lab/collection/payload/an0-punk-0002.an0i" \
  --state-dir "$lab/mint-state" --broadcast
```

Consulte les propriétaires et l'historique des inscriptions confirmées.

```bash
python3 extras/punks/punks.py --wallet-login-file "$lab/monero-wallet-rpc.19283.login" list
```

Pour voir l'image confirmée du Punk, décode son inscription en PNG. La sortie
indique aussi l'adresse du propriétaire et le TXID de l'image. Le fichier
PNG doit avoir un nouveau nom.

```bash
"$lab/venv/bin/python" extras/punks/punks.py \
  --wallet-login-file "$lab/monero-wallet-rpc.19283.login" \
  show 2 --output "$lab/punk-0002.png"
```

Sous WSL, `explorer.exe "$(wslpath -w "$lab")"` ouvre le dossier dans
l'Explorateur Windows.

Les clés du wallet, le fichier `.login` et le dossier d'état restent sur la
machine du participant. Les options `--node-port` et `--wallet-port`
permettent de réutiliser un labo local qui écoute sur d'autres ports.
