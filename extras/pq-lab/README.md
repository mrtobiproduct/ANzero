# ANzero-PQ-Lab — experiment 001
Research only. No wallet, network, consensus or mainnet integration. No real funds or keys are used. OpenSSL >=3.5 default provider; implementation version printed at runtime. Not a FIPS module certification claim.
 
## Run (Linux/WSL, or ARM64 with a C++17 compiler, pkg-config and OpenSSL >=3.5 headers/library)
From repository root:
```bash
cd extras/pq-lab
pkg-config --atleast-version=3.5 openssl || exit 1
g++ -std=c++17 -O2 -Wall -Wextra -Werror pq_lab.cpp $(pkg-config --cflags --libs openssl) -o pq_lab
set -o pipefail
./pq_lab 100 3 | tee results-local.csv
```
The first argument is repetitions for each ML algorithm; second is repetitions for SLH. One warmup per algorithm is excluded. Only process exit 0 plus all five PASS rows constitutes a successful run. Keys are ephemeral. Raw public keys are exported/imported; tests check successful signing/verification, altered signature/message and wrong key rejection; KEM tests check equal 32-byte secrets and differing secrets for altered ciphertext/wrong key (implicit rejection, not explicit error). Negative tests are not timed. Keygen timing includes EVP allocation; encapsulation timing excludes context setup and output allocation, while decapsulation/sign/verify include their context initialization. Timings are means, not latency percentiles. No constant-time or independent KAT/ACVP validation yet.

## Measured 2026-12-08
AMD EPYC 9V74 x86_64 virtual environment, g++ -O2, runtime OpenSSL 3.5.5 (pkg-config reported 3.5.7 headers/package, so dependency pin and environment reproducibility remain open). First 30-each run hit timeout; 3-each exploratory run completed, then 100 fast / 3 slow completed. Results below are the latter run, microseconds, not mobile performance.

| Algorithm | n | Public key bytes | Ciphertext/signature bytes | Keygen us | Encap/sign us | Decap/verify us | Status |
|---|---:|---:|---:|---:|---:|---:|---|
| ML-KEM-768 |100|1184|1088|45.5088|33.1144|49.2816|PASS|
| ML-KEM-1024 |100|1568|1568|66.0474|45.2379|63.3565|PASS|
| ML-DSA-65 |100|1952|3309|182.017|931.718|180.335|PASS|
| ML-DSA-87 |100|2592|4627|251.825|1153.91|286.852|PASS|
| SLH-DSA-SHAKE-256s |3|64|29792|101862|1218730|1708.59|PASS|

## Next gates
Pin matching OpenSSL runtime and headers; add official NIST ACVP vectors and malformed length tests, more robust statistics, ARM64/older x86 measurements, memory profiling and independent review. Compare private recipient mechanisms and anonymous authorization proofs before integrating any primitive. ML-DSA is not a CLSAG replacement; ML-KEM is not a complete stealth address scheme. SLH-DSA is a candidate for infrequent release signatures, not selected for transfers. No change to emission/PoW/chain.

References: https://docs.openssl.org/3.5/man7/ ; https://github.com/usnistgov/ACVP-Server/tree/master/gen-val/json-files ; ../../docs/AN0-PQ-001.md .
