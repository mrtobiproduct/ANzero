> Repository update 2026-10-31: the fixed PoW shortcut at 202612 is now removed. Any statement below saying it is still present describes the previous snapshot. Full integration testing remains pending. See ../KNOWN-ISSUES.md.

# Audit, limites et conditions d'usage

## Points ouverts - ne pas annoncer « sans faille »

1. **CRITIQUE : hauteur 202612.** src/cryptonote_core/cryptonote_tx_utils.cpp
   retourne encore un hash PoW historique fixe. Aucun correctif de consensus
   n'a ete introduit dans ce paquet. Il faut analyser le comportement sur chaine
   principale, alternatives, sync par lots et reorgs, puis coordonner une mise a
   jour et une hauteur d'activation. Le reseau etant public, ne pas changer cela
   unilateralement. Ne pas attendre cette hauteur pour traiter le sujet.
2. Tests de recompense : des appels et attentes Monero anciens restent a adapter
   au fork. Les transferts manuels et le build ne prouvent pas que les tests passent.
3. Fixtures historiques manquantes : tests/data est exclu de ce paquet. Des cles
   TLS/fixtures publiques attendues par les tests ne sont pas toutes disponibles.
   Remplacer/restaurer des fixtures de TEST documentees, jamais des wallets personnels.
4. Anciennes hypotheses de hauteur, reorgs, adresses DNS/OpenAlias et seeds
   Tor/I2P Monero subsistent. Les scripts forcent un pair local explicite,
   desactivent les checkpoints DNS et les mises a jour automatiques. Ne pas lancer
   le daemon sans examiner ses options par defaut et son environnement.
5. Rebranding incomplet : affichages, URI, donations, exemples, anciens services
   et suggestions de mises a jour upstream ne sont pas tous adaptes. Une mise a
   jour Monero generique n'est pas une mise a jour AN0.
6. Confidentialite des logs et des fichiers p2pstate a examiner. La presence de
   RingCT/CLSAG/Bulletproofs+ ne prouve pas un anonymat comparable au reseau Monero.
7. Faible hashrate, peu d'utilisateurs et entree reseau unique : reorganisations,
   observation et indisponibilite restent des risques substantiels.
8. Le correctif de compilation std::make_unsigned a permis le build rapporte
   sur Redmi. Il reste a valider les serialisations/restaurations/transferts sur
   les plateformes supportees avant de recommander des fonds a conserver.

## Tests a faire avant diffusion large

- Compiler daemon, CLI et wallet RPC depuis ce paquet sur une machine propre.
- Deux noeuds independants depuis des reseaux distincts se synchronisent via Tor.
- Produire un bloc et confirmer qu'il figure dans la chaine retenue des deux noeuds.
- Creer/restaurer un wallet de TEST localement ; meme adresse, meme solde.
- Recevoir apres maturite, envoyer, verifier frais, sous-adresses et redemarrage.
- Verifier que les methodes administratives sont rejetees sur le RPC restreint.
- Inventorier les ecoutes IPv4/IPv6 et les connexions annexes, pas seulement Tor.
- Mesurer et declarer les coins mines avant l'ouverture publique.

## Portee de Tor

Le Tor client + tunnel fourni masque normalement l'IP du participant a l'operateur
onion. Il ne garantit pas l'anonymat de l'appareil ou du fournisseur d'acces.
Les telechargements/maj et les connexions annexes de logiciels tiers, dont les
mecanismes de donation du mineur, ne passent pas automatiquement par ces tunnels.
Les scripts n'installent pas de regles de pare-feu d'egress ni d'isolation LAN.
Ils n'ouvrent aucun port de box et limitent les ecoutes qu'ils configurent a IPv4
loopback. La securite effective de l'OS et de tout autre processus reste a verifier.

## Ce que les controles de packaging prouvent

Comparaison des fichiers de consensus a l'archive source recente, absence des
fichiers personnels connus et des secrets par motifs detectables, integrite des
fichiers distribues, syntaxe/tests des scripts. Un scan ne prouve pas l'absence
de toute donnee sensible ou de toute vulnerabilite. Les tests de scripts utilisent
des substituts de commandes pour examiner les arguments, pas des noeuds Tor reels.
L'empreinte SHA256SUMS detecte des changements seulement si la reference est fiable ;
ce n'est ni une signature d'editeur ni un audit.
