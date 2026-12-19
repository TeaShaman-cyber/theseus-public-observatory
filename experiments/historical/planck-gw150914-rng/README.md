# Planck SMICA and GW150914 waveform, sensitivity to the phase generator

Follow-up to [the primary test in #125](https://github.com/TeaShaman-cyber/theseus-public-observatory/issues/125#issuecomment-7874320909) on 2026-12-19. See [the original Russian notes](README.txt) and [full output](comparison.txt).

We kept the six inpainted temperature rings and the numerical-relativity waveform fixed. Each trial rotates modes 2 through 120 by a common phase per mode across the six rings. The observed maximum was 3.905017819313678. Each row counts trials out of 1,999 with a maximum at least that large.

| Phase source | Hits | (hits + 1) / 2,000 |
| --- | ---: | ---: |
| PCG64, seed 20261219 | 797 | 0.3990 |
| Same stream rounded to 32-bit bin centers | 797 | 0.3990 |
| PCG64, seed 20261220 | 752 | 0.3765 |
| Philox, seed 20261219 | 776 | 0.3885 |
| MT19937, seed 20261219 | 793 | 0.3970 |
| LfD, archived draw | 802 | 0.4015 |

The observed maximum was common under each tested phase randomization. The rounding control reuses the first draw. These runs cannot identify the physical origin of the sky fluctuations or certify the randomness of a source.

## Evidence

[SHA256SUMS](SHA256SUMS) covers all six original files, preserved byte for byte from `Theseus-Planck-RNG.zip` (SHA-256 `d7b1218970f91522ef25d7a6111e13642c4ff6907f4b55d81556f225d8f732db`).
[sample.bin](sample.bin) contains the 951,524 decoded bytes from [LfD](https://www.lfdr.de/QRNG/). Hardware provenance is the provider's statement and has no independent attestation here. Reuse this draw. A fresh request changes the experiment.

[fetch.py](fetch.py) retrieves about 84 MB from NASA/IPAC IRSA and GWOSC. [reference](reference) binds each input name to its offset (or None for the full waveform), length and SHA-256. The full Planck map is unnecessary.

## Replay

Run the following from this directory in Bash on Linux x86-64 with Python 3.12.3, pip, NumPy 1.26.4, SciPy 1.11.4 and curl. The pinned HEALPix wheel provides the compiled coordinate check. The temporary directory keeps downloaded files outside the checkout.

```bash
(
  set -euo pipefail
  sha256sum -c SHA256SUMS
  work=$(mktemp -d)
  trap 'rm -rf "$work"' EXIT
  cp fetch.py compare.py reference sample.bin comparison.txt "$work/"
  cd "$work"
  export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONOPTIMIZE=0
  python3 -m pip install --target validation --only-binary=:all: --no-deps astropy-healpix==1.0.3
  python3 fetch.py > observed
  diff -u <(LC_ALL=C sort reference) <(LC_ALL=C sort observed)
  PYTHONPATH=validation/astropy_healpix python3 compare.py > replay.txt
  diff -u comparison.txt replay.txt
)
```

The input manifest is sorted for comparison because the downloads run concurrently. Inspect any output differences before interpreting results on another platform.
