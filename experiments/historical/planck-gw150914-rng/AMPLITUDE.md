# How much could perfect amplitude tuning recover?

[Question #137](https://github.com/TeaShaman-cyber/theseus-public-observatory/issues/137) · [Frozen forecasts](FROZEN.md) · [Numerical output](amplitude.txt)

Even with the held answers, the largest reduction in squared error on these six Planck rings was **0.4974%** of the training-mean error. This is a ceiling for rescaling an individual forecast by one nonnegative number. Allowing one number per pole raised the best ceiling to **0.5084%**. The forecast directions themselves limit these methods on this task.

| Method | Best multiplier | Pooled gain | North gain | South gain | Separate scales, pooled gain | Method tail |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| BCS | 0.0354 | 0.1226% | 0.0951% | 0.1478% | 0.1236% | 0.070 |
| MSE | 0.0133 | 0.0021% | 0.0257% | −0.0196% | 0.0561% | 0.395 |
| Ridge | 0.3004 | 0.4974% | 0.3600% | 0.6238% | 0.5084% | 0.080 |

We maximized over the same three methods on each whole Gaussian sky. **24 of 199** matched or exceeded the best Planck gain, giving a plus-one upper tail of **0.125**. This adjustment covers only this comparison. We had already seen the Planck outcomes and used the same six rings in previous experiments. No evidence here establishes a physical coupling or excludes other types of structure.

All 32 quadratic injections and all 32 shared-input controls cleared the joint reference at a tail below 0.05. Median best gains were 23.66% and 99.13% respectively. The controls reuse the same 32 simulated backgrounds. Ridge has features designed for this quadratic relation. Even at optimal scale the median BCS gain on the quadratic controls was only 0.021%, versus 8.20% for MSE. This distinguishes weak alignment from excessive forecast size for these particular models. Sensitivity to weaker or different signals is open.

## Calculation

For each held pole, the target y and forecast p are deviations from the training mean. At multiplier a, the squared error is B − aC + a²E, where B = ‖y‖², C = 2⟨y,p⟩ and E = ‖p‖². Sum each term over poles first. The minimum over a ≥ 0 is at max(0,C)/(2E), choosing zero when E = 0. Divide saved error by B for proportional gain. A common optimal multiplier can hurt one pole. For the separate ceiling, optimize each pole first and divide total saved error by total baseline.

The optimum uses the answers, so it overstates what a forecaster could learn from training data. Gains refer to squared error of the four learned target coordinates. They say nothing directly about the percentage of physical noise explained. No refitting, rotation of the forecasts, combination of methods or new skies.

## Offline replay

Run from this directory with Python 3.13 and its standard library. The script checks the pinned input digest. The tests independently recover the pooled optimum from the recorded errors using rational arithmetic for all 792 sky-method pairs. These checks are opt-in outside the standard project gate.

```sh
python3 -B -m unittest -v test_amplitude
python3 -B amplitude.py | diff -u amplitude.txt -
```
