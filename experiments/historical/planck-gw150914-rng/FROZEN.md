# Forecast dispersion with a fixed target encoder

[Protocol #135](https://github.com/TeaShaman-cyber/theseus-public-observatory/issues/135) · [Earlier pilot](https://github.com/TeaShaman-cyber/theseus-public-observatory/issues/134) · [Run output](frozen.txt) · [Per-fold sums](frozen.csv)

Removing the predictor penalty reduced error and variation on both Planck poles and in 199/199 fresh Gaussian skies. This exceeds the planned 180/199 threshold. It **did not** establish cross-scale prediction on Planck. Plain MSE lost to the training mean at both poles. 129/199 reference skies reached at least its pooled gain (plus-one upper tail 0.65).

| Pooled squared error, training mean = 100 | BCS | Plain MSE | Direct ridge |
| --- | ---: | ---: | ---: |
| Planck | 190.88 | 111.43 | 102.20 |
| Gaussian median | 202.14 | 110.03 | 105.40 |
| Quadratic median | 194.15 | 94.69 | 77.20 |

On Planck the variation fell from 97.61 to 11.64 on this scale. The full forecast energy fell by 86.06 points while twice the inner product fell by 6.61. Thus reducing the size of the forecasts accounted for the 79.45 point improvement, even as their alignment term got smaller. This isolates an effect of the training objective for this architecture, loss weight, initialization and short training schedule. It does not show that the learned representation is optimal, that all JEPA predictors behave this way or that an absence of coupling has been established.

With a planted quadratic dependence, plain MSE beat the mean on 26 of 32 skies pooled and on 21 at both poles. BCS did so on none. Ridge beat the mean on all 32 at both poles. Its squared features suit this injection by construction. These counts measure sign of gain, not statistical significance per sky. All three methods beat the mean at both poles on all 32 shared-input controls. No target collapse flags occurred.

## Design

[The pilot](pilot.py) is the exact Python block from [#134](https://github.com/TeaShaman-cyber/theseus-public-observatory/issues/134#issuecomment-7878295262) (SHA-256 `f4428e8e1c0ad7a6a6ee2c6bd19bc27dee7dcc34a55d560a605a401c0efd4b7d`). [The paired experiment](frozen.py) calls its original fold once per direction. The two small networks see the same training pole only. After that fit we keep the four-dimensional targets from the fine encoder fixed and discard the original predictions. We only use held-out targets for scoring.

For each pole swap, start two fresh coarse predictors with the same weights (seed 135), optimizer and data. One uses the [Meta FAIR EB-JEPA BCS objective](https://github.com/facebookresearch/eb_jepa/blob/966e61e9285b3a876f49b9774e9720d9a99a7925/eb_jepa/losses.py#L377) with 8 slices and weight 10. The other takes just its squared error term. With targets fixed, their contribution to the regularizer has zero gradient with respect to the predictor. Each fit takes 48 full-batch Adam updates at 0.02. Ridge uses the pilot's penalty of 0.05 on coarse values and squares. These are our two-branch adaptations. None is a pretrained video model.

Use the [previous ring construction](CROSSBAND.md), 64 patch centers every eight positions per ring, nine circular samples with strides four and one for low and high respectively. The 192 training patches overlap. The independent units for calibration are whole simulated skies, with both directions and the full covariance retained. Use 199 signal-only Gaussian draws (PCG64 seed 13501), then the same 32 new draws (seed 13502) for each diagnostic. Quadratic adds 1.5 times the projection of low squared onto modes 21–120 to high. Shared passes identical low patches to both branches, a deliberately easy check.

For each held pole subtract the training mean embedding from both target and forecast. Baseline is the sum of squared targets. Error equals baseline plus forecast energy minus twice the inner product of target and forecast. Variation subtracts the forecast's own held-pole mean before summing its squares, for reporting only. Pool sums across poles before dividing by baseline. In the console the four pooled columns are relative error, variation, energy and twice the inner product. The paired columns are BCS minus plain MSE. CSV spread and rank describe the training targets, repeated across methods. Flag a sky if either training spread falls below 0.05 or covariance participation ratio below 1.2. No samples excluded.

## CPU replay

Start in this folder with the [existing Linux replay environment](README.md#replay) and CPU PyTorch 2.10.0 installed. For CPython 3.12 on Linux x86-64, use an isolated environment with NumPy 1.26.4 and SciPy 1.11.4 and install the CPU wheel with `python3 -m pip install 'https://download-r2.pytorch.org/whl/cpu/torch-2.10.0%2Bcpu-cp312-cp312-manylinux_2_28_x86_64.whl#sha256=ee40b8a4b4b2cf0670c6fd4f35a7ef23871af956fecb238fbf5da15a72650b1d'`. The unmodified loss file is downloaded from an immutable revision under [Apache 2.0](https://github.com/facebookresearch/eb_jepa/blob/966e61e9285b3a876f49b9774e9720d9a99a7925/LICENSE.md) and verified before import. The default Observatory checks do not install PyTorch or execute this opt-in experiment. Compare numerical differences before interpreting results on another platform.

```bash
(
  set -euo pipefail
  src=$PWD
  sha256sum -c SHA256SUMS
  work=$(mktemp -d)
  trap 'rm -rf "$work"' EXIT
  cp compare.py comparison.txt sample.bin reference fetch.py rotations.py lcdm.py crossband.py test_crossband.py pilot.py frozen.py test_frozen.py "$work/"
  cd "$work"
  export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONOPTIMIZE=0
  python3 -m pip install --no-cache-dir --target validation --only-binary=:all: --no-deps astropy-healpix==1.0.3
  export PYTHONPATH="$work/validation/astropy_healpix${PYTHONPATH:+:$PYTHONPATH}"
  curl -fsSL --max-time 45 --max-filesize 65536 https://raw.githubusercontent.com/facebookresearch/eb_jepa/966e61e9285b3a876f49b9774e9720d9a99a7925/eb_jepa/losses.py -o losses.py
  echo 'b832d456b3f71dd5374ab39087b579f5d3c215d6099b7733770595ee08a202e7  losses.py' | sha256sum -c -
  python3 fetch.py > observed
  diff -u <(LC_ALL=C sort reference) <(LC_ALL=C sort observed)
  python3 -m unittest -v test_crossband test_frozen
  python3 -u frozen.py > result.txt
  diff -u "$src/frozen.txt" result.txt
  cmp "$src/frozen.csv" frozen.csv
)
```