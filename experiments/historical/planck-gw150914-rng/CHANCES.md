# Do coarse modes predict the chances of fine-scale excursions?

[Protocol #139](https://github.com/TeaShaman-cyber/theseus-public-observatory/issues/139) · [Output](chances.txt) · [Analysis](chances.py) · [Tests](test_chances.py)

On six Planck rings, knowing the coarse temperature did not improve this probability forecast. The conditional forecast increased pooled Brier loss by **0.207%** relative to the frequency estimated from the opposite pole. Across 1,999 Gaussian skies the median increase was 0.209%. The result is typical of this reference.

| Field | Gain on north | Gain on south | Pooled gain | Upper tail |
| --- | ---: | ---: | ---: | ---: |
| Inpainted, primary | −0.133% | −0.274% | −0.207% | 0.496 |
| Original, diagnostic | −0.227% | −0.385% | −0.308% | 0.621 |

For the primary comparison 991 of 1,999 Gaussian skies matched or beat the observed pooled gain. Shifting the fine band jointly around the six rings gave 301 of 512 placements at least as good as the original, including the identity. These shifts preserve the observed amplitudes and inter-ring relationships within each band. They reuse one sky.

## A check beyond mean power

The [earlier power forecast](CROSSBAND.md) used the smoothed square of the fine band. Two distributions can have equal mean squares and different chances of exceeding a threshold. We tested sensitivity to that distinction by changing the distribution only where the absolute coarse fluctuation exceeds 0.75.

| Diagnostic on the same 399 simulated backgrounds | Passed both requirements | Median pooled gain |
| --- | ---: | ---: |
| Unchanged | 14/399 | −0.228% |
| Power modulation | 384/399 | +2.551% |
| Shape change at fixed expected power | 389/399 | +3.359% |

For the shape control, replace H by H·|H|/√3 in the selected regions. At each point of the Gaussian reference, H is standard normal and independent of L because the two bands use disjoint independent modes. The transformed second moment is E[H⁴]/3 = 1. This is an expectation, so individual realizations can differ in power. The transformation can generate new Fourier modes. It is a pointwise diagnostic with no second bandpass. The power control instead projects H(1 + 0.25 L) back onto modes 21–120.

The shape result mainly reflects the lowest threshold. At thresholds 0.5, 1, 1.5 and 2, median gains were +6.751%, +1.863%, −0.071% and −0.139%. A positive aggregate does not establish reliable forecasts of rare extremes.

## Scoring and limits

Use the [previous ring reconstruction and signal-only covariance](LCDM.md). Scale longitude modes 2–20 (L) and 21–120 (H) using the respective theoretical RMS for each ring. For each of the four thresholds predict the probability of |H| exceeding it. Pool the three training rings to estimate a marginal frequency, then estimate frequencies within three ranges of L split at ±0.75. Both endpoints belong to the middle range. Use (hits + 0.5)/(count + 1), falling back to the marginal for empty groups. Apply both forecasts to the other pole and swap.

Brier loss is the squared difference between the probability and the observed zero or one. Gain is one minus conditional loss divided by marginal loss, summing over all points, thresholds and folds before division. Threshold results are descriptive. A pass requires gains above zero at both poles and a pooled upper tail below 0.05, counting ties and adding one to both the hit count and the reference size. PCG64 seeds are 13901 for the reference and 13902 for controls. Whole skies are the units. Shifts include ties within 1e-12.

This is exploratory reuse of the same rings. The reference omits instrumental noise and residual foregrounds. A null result for these bins and thresholds cannot rule out other dependencies, including spatial offsets or sensitivity to weaker effects.

## Reproduction

Set `export RUN_CHANCES=1` before the [Linux replay block](README.md#replay). It runs the cross-band unit tests, seven additional tests and the experiment. No neural network or sampler fit is required. The output file reports fractions, while the tables above report percentages.
