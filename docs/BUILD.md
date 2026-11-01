> Repository update 2026-10-31: the fixed PoW shortcut at 202612 is now removed. Any statement below saying it is still present describes the previous snapshot. Full integration testing remains pending. See ../KNOWN-ISSUES.md.

# Compilation

## Prealables

Lire LIRE-EN-PREMIER.md. Ces instructions concernent un usage experimental.
Les dependances amont sont deja presentes dans source/external ; ne pas lancer
un clone recursif ou git submodule update dans cette archive sans depot Git.
MANUAL_SUBMODULES=ON est defini dans le script pour cette raison. Les revisions
de provenance sont dans SOUS-MODULES.txt, les octets distribues dans SHA256SUMS.

Cette archive est un instantane, pas un depot Git : un avertissement de version
Git inconnue est attendu. Conserver la version du paquet et son SHA-256 pour
identifier exactement les sources utilisees.

## Android / Termux aarch64

Le wallet a ete compile sur le Redmi du proprietaire avec Clang 21.1.8, CMake
4.3.3 et Boost 1.90.0. Les autres appareils/versions restent a tester.
Termux doit etre une installation maintenue provenant d'une source officielle.
Ne pas compiler dans le stockage partage Android : extraire dans le HOME Termux.

Dans une session de preparation, installer les dependances de compilation :

```bash
pkg install clang cmake make git python openssl pkg-config boost boost-headers libsodium libunbound libzmq readline libexpat -y
```

Pour la connexion Tor et le controle RPC :

```bash
pkg install tor socat curl -y
```

Se placer dans le dossier du paquet extrait. Verifier les sources puis compiler :

```bash
python scripts/verify-package.py
bash scripts/build.sh wallet
```

Compilation a un processus par defaut. Elle peut prendre des dizaines de minutes
ou davantage ; garder Termux actif. Le script ne genere pas de seed.
Il n'affaiblit pas globalement les diagnostics et ne desactive pas le durcissement.

Le correctif std::make_unsigned de source/src/serialization/binary_archive.h est
DEJA applique (4 usages). Ne pas reexecuter le correctif Python de l'ancienne
conversation sur ce paquet. Le diff est dans compat-clang.patch.

L'absence de Readline peut retirer les fonctions d'edition de ligne, sans etre
une preuve d'echec. Un message `Built target simplewallet` confirme le build ;
`Configuring done` seul ne le confirme pas. HIDAPI et Trezor sont desactives/non
requis pour ce test. Les avertissements CMake ne sont pas tous des erreurs.

Le build du daemon sous Termux n'a pas ete valide ici : commencer par le wallet.
Pour essayer les trois cibles sur une plateforme compatible :

```bash
bash scripts/build.sh all
```

## Ubuntu / WSL

Ouvrir Ubuntu. Dans PowerShell, `wsl -d Ubuntu` ouvre le shell Linux.
Installer les dependances dans Ubuntu, pas avec sudo directement dans PowerShell :

```bash
sudo apt-get update
sudo apt-get install build-essential cmake git python3 pkg-config libboost-all-dev libssl-dev libzmq3-dev libsodium-dev libunbound-dev libunwind-dev liblzma-dev libreadline-dev libexpat1-dev libusb-1.0-0-dev libhidapi-dev tor socat curl
```

Dans le dossier du paquet :

```bash
python3 scripts/verify-package.py
bash scripts/build.sh all
```

Le dossier de build est build/native, hors de source/. Une copie existante de
build d'un autre PC n'est pas incluse et ne doit pas etre reutilisee.

## Binaires attendus et verification

- build/native/bin/an0crimed
- build/native/bin/an0crime-wallet-cli
- build/native/bin/monero-wallet-rpc (nom amont encore conserve)

La cible CMake du daemon s'appelle `daemon`, celle du CLI `simplewallet`.
Ne pas utiliser le nom du binaire comme cible CMake.
Le script build.sh accepte wallet, node ou all. Jobs=1 par defaut.
AN0_BUILD_JOBS peut etre defini pour changer le nombre de processus.

Le build complet Linux de ce paquet assemble n'a pas ete execute ici. Toute
erreur doit conserver commande et diagnostic exact, sans toucher au consensus
pour simplement faire passer une compilation.

## XMRig

Aucun XMRig executable n'est distribue. Utiliser une version verifiee separement.
Le script mine.sh cherche XMRig dans PATH puis dans ~/xmrig/build/xmrig ; on peut
definir XMRIG_BIN avec un chemin absolu. Le mode light et 2 threads sont le choix
initial pour limiter la RAM, pas le meilleur hashrate garanti.

## Tests de ce kit

```bash
python3 tests/test_package.py
```

Ils verifient les scripts de lancement et les invariants de packaging ; ils ne
remplacent pas les tests blockchain/wallet complets. La suite amont reste incomplete.
