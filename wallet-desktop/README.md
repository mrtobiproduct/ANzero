# ANzero Desktop — experimental v0.1

Local, non-custodial desktop interface for the wallet RPC built **from this ANzero repository**. It does not host accounts, ask a server to hold keys, start mining, or change consensus. No real-funds readiness is claimed.

## Included

- Create an English 25-word wallet; display the recovery words locally for backup.
- Open and restore existing ANzero wallets, with restore height and optional seed offset.
- Main-account balance, unlocked balance, address, copy and optional offline QR code.
- Manual synchronization, main-account transaction history (latest 500 entries).
- Exact 8-decimal amount handling. Validate address in the ANzero engine; prepare without relay; show the full destination, amount and actual fee before confirmation.
- Save/lock, configurable node, authenticated wallet RPC restricted to `127.0.0.1`.

## Requirements and launch

Python 3.10+ with Tkinter, plus the **ANzero** wallet RPC executable. A stock Monero binary is incompatible, even though the executable in this repository is still called `monero-wallet-rpc`. The UI does not verify the binary's provenance automatically: select the binary you built from the reviewed source. Do not select an executable supplied by a stranger.

### Ubuntu / WSL with graphical support

Follow `../docs/BUILD.md` to install build dependencies. From the repository root:

```bash
bash scripts/build.sh wallet
cmake --build build/native --target wallet_rpc_server --parallel 1
sudo apt-get install python3-tk
python3 wallet-desktop/app.py
```

WSL needs a graphical environment such as WSLg. This is a Linux GUI in WSL, not a native Windows installer. This environment has not been used to validate WSLg compatibility.

### Downloadable Linux test build

A compiled generic-x86-64 backend and the Python interface are available as the `ANzero-desktop-linux-experimental` artifact of the [validated build](https://github.com/mrtobiproduct/ANzero/actions/runs/41332697288). GitHub login/access to this private repository is required. Artifacts expire after 14 days; source builds remain available.

Extract the entire archive, preserving its `wallet-desktop/` and `build/native/bin/` folders. This binary was built on Ubuntu 24.04; use that environment or compile locally if your distribution is older/incompatible. Linux runtime dependencies include Tkinter, Boost 1.83, HIDAPI/libusb, libsodium, libunbound, OpenSSL and readline. The dependency installation in `../docs/BUILD.md` covers these. After extraction:

```bash
chmod +x build/native/bin/monero-wallet-rpc
python3 wallet-desktop/app.py
```

The default backend path is detected automatically in this layout. Tor/node connectivity is still configured separately. This is an experimental Linux package, not a Windows executable or an independently audited release.

### Native Windows

Install Python including Tcl/Tk, then double-click `start-wallet.cmd`. Select a **native Windows ANzero wallet RPC `.exe`**. A Linux binary from WSL cannot be selected here. A native backend `.exe` and a bundled Windows installer are **not supplied or validated** in v0.1. Use the WSL GUI path if you only have a Linux backend.

### Optional QR code

Using the same Python interpreter that launches the app:

```bash
python3 -m pip install -r wallet-desktop/requirements-qr.txt
```

On native Windows replace `python3` with `py -3`. Copying the address works without this dependency. QR contents are the plain public ANzero address; no external QR service is used.

## First use

1. In Connexion, choose your ANzero RPC binary and wallet directory. Existing kit wallets are normally under `~/.local/share/anzero/wallets` in the same OS environment.
2. Choose `127.0.0.1:19090` for the kit's Tor tunnel, or `127.0.0.1:19181` for its local node. Start Tor and the tunnel separately according to `../docs/DEMARRAGE.md`; this UI does not start them. You can use another explicit node endpoint. No community node availability is guaranteed.
3. Start the engine. In Portefeuille, create, open, or restore a **test wallet**. Do not open the same files simultaneously in the CLI and GUI. Start with a new name to avoid overwriting anything.
4. For a new wallet, privately write down the 25 words. The UI does not copy the seed to the clipboard or write its own seed file. Verify restoration in a separate test wallet before relying on it.
5. Apply the node and synchronize. If synchronization fails, the displayed balance is stale; it is not evidence of a zero balance. Node timeouts may leave synchronization still running in the engine: wait and refresh, rather than repeatedly restarting.
6. Test receipt, maturity, preparation, cancellation, actual sending, restart and restoration with test coins on the real ANzero network.

Addresses retain the existing X8… standard format. The engine validates addresses and network, not a hard-coded display prefix. Never import a Monero seed into an untrusted fork wallet.

## Security and behavior

The app owns one child RPC process. It uses an ephemeral random Digest credential, a private temporary config file and a random loopback port. It does not disable RPC authentication, inherit HTTP proxies for wallet RPC, follow wallet RPC redirects, store wallet passwords in command-line arguments, or automatically retry a confirmed payment. Node connections are explicitly untrusted; HTTPS certificate verification is not disabled. For `.onion` nodes, use the kit's local tunnel; direct Tor management is not implemented here.

Wallet seeds, passwords and transaction metadata still pass through process memory. Python/Tk cannot guarantee zeroization; this interface does not protect against malware, a compromised OS, swap, screen recording or clipboard monitoring. Existing directory permissions/Windows ACLs are not repaired by the app. Protect your user account and backups. The native engine writes its own encrypted wallet files and temporary diagnostic log; normal shutdown removes the temporary engine directory. A crash may leave temporary files to inspect privately.

The node can observe requests and may lie about chain state. A remote node is not a custody provider. The app does not independently verify that an endpoint is on your intended chain beyond the ANzero engine's checks. A fresh refresh height is not a guarantee that the network tip is honest or final.

On relay interruption, **check history and the prepared transaction's status before another payment**. The app consumes its pending-send state before requesting relay, so double confirmation cannot automatically resend it. Cancelling preparation never calls `relay_tx`.

## Validation

```bash
python3 -m unittest discover -s wallet-desktop/tests -v
```

Validation on GitHub Ubuntu 24.04: 20 unit/transport/process tests and four real-Tk smoke tests passed. The real ANzero RPC compiled successfully with `ARCH=default`; the offline create/25-word restore/wrong-password/reopen test also passed. GUI screenshots were inspected. These tests do **not** validate real transfers, network consensus, Windows builds or anonymity. On a local machine without a display or backend, the corresponding tests are explicitly skipped.

To run the optional real-engine test after compiling:

```bash
ANZERO_RPC_BINARY="$PWD/build/native/bin/monero-wallet-rpc" python3 -m unittest discover -s wallet-desktop/tests -v
```

This creates temporary **empty test wallets**, checks wrong-password rejection, 25-word recovery, matching addresses, persistence and reopening. It does not use your personal wallet or transfer funds. Linux CI runs the UI smoke tests under Xvfb; its backend job builds the real RPC and runs the recovery test. Consult the actual CI result before claiming these pass.

## Remaining before a release

- Validate GUI and backend behavior on additional supported OSes, especially Windows and WSLg.
- Test two independently operated nodes, actual funds/fees, cancellation, insufficient decoys, immature mining rewards, outages and restart.
- Package/sign native executables, review dependencies and binary provenance.
- Revisit backups UX, auto-lock, seed redisplay with reauthentication, account management, subaddress creation and automated Tor lifecycle.
- Complete the blockchain tests in `../KNOWN-ISSUES.md`. This interface is not an audit of the underlying fork.
