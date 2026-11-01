> Repository update 2026-10-31: the fixed PoW shortcut at 202612 is now removed. Any statement below saying it is still present describes the previous snapshot. Full integration testing remains pending. See ../KNOWN-ISSUES.md.

# Controles executes sur le paquet assemble

- 13 tests de packaging et des scripts : reussis.
- Syntaxe Bash de tous les scripts : verifiee.
- Arguments de Tor, tunnels, noeud, wallet et mineur : verifies avec des commandes
  de substitution locales (aucun appel reseau dans ces tests).
- Nouveau wallet hors ligne, refus d'ecrasement, restauration interactive,
  consultation via daemon explicitement non fiable : parametres controles.
- Trait C++ std::make_unsigned et varints sur donnees publiques de test : compile
  et execute avec le compilateur C++ disponible. Ce n'est pas le serialiseur
  complet du wallet.
- Les fichiers de consensus listes dans PROVENANCE.json sont identiques aux
  sources recentes fournies. Aucune correction de consensus dans ce paquet.
- Scan des noms et motifs de cles/tokens connus : aucune correspondance avec
  les motifs controles ; aucun identifiant prive du proprietaire recherche.
- Aucun executable ELF/PE ni objet/bibliotheque compilee dans le paquet.

Le scan n'est pas une preuve de l'absence de tout secret. Les jeux de tests amont
peuvent contenir des donnees cryptographiques publiques connues.
La compilation complete, la restauration et les transferts de cette archive
assemblee n'ont pas ete executes ici. Les tests de packaging ne valent pas audit.
Les observations de fonctionnement rapporte par l'operateur sont distinguees
dans LIRE-EN-PREMIER.md. Lire les points critiques non resolus avant diffusion.
