# ISEE induction CDF diagnostic (#50)

Private, bounded research canary for recent ELF records, not an accepted
Schumann mode estimator or an operational collector.

Source: [ISEE magnetometer network](https://stdb2.isee.nagoya-u.ac.jp/magne/magne_stations.html),
[ERG-SC ground data](https://ergsc.isee.nagoya-u.ac.jp/data_info/ground.shtml.en),
Shiokawa et al., doi:10.5047/eps.2010.05.003.
Follow the CDF Rules_of_use, including contacting the PI before using the
data for publication or presentation. Do not publish the diagnostic JSON,
source files or derived spectra in the public repository.

Use a disposable CPython 3.12/3.13 Linux x86_64 environment. Install the
locked wheels with `python -m pip install --require-hashes --only-binary=:all: -r requirements.txt`.
From this directory:

```sh
python -m unittest -v test_reader
python reader.py ath 2026-12-11T23:00:00+00:00
```

One explicit station/hour per invocation, fixed official HTTPS URL, no
redirects, 15 s timeout, 8 MiB compressed response cap, bounded CDF
variable shapes. The CDF is removed on exit; JSON is stdout only. Keep
any retained spectra in the approved private research storage. No
automated schedule or historical bulk read.

## Method and limitations

- Verify station, nominal hour, TT2000 epochs, 64 Hz cadence, H/D/Z labels,
  voltage and calibration units. Use H/D only; missing Z is not zero.
- Split into nonoverlapping 20 s windows. A window is eligible only when
  all internal timestamp increments are exactly 15,625,000 ns and the
  selected voltage channel is finite and non-fill. Exact-grid windows must
  also follow the last admitted time interval without overlap or reversal;
  forward gaps are allowed. No repeated interval counts twice. All epoch
  extrema must remain inside the nominal hour with the documented 60 s
  endpoint tolerance. No cross-window FFT.
- Remove each window mean, Hann taper, average one-sided periodograms
  with density normalization. Inspect 6–25 Hz only, dividing voltage
  power by interpolated squared positive sensitivity (V/nT). No
  extrapolation. This is a provisional amplitude correction, not a
  certified instrument calibration. Phase is not corrected; no
  cross-channel phase analysis.
- Fewer than 10 eligible windows per channel yields insufficient support,
  not a spectrum or zero. The threshold is a pilot engineering choice,
  not a statistical guarantee of precision.
- Uniform timestamps are a conservative acceptance test, not proof of
  physical sample-clock accuracy. Missing windows can bias estimates.
  No resampling, local interference removal, impulsive-noise rejection,
  Lorentzian fitting, parameter uncertainty, or identification of modes.
- Method precedent: Sierra Nevada ELF processing
  [processing programs](https://www.sciencedirect.com/science/article/pii/S0098300422001030)
  and doi:10.1029/2018JD029462. Their full calibration,
  interference rejection and mode fitting are not implemented here.

Synthetic tests cover exact-grid sine spectra and normalization,
per-channel missingness, clock discontinuities, inadequate support,
invalid calibration and shape. A real-source canary is kept separate
from deterministic tests. #50 records engineering acceptance and
publication-lag evidence; no scientific inference or cross-domain
association from a single hour.
