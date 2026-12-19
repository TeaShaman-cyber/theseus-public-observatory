# Six Planck rings under a Gaussian ΛCDM reference

[Protocol recorded before simulation](https://github.com/TeaShaman-cyber/theseus-public-observatory/issues/125#issuecomment-7875697409) · [Output](lcdm.txt) · [Implementation](lcdm.py) · [Offline tests](test_lcdm.py)

## What was measured

For the same six PR3 SMICA polar rings, subtract the mean within-pole correlation in longitude modes 21–120 from that in modes 2–20. Each band has its own normalization. Average the three pairs per pole with equal weight across all six pairs. The split was already explored on this sky. This comparison is exploratory.

| Quantity | Observed | Model median | Model central 95% | At least observed |
| --- | ---: | ---: | ---: | ---: |
| Low minus high, primary | 0.14371 | 0.05862 | −0.10709 to 0.23490 | 8,425 / 49,999 |
| All modes 2–120 | 0.05928 | 0.03392 | −0.05628 to 0.13419 | 15,249 / 49,999 |
| Modes 2–20 | 0.11604 | 0.05806 | −0.08419 to 0.21516 | 11,548 / 49,999 |
| Modes 21–120 | −0.02767 | −0.00095 | −0.07990 to 0.08613 | 36,925 / 49,999 |
| GW150914 template maximum | 3.90502 | 3.83887 | 3.45588 to 4.44897 | 1,593 / 3,999 |

The primary upper tail is 0.16852 with the plus-one rule. The exact binomial 95% interval 0.16523–0.17181 quantifies Monte Carlo precision conditional on the fitted spectrum. It does not include uncertainty in the model. The same threshold comparison using I_STOKES instead of I_STOKES_INP gives 0.15388. An additional descriptive count found the low band ahead of the high band on 37,387 of 49,999 simulated skies. This sign alone is common.

A second generator (Philox, seed 20261221) gave 0.1725 on 9,999 skies. Using the first 9,999 PCG64 draws (seed 20261220) with and without pixel smoothing gave 0.1700 and 0.1695. The template diagnostic repeats the entire original scan on the first 3,999 baseline skies. Its upper tail 0.3985 is close to the earlier 0.399 under common phase rotations. The two references answer different questions. Neither establishes a physical link to the gravitational wave.

## Model and boundaries

Use the [IRSA Planck PR3 best-fit theory](https://irsa.ipac.caltech.edu/data/Planck/release_3/ancillary-data/cosmoparams/COM_PowerSpect_CMB-base-plikHM-TTTEEE-lowl-lowE-lensing-minimum-theory_R3.01.txt) TT column for ℓ=2…2508. Convert Dℓ to Cℓ by multiplying by 2π/[ℓ(ℓ+1)]. Apply a 5 arcmin FWHM Gaussian beam and the mean [HEALPix pixel window](https://healpix.sourceforge.io/html/intro_Pixel_window_functions.htm) at NSIDE 2048, each squared in power. The window uses the temperature column from [healpy-data](https://healpy.github.io/healpy-data/pixel_window_functions/pixel_window_n2048.fits). Both files are pinned by length and SHA-256 in the script.

Only the joint distribution of the six cuts is needed. For each pair of colatitudes i,j evaluate the isotropic two-point function at longitude difference φ, with x = cos θᵢ cos θⱼ + sin θᵢ sin θⱼ cos φ. Sum (2ℓ+1) Cℓ Pℓ(x)/(4π) using the smoothed spectrum. Its normalized Fourier coefficient at m gives the corresponding entry of a six-by-six covariance matrix. Different positive m are independent in this Gaussian model. Draw real and imaginary parts with half this covariance each. Common factors in the FFT and temperature units cancel from the normalized correlations and template statistic. See also [the relationship between Cℓ and ring Fourier spectra](https://arxiv.org/abs/astro-ph/0301251).

The [real input](https://irsa.ipac.caltech.edu/data/Planck/release_3/all-sky-maps/matrix_cmb.html) is sampled at native pixel centers. The reference uses continuous longitude harmonics on the same parallels with mean pixel smoothing. It omits pixel shape variations and native-grid aliasing. The 4,096-point kernel grid exceeds ℓmax + 120 so finite-series harmonics cannot fold into the retained modes. Longitude m is not spherical multipole ℓ. One longitudinal wavelength subtends different arc lengths on different parallels.

These are signal-only Gaussian realizations conditional on a fitted lensed spectrum. They omit lensing beyond the two-point function, instrument and scanning effects, foreground residuals, mapmaking, masking and inpainting. They are not independent observations of the universe. A discrepancy would need a more realistic reference. This test cannot establish absence of other structure.

## Reproduce

Use the pinned Linux environment and Bash replay block in [README.md](README.md). The optional extra block there runs these offline tests and the simulation, with two additional downloads totaling about 344 kB. Results are printed in the order shown in [lcdm.txt](lcdm.txt). Model brackets contain the 2.5%, 50% and 97.5% quantiles. The reported covariance check is the largest absolute covariance error divided by the product of the two input standard deviations, then multiplied by the square root of the number of draws. It is a scaling diagnostic, not a significance test.

The replay checks the original outputs, direct Pearson correlations, a pure quadrupole, a spherical harmonic sum through ℓ=32, 4,096 versus 8,192 kernel samples, positive definiteness by Cholesky factorization, and empirical covariances. The Monte Carlo interval uses unadjusted binomial counts. No extrapolation to other sky locations is implied.
