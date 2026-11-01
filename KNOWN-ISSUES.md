# Known issues / problèmes ouverts

- PoW 202612: fixed-hash shortcut removed; full boundary, invalid-PoW and reorganization integration tests pending.
- Emission and halving tests inherited from Monero require adaptation and boundary coverage.
- Historical tests/data fixtures were excluded; full upstream tests are incomplete.
- Wallet restore, serialization, fees and subaddress regression tests need cross-platform coverage.
- Remaining Monero labels, seed lists, update suggestions and historical height assumptions require review. Use the explicit network options in the supplied scripts.
- Two nodes on one machine are not two independent operators. Low hashrate, outages and reorganizations remain substantial risks.
- Private-mining allocation is not yet independently measured or disclosed.
- No native NFT/inscription protocol, GUI wallet, exchange integration or multi-chain support is supplied.
