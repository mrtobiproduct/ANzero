> Repository update 2026-10-31: the fixed PoW shortcut at 202612 is now removed. Any statement below saying it is still present describes the previous snapshot. Full integration testing remains pending. See ../KNOWN-ISSUES.md.

# Demarrage - participants

Toutes les commandes ci-dessous sont a lancer depuis le dossier du paquet, dans
Bash (Termux ou Ubuntu). Chaque nouvelle session doit revenir dans ce dossier.
Remplacer NOM_PAR_DEFAUT si vous avez renomme le dossier. Ne pas copier les
textes d'invite `PS C:...>` / `~ $` ni les exemples de sorties comme commandes.

Les scripts ne changent pas une installation AN0 existante. Les nouveaux wallets
et donnees sont dans ~/.local/share/anzero/ (sauf AN0_STATE_HOME explicite).
Ne pas y recopier les wallets ou la base du fondateur. Garder ses propres sauvegardes.

## A. Creer son wallet hors ligne

Terminal de preparation (avant le minage) :

```bash
bash scripts/create-wallet-offline.sh test-wallet
```

Choisir un mot de passe et noter les 25 mots sur un support prive. Les entrees
sensibles se font dans le wallet, jamais en arguments de commande. Le message
`no daemon` en mode offline est attendu. Dans la console du wallet :

```text
address
set refresh-from-block-height 0
exit
```

Copier seulement son ADRESSE PUBLIQUE pour miner. Les adresses restent X8...,
97 caracteres pour une adresse standard. Aucun mot invente n'est ajoute a la seed.

Avant de miner des fonds a conserver, verifier la restauration dans un nouveau
wallet de TEST sur le meme appareil :

```bash
bash scripts/restore-wallet-offline.sh restore-test
```

Saisir les mots au prompt prive du wallet. Ne jamais les publier. Relever `address`
et comparer exactement a l'adresse du premier wallet, puis `exit`. Ne pas supprimer
le wallet original. Ce test doit etre fait localement, pas avec le support Discord.

## B. Miner via le RPC restreint onion du noeud de test

Il n'est pas necessaire de telecharger toute la chaine dans ce mode. Il faut faire
confiance a ce daemon pour fournir le travail et accepter les blocs soumis.

**Session 1 - TOR** :

```bash
bash scripts/start-tor.sh
```

Attendre `Bootstrapped 100%`. Le SOCKS du kit ecoute sur 127.0.0.1:19050.
Laisser cette session ouverte.

**Session 2 - TUNNEL RPC TOR** :

```bash
bash scripts/start-rpc-tunnel.sh
```

Attendre `listening on ... 127.0.0.1:19090`. Laisser ouvert. Ce port est un tunnel
LOCAL vers le port restreint 19089 de l'onion ; ce n'est pas un RPC administratif.

**Session 3 - VERIFICATION PUIS MINAGE** :

```bash
bash scripts/check-rpc.sh
```

Attendre une hauteur et `status: OK`. Si le noeud est non synchronise/BUSY, il
faut attendre/diagnostiquer sa synchronisation ; ne pas contourner la validation.
Puis saisir cette commande en remplacant l'exemple par son adresse publique :

```bash
bash scripts/mine.sh VOTRE_ADRESSE_PUBLIQUE_AN0 2 remote
```

`VOTRE_ADRESSE_PUBLIQUE_AN0` n'est PAS une adresse reelle. Aucune adresse de
paiement n'est pre-remplie dans le kit : chacun utilise son propre wallet.
Verifier `new job`, `READY`, le hashrate et les soumissions acceptees. Plusieurs
`accepted` pour la meme hauteur ne prouvent pas autant de recompenses definitives.
La confirmation et la maturite se verifient dans le wallet et la chaine.

**Session 4 - WALLET / SOLDE** (une seule instance de ce wallet a la fois) :

```bash
bash scripts/open-wallet.sh test-wallet remote
```

Dans le wallet :

```text
set refresh-from-block-height 0
refresh
balance
show_transfers
```

Ce wallet considere explicitement le daemon comme non fiable, meme si le tunnel
est local. Le daemon peut tout de meme observer vos requetes de consultation.
Une recompense de minage n'est depensable qu'apres 60 blocs selon le code actuel.
Ne pas envoyer les seeds, mots de passe ou fichiers de wallet pour montrer le solde.

## C. Faire tourner son propre noeud qui verifie la chaine via Tor

Compiler d'abord `bash scripts/build.sh node` (ou all).
Garder **Session 1 - TOR**. Dans une session distincte :

**Session 5 - TUNNEL P2P TOR** :

```bash
bash scripts/start-p2p-tunnel.sh
```

**Session 6 - NOEUD LOCAL** :

```bash
bash scripts/start-node.sh
```

Le noeud contacte uniquement 127.0.0.1:19280, qui traverse Tor jusqu'au P2P onion.
Il lit/ecrit sa base locale, verifie les blocs et doit rejoindre la hauteur du
reseau. Dans sa console, `status` affiche hauteur, connexions et synchronisation.
L'adresse onion n'est pas passee directement a anonymous-inbound : dans cette
base Monero, la zone anonyme seule ne synchronise pas la blockchain. Le tunnel
TCP permet l'echange P2P normal a travers Tor, comme teste dans la conversation.

Pour consulter le wallet via SON propre noeud synchronise :

```bash
bash scripts/open-wallet.sh test-wallet node
```

Pour miner vers SON propre noeud avec XMRig :

```bash
bash scripts/mine.sh VOTRE_ADRESSE_PUBLIQUE_AN0 2 node
```

Ne pas miner simultanement avec le mineur integre et XMRig sur les memes ressources
sans intention explicite. Le premier noeud public reste necessaire tant qu'aucun
autre pair independant n'est disponible. Ce client n'est pas lui-meme annonce
comme noeud public entrant : heberger un nouveau service onion est une etape
operateur distincte, avec des cles et une configuration propres.

## Arret et redemarrage

- Dans le wallet/noeud : `exit`, attendre l'arret propre.
- Dans XMRig, socat ou Tor : Ctrl+C.
- Redemarrer Tor, puis les tunnels, puis le noeud et le mineur.
- Ne pas fermer le noeud qui sert d'autres personnes sans les prevenir.
- Garder la seed de sauvegarde ; ne pas effacer la base comme methode de depannage.

## Erreurs frequentes

- `[200~cmake` : caracteres parasites de collage, pas une erreur de CMake.
- Telechargement avec pourcentage qui augmente : il avance, ne pas l'interrompre.
- `Invalid wallet address` : verifier adresse complete, reseau et format X8.
- `no active pools` : interruption du chemin RPC ; verifier Tor, tunnel et daemon.
- `new job` seul : connexion au travail, pas preuve de calcul ; verifier READY/H/s.
- Monero affiche dans certains messages : texte amont conserve, pas connexion XMR
  si les scripts et parametres de cette chaine sont bien ceux utilises.

Pour un rapport de bug, indiquer OS, version du paquet et derniere erreur. Retirer
chemins nominatifs, adresses IP privees et autres metadonnees inutiles avant partage.
