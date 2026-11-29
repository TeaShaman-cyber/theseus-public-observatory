# R06-C — waveform injection sensitivity pilot (#93)

Preregistered in #93, prompted by Alice's independent critique. The
R05-L statistic uses 2 s, not 512 s; the latter estimates noise PSD.
Controls at +/-64 s do not contain the direct ringdown. We test
sensitivity rather than interpreting a negative direction as absence.

Fixed provisional parent e6891940aab74e21c3bee67f4a86413a6b33f037
(PR #90, not promoted); verified long GW150914 L1 source from R05L.
No additional event acquired. Official GWOSC tutorial waveform
SXS:BBH:0305, adjusted for GW150914, courtesy SXS collaboration:
https://gwosc.org/events/GW150914/
https://gwosc.org/GW150914data/GW150914_4_NR_waveform.txt
SHA256 ed49c3e83f90e70ac85386f183031b7de3d3d6aa78e75a7d284e5a53a5cc0b76.
Obtain exact public template bytes as template.txt; do not redistribute
here until waveform-specific licensing is confirmed. Interpolate only
template onto 4096 Hz grid, zero outside support, Tukey .1 before
resampling. Reference time +.4 s relative to center.

32 disjoint padded 8 s backgrounds, centers -480 through -232 s by 8 s.
Independent PSD uses same [-1024,-512) as R05L. Fixed optimal known
template 20–300Hz PSD-weighted SNR rho=0,4,8,12,16,24,32, before
whitening/cropping/RMS. Not a fitted observed-event SNR or blind
matched-filter statistic. Projection increment verified for each input.
All 224 runs use same R05L preprocessing and C14 estimators.
Threshold empirical 95th percentile of the same 32 baseline windows;
descriptive, not calibrated false alarm. Paired contrasts vs rho0.

| rho | db2 increased | db2 above95 | broad MFDFA increased | broad above95 |
|---:|---:|---:|---:|---:|
| 0 | 0 | 2 | 0 | 2 |
| 4 | 19 | 2 | 12 | 4 |
| 8 | 17 | 2 | 21 | 3 |
| 12 | 8 | 3 | 30 | 8 |
| 16 | 2 | 0 | 32 | 24 |
| 24 | 0 | 0 | 32 | 29 |
| 32 | 0 | 0 | 32 | 29 |

Primary directional screen at rho12 (>=24 increases and >=16 above95)
NOT_SUPPORTED. Db2 median change -.001741 at rho12, -.031660 at rho32;
broad MFDFA +.087147 and +.193539 respectively. Event strictly above
0/32 db2 backgrounds and 24/32 broad MFDFA backgrounds. These
observations do not license selecting a new primary or opposite-tail
criterion on these data. No general detection limit, no TID inference.
Independent holdout and competing transient controls needed.

External literature: Mendez et al. arXiv:2604.16257v1,
DOI 10.1016/j.cpc.2026.110277, section 3.2 names GW190408 and
GW190412, 32s 16384Hz, not GW150914 specifically. Reported event/noise
non-significance qualitatively agrees but is not a replication. Shuffling
alone cannot distinguish linear correlated noise from nonlinear
correlations (cf. C14). IAAFT discreteness mechanism remains a hypothesis;
the original signal itself satisfies both finite constraints. A
Gaussian rank transform of tied cascade values requires specified
tie-breaking and does not guarantee preservation of multifractality.
Schreiber & Schmitz, Surrogate time series (2000), DOI
10.1016/S0167-2789(00)00043-9. The supplied PLOS DOI
10.1371/journal.pone.0290324 is a gait study, not that original review.

Run with pinned Python environment and R05L parent:
python -m unittest test_control -v
OPENBLAS_NUM_THREADS=1 python control.py /path/to/GW150914-v3.hdf5
Four focused tests and byte-identical replay; 224 projection checks,
28 aggregate level summaries independently reconstructed.

Review follow-up: the initial template is the published H1 polarity.
The separately registered opposite-sign sensitivity run retains the
same source, 32 backgrounds, seven SNRs and criterion. It does not
claim a full physical L1 projection. The original result.json is
unchanged; result-negative.json includes the opposite sign and
explicit event/source identity. At rho12 db2 increases 13/32 and
above95 2/32; broad MFDFA increases 28/32 and above95 8/32. At rho24
and rho32 db2 increases 0/32 while broad increases 32/32 for both
polarities. Neither polarity passes the primary screen. Negative
result repeats byte-identically. The exact parent analysis sources
and receipt are verified before import; GW150914 identity is checked
explicitly. Six tests including synthetic template resampling run
offline without the external waveform file.

Reproduce the sign sensitivity with the same verified input:
OPENBLAS_NUM_THREADS=1 python control.py /path/to/GW150914-v3.hdf5 -1
