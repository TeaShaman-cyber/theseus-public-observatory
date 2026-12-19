# Do coarse temperature modes predict fine structure across poles?

[Protocol](https://github.com/TeaShaman-cyber/theseus-public-observatory/issues/125#issuecomment-7876087038) · [Diagnostics added after the primary result](https://github.com/TeaShaman-cyber/theseus-public-observatory/issues/125#issuecomment-7876104006) · [Output](crossband.txt) · [Code](crossband.py) · [Tests](test_crossband.py)

## Result

Neither target met the criterion of positive gain in both directions and a two-target Bonferroni-adjusted upper tail below 0.05. Gains are percent changes in squared error relative to predicting zero, with positive values indicating improvement.

| Target | Train south, test north | Train north, test south | Pooled | Gaussian upper tail | Adjusted |
| --- | ---: | ---: | ---: | ---: | ---: |
| Signed fine temperature | +0.082% | +0.698% | +0.420% | 0.1173 | 0.2346 |
| Fine-scale power variation | −2.295% | −1.243% | −1.592% | 0.5834 | 1.0000 |
| Power, linear diagnostic | −0.264% | −0.414% | −0.364% | 0.5316 | — |

The positive signed gain was also small on the non-inpainted field (+0.356%). For the inpainted field 1,172 of 9,999 simulated skies matched or beat it. Philox gave an upper tail of 0.1060. In a separate check, 56 of 512 relative shifts of the observed high band did at least as well. This check uses the same sky and is not independent confirmation.

## What was held out

Use the [same six Planck rings and signal-only Gaussian covariance](LCDM.md). For each sky, train on all three rings at one pole and predict all three at the opposite pole, then swap. Low modes at the target pole are inputs. Its high modes are withheld from fitting. The polar cuts can be correlated, so all simulations retain their full joint covariance and repeat the two fits. These are not six independent skies or a time forecast. The sky and bands were explored in prior work.

- L and H are real temperature series in longitude modes 2–20 and 21–120. Divide by the theoretical RMS separately per ring and band, using the same fixed Planck fit for every sky. No sample-specific high-band normalization enters the predictor.
- Signed target H uses the high-band projections of L² and L³. A linear same-longitude function of L is orthogonal to H on whole rings. The polynomial reaches only modes 21–60. Modes 61–120 are included in the error but cannot benefit.
- For the power target project H² onto modes 1–20. This measures broad variations in fine-scale intensity around each ring's mean. It is not the absolute power or the location of every peak. Predict it from L and the 1–20 projection of L². The linear diagnostic uses L alone.
- Minimize training mean squared error plus 0.05 times the sum of squared coefficients, without an intercept. Pool by adding the two held-out sums of squared errors before dividing by the total squared target. Gain = 1 − that ratio. Negative gain means fitting added error.
- Test against PCG64 seed 20261222 (9,999 skies) and check with Philox seed 20261223 (1,999). Count pooled gains at least as high as observed. Use (hits + 1)/(draws + 1). MC95 is a binomial interval on simulation frequency only. The rotation diagnostic shifts H together across all rings relative to L, refits at every offset, counts the original and uses a 1e-12 tie tolerance.

## Sensitivity

Use the same 999 fresh PCG64 skies (seed 20261224) at each strength. For signed structure add a times the high-band projection of L² to H. For power, project H(1 + aL) onto modes 21–120 and measure its power variation. Each column counts detections using the original two-part rule against the primary reference. The two coefficients act on different features and are not percentages of explained power.

| a | Signed detections | Power detections |
| ---: | ---: | ---: |
| 0 | 25 | 15 |
| 0.10 | 76 | 546 |
| 0.25 | 449 | 930 |
| 0.50 | 908 | 972 |

The strongest injections and the two primary targets were specified before the fit. Smaller injections and shifts were added later. Strong coupling of these particular forms is detectable. Weak signed coupling is easy to miss. This test cannot exclude all information shared across scales, other nonlinear forms or effects of foregrounds, noise, windowing and inpainting.

## Reproduction

Set `export RUN_CROSSBAND=1` before the [Bash replay block](README.md#replay). This reuses the pinned model inputs and runs the prior baseline checks. Set RUN_LCDM separately to also reproduce the full earlier sky ensemble. The offline unit tests use an independent augmented least-squares solve, held-out label changes, explicit Fourier modes, a known transferable signal, swapping poles and tie checks.
