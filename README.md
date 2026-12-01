# ANzero · AN0

Experimental confidential-payment blockchain derived from Monero, with CPU mining through RandomX and a capped emission schedule. Not affiliated with the Monero project.

**Experimental software — not independently audited. No guaranteed anonymity, market price or mining income.**

## Node and wallet

This repository contains the daemon, command-line wallet and wallet RPC source. Wallet keys are generated locally. Existing addresses use X8… and the historical 25-word mnemonic. A graphical wallet and the experimental ANzero address prefix are not included.

| Setting | Configured value |
|---|---|
| Block target | 120 seconds |
| Initial reward | 10 AN0 plus fees |
| Halving interval | 1,050,000 blocks |
| Supply cap | 21 million AN0 |
| Decimals | 8 |

Private mining preceded public access. Its exact allocation must be measured and disclosed; this is not a claim of a launch without prior allocation.

## Build

Read [dependencies and compilation](docs/BUILD.md). In Bash under Ubuntu/WSL or Termux, from this repository:

```bash
bash scripts/build.sh all
```

Use `wallet` or `node` instead of `all` to build one component. XMRig is separate software and is not bundled.

## Start

Follow [numbered sessions: wallet, Tor, mining and node](docs/DEMARRAGE.md). Create a test wallet offline, back up its words privately and test restoration before relying on it. Never send your seed or .keys file to support.

The default Tor SOCKS port in this kit is 19050, not older development ports 9050/9052. The public onion endpoint is a best-effort bootstrap service, not guaranteed hosting. Administrative RPC remains local. A participant node validates independently but requires an additional operator setup to accept inbound onion peers.

## AN0 Punks

The sealed catalog is active. The original Punks #0002, #0003 and #0004 are
preserved. The other 125 IDs have new private visuals revealed after a
confirmed mint. [Sealed mint guide](extras/punks/SEALED.md) · [Active public manifest](extras/punks/active-sealed.json)

## Validation status

The unconditional fixed PoW hash at height 202612 has been removed. The corrected daemon was compiled by the operator on Ubuntu WSL; two local nodes connected via Tor and reported the same height 6727 and tip hash, with subsequent chain progress. This is an operator-reported operational test, not independent audit evidence.

Real RandomX boundary tests at 202611/202612/202613, invalid-block rejection, batch sync and reorganizations at that boundary remain outstanding. Wallet creation/mining/transfers have been observed in development, but full restoration and cross-platform regression coverage remain incomplete. See [known issues](KNOWN-ISSUES.md).

## Checks

```bash
python3 scripts/verify-package.py
python3 tests/test_package.py
```

These are packaging/script checks, not full consensus validation. Historical test fixtures are incomplete. Do not infer that the complete upstream test suite passes.

## License and provenance

[License](LICENSE). Preserve all upstream copyright notices and dependency licenses. Sources are assembled from the project's previously distributed source snapshot, with the PoW correction and Boost/Clang compatibility change. See [provenance](PROVENANCE.md).
