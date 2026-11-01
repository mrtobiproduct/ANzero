> Repository update 2026-10-31: the fixed PoW shortcut at 202612 is now removed. Any statement below saying it is still present describes the previous snapshot. Full integration testing remains pending. See ../KNOWN-ISSUES.md.

# Configuration et separation des donnees

Les defauts publics sont dans scripts/common.sh et config/public.env.example.
Pour modifier les ports ou le point d'entree, copier l'exemple vers
config/public.env et l'editer AVANT de demarrer les scripts. Le fichier est
source par Bash : n'utiliser qu'un fichier de confiance, jamais un contenu
fourni par un tiers non verifie. Il ne doit contenir que des parametres publics.

Ports du kit (sur l'appareil du participant) :

| Usage | Ecoute locale | Destination |
|---|---|---|
| Tor SOCKS | 127.0.0.1:19050 | reseau Tor |
| Tunnel RPC | 127.0.0.1:19090 | onion:19089 restreint |
| Tunnel P2P | 127.0.0.1:19280 | onion:19080 |
| Noeud local P2P | 127.0.0.1:19180 | pair unique : tunnel P2P |
| Noeud local RPC | 127.0.0.1:19181 | wallet/mineur de cet appareil |

Attention : dans les anciennes sessions du fondateur, 19090 sur le PC sert
provisoirement des fichiers, et 19090 sur le Redmi est le tunnel RPC. Les ports
sont sur des machines differentes. Le nouveau kit ne demarre aucun serveur de
sources ; il n'expose pas de fichiers locaux.

Donnees creees, hors du paquet :

- ~/.local/share/anzero/wallets/ : cles chiffrees/cache/logs prives du wallet.
- ~/.local/share/anzero/node/ : chaine et etat du nouveau noeud.
- ~/.local/share/anzero/tor-client/ : etat du Tor client.

Ne pas placer ces donnees dans un depot Git ou dans un ZIP de sources.
Le mode offline du wallet interdit la connexion au daemon ; il ne deconnecte
pas tout le telephone d'Internet et ne protege pas d'un appareil compromis.
Pour une generation physiquement deconnectee, couper les reseaux de l'appareil
pendant cette etape puis les reactiver apres sauvegarde. Ne pas oublier que
les sessions Tor devront alors se reconnecter.

Variables optionnelles (pour utilisateur avance) : AN0_STATE_HOME, AN0_BUILD_DIR,
AN0_WALLET_BIN, AN0_DAEMON_BIN, XMRIG_BIN, AN0_BUILD_JOBS. Utiliser uniquement des
chemins de confiance. Aucun mot de passe ni seed ne doit etre une variable env.
Ne pas utiliser sudo pour les scripts, sauf installation systeme des dependances.
