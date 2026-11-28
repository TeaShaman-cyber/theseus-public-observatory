# TID research recovery checkpoint (#76)

Git is the recovery root; the execution VM is disposable. The original
experiments are archived, not production estimators. Scientific dispositions
remain in #13. Historical simulated reports are not measurements.

## Restore from Git

Clone the repository at the reviewed commit; work in this directory in a scratch
copy (the historical programs write result.json in their working directory).
Run `sha256sum -c SHA256SUMS`. The `cases/` directories preserve the original
relative layout, including independent peer prototypes and failed comparisons.
C04–C10 scripts and results are archived; duplicate byte-identical result-first
files and local test/transport logs need not be restored. C02/C03 plans are
included; their exact source commit is 88e1c57af12b31831a73f067d55df30339ac05e9.
Complete magnetic response receipts and journals are not published because
their redistribution terms are not established; see restricted-receipt-sha256.json
and the optional private backup.

Use Python 3.12.3, NumPy 2.2.6 (cases/C04.b5FuK6MQ/requirements.lock),
OPENBLAS_NUM_THREADS=1. In a scratch copy:
- cases/C04.b5FuK6MQ: python -m unittest test_pilot -v; python pilot.py
- cases/C05.R1Uc0REY: python -m unittest test_factorial -v; python factorial.py
- cases/C06.NVaSdXXU: python -m unittest test_calibration -v; python calibration.py

Compare result.json with result-sha256.json. C06-repeat and C07–C09 retain
their relative dependencies; C10 includes the attachment-local v3, outputs
and crosscheck. Peer prototypes are historical research artifacts, not an
admitted receipt implementation. Original v4 is in
cases/recovery-76/peer/response_vector_receipt_v4.py. It reproduced C06 cascade
metrics to 3.73e-14 and all 128 p-values. Cross-platform bit parity is not
guaranteed; C10 only established strict same-runtime parity and rounded
cross-runtime hashes.

## Data

[source-manifest.json](source-manifest.json) records exact source URLs,
digests, sizes, storage locations, acquisition provenance and terms.
The two GWOSC strain files, EPICA table, and both CDS/VizieR tables are
stored as unmodified original bytes under sources/. Cite the original
authors and data providers: LIGO Scientific Collaboration/GWOSC (CC BY 4.0),
Jouzel et al. (2007), NOAA study 6080 DOI 10.25921/8t7e-z147,
Murphy et al. (2003) DOI 10.1046/j.1365-8711.2003.06970.x and
CDS/VizieR DOI 10.26093/cds/vizier.73450609. Provider terms remain applicable
to these files, not the repository software license.

Daya Bay v1.0.0 is already durably published at
https://doi.org/10.5281/zenodo.17587229 (CC BY 4.0); do not duplicate 203 MB
in Git history. Download the exact URL from the manifest and check size,
SHA-256 and publisher MD5 before use. A changed or missing file is not an
acceptable substitute. Cite the collaboration and DOI 10.1103/PhysRevLett.130.161802.
R01–R03 receipts describe what was actually inspected. Historical exact
DeepSeek selections remain UNKNOWN. No source admission is implied.

The two verified private backup objects in the manifest are optional
disaster-recovery copies (including restricted C02/C03 receipts); routine
calibration and public-source restoration do not require Google Drive.

## Frozen conventions

Original series: NumPy default_rng(SeedSequence([base,j,rep])), C04 base
20261128 (rep 0..15), C05 base 20261129 and C06 base 20261130 (rep 0..31);
j=0 Gaussian white, 1 iid Student t(df=3), 2 truncated ARFIMA d=.3,
3 randomized binary cascade p=.7. Exact generators are in the scripts.

C04 IAAFT seed [20261128,100,j,k] k=0..18; reconstruction [20261128,200].
C05 single permutation [20261129,100,j,rep,n] where n is prefix length;
C06 permutation [20261130,100,j,rep,k] k=0..38. C05 39-permutation
extension is not historical C05. Cascade uses literal .3.

Canonical C06 uses centered cumulative profile, two-end segmentation,
quadratic QR direct residual projection, q=0 geometric limit, fixed scales,
OLS log-log h(q), tau=q*h-1, np.gradient(tau,q,edge_order=2) on each selected
grid, width np.ptp(alpha), signed endpoint delta_h. Central interior,
second-order one-sided only at boundaries. Narrow width is 2*abs(delta_h),
not independent evidence. Permutation p=(1+count(T_perm>=T_obs))/(B+1)
tests exchangeability, not physical mechanism.

## Next work

C11 Wavelet Leaders: separate predeclared qualification and control tests.
GOES/IGETS acquisition remains unresolved.
