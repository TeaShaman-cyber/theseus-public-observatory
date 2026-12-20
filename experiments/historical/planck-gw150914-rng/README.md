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

## Relative rotations of the Planck rings

[Protocol before the new statistic](https://github.com/TeaShaman-cyber/theseus-public-observatory/issues/125#issuecomment-7875376846) · [Results](rotations.txt) · [Code](rotations.py) · [Checks](test_rotations.py)

This exploratory follow-up asks whether the rings line up at the same Galactic longitude. It does not use a GW waveform as a filter. The original common-phase test preserved pairwise cross spectra and thus preserved the very alignment tested here.

After centering and normalizing each ring, take the mean of the six within-pole pair correlations at zero lag. Independently rotate each ring by a whole number of longitude bins. A common rotation per pole cancels, leaving 512² settings at each pole. For shifts i and j of rings B and C relative to A, the sum is AB(i) + AC(j) + BC(j−i), with circular indices. Sort the southern sums once and count the qualifying partners of each northern sum by binary search. Include the observed setting and ties within 1e-12 in mean correlation. This exhausts the discrete reference set without drawing random shifts.

**Primary result.** Mean correlation 0.05928. Of 68,719,476,736 settings, 6,946,223,405 reached or exceeded it (10.1081%). The non-inpainted field gave 10.1881%. These are fractions under independent rotation, not estimates of how often the universe produces this pattern. Rotations also disrupt ordinary angular correlations. This is not a test against simulated CMB skies.

**Sensitivity.** The planned N256 exclusion reduced the fraction to 4.27%. Its two pair correlations were −0.00671 and −0.02528. Removing the ring also changes the relative weight of the two poles. The [post hoc six omissions](https://github.com/TeaShaman-cyber/theseus-public-observatory/issues/125#issuecomment-7875404425) span 4.27% to 25.23%. The Bonferroni-adjusted minimum for those six alone is 25.63%. The [local diagnostic](https://github.com/TeaShaman-cyber/theseus-public-observatory/issues/125#issuecomment-7875417702) retains all rings and replaces just the six flagged samples by periodic linear interpolation before the FFT. This yields 10.69% (11.20% without inpainting). It does not recover the true missing temperatures. The band splits are descriptive only.

Tests include direct shifted dot products, small-grid enumeration, common rotation invariance, an all-ties control, an aligned control, a file swap and an optimized interpreter. Only the small synthetic test fixture uses a seeded generator. The historical replay verifies the old RNG output before providing spectra to the new calculation.

## Gaussian sky comparison

[ΛCDM reference, method and results](LCDM.md). To include this additional simulation, run `export RUN_LCDM=1` before the replay block. The ordinary replay is unchanged.

## Prediction across poles

[Cross-band transfer, results and controls](CROSSBAND.md). To include the forecast checks and simulated skies, run `export RUN_CROSSBAND=1` before the replay. This can run independently of the full RUN_LCDM simulation.

## Frozen target experiment

[Paired JEPA forecasts, controls and separate CPU replay](FROZEN.md) compare the same learned targets with and without a penalty on predictor dispersion.

[Amplitude ceilings](AMPLITUDE.md) measure how much rescaling alone could recover with access to the held answers.

## Probability forecasts

[Cross-pole probability forecasts](CHANCES.md) test changes in fine amplitude distributions at four thresholds, including a control with equal expected power.

## Replay

Use this entry point instead of the archived standalone instructions in README.txt. The historical compare.py checks digest membership only and relies on Python assertions. The wrapper refuses optimized Python, verifies each payload against its specific pinned name and size before parsing, and checks the original output byte for byte. The six archived files remain unchanged.

Run the following from this directory in Bash on Linux x86-64 with Python 3.12.3, pip, NumPy 1.26.4, SciPy 1.11.4 and [curl 8.4.0 or newer](https://curl.se/docs/manpage.html#--max-filesize) for streaming size limits. The pinned HEALPix wheel provides the compiled coordinate check. The temporary directory keeps downloaded files outside the checkout.

```bash
(
  set -euo pipefail
  python3 - <<'PYTHON'
import re
import subprocess

line = subprocess.check_output(["curl", "--version"], text=True).splitlines()[0]
for component in ("curl ", "libcurl/"):
    match = re.search(r"\b" + component + r"(\d+)\.(\d+)\.(\d+)\b", line)
    if not match or tuple(map(int, match.groups())) < (8, 4, 0):
        raise SystemExit("Replay requires curl and libcurl >= 8.4.0")
PYTHON
  sha256sum -c SHA256SUMS
  work=$(mktemp -d)
  trap 'rm -rf "$work"' EXIT
  cp fetch.py compare.py reference sample.bin comparison.txt "$work/"
  cp rotations.py test_rotations.py rotations.txt "$work/"
  if [[ ${RUN_LCDM:-0} == 1 ]]; then
    cp lcdm.py test_lcdm.py lcdm.txt "$work/"
  fi
  if [[ ${RUN_CROSSBAND:-0} == 1 ]]; then
    cp lcdm.py crossband.py test_crossband.py crossband.txt "$work/"
  fi
  if [[ ${RUN_CHANCES:-0} == 1 ]]; then
    cp lcdm.py crossband.py test_crossband.py chances.py test_chances.py chances.txt "$work/"
  fi
  cd "$work"
  export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONOPTIMIZE=0
  python3 -m pip install --target validation --only-binary=:all: --no-deps astropy-healpix==1.0.3
  python3 fetch.py > observed
  diff -u <(LC_ALL=C sort reference) <(LC_ALL=C sort observed)
  export PYTHONPATH=validation/astropy_healpix
  python3 -m unittest -v test_rotations
  if [[ ${RUN_CHANCES:-0} == 1 ]]; then
    python3 -m unittest -v test_crossband test_chances
    python3 chances.py > probabilities.txt
    diff -u chances.txt probabilities.txt
  fi
  python3 rotations.py > replay.txt
  diff -u rotations.txt replay.txt
  if [[ ${RUN_LCDM:-0} == 1 ]]; then
    python3 -m unittest -v test_lcdm
    python3 lcdm.py > simulated.txt
    diff -u lcdm.txt simulated.txt
  fi
  if [[ ${RUN_CROSSBAND:-0} == 1 ]]; then
    python3 -m unittest -v test_crossband
    python3 crossband.py > transfer.txt
    diff -u crossband.txt transfer.txt
  fi
)
```

The input manifest is sorted for comparison because the downloads run concurrently. Inspect any output differences before interpreting results on another platform.
