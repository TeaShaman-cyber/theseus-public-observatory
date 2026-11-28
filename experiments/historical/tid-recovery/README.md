# TID research recovery checkpoint (issue #76)

This is an archival experiment bundle, not a production estimator or a source-catalog admission. The scientific claims and dispositions remain in #13. Restore independently of the execution VM; do not treat historical simulated reports as measurements.

## Recovery

- The [source manifest](source-manifest.json) pins the original six downloaded files, sizes, SHA-256 and provider identifiers. [Source receipts](sources/) describe inspected metadata and limitations. If refetching, verify each size and SHA-256; stop on mismatch, especially dynamic VizieR headers. Never silently replace evidence.
- Exact private backup: Google Drive object `theseus-observatory-issue76-d45081b2099696ff.tar` (215685120 bytes, SHA-256 `d45081b2099696ffb6ad5756b56f8d8c4ed73185de03504732706efdcbe1a4f6`). Owner-only. Locate by exact filename or the SHA-256 custom app property via authorized Drive access; no VM path or private Drive ID is needed. Download, verify the archive digest, extract into a fresh private directory and verify each size/hash against `recovery-76/inventory.json`. The backup includes raw source bytes, C02/C03 receipts and SQLite journals, C04–C09 scripts/results, original peer attachments present on the VM, and v4. C10 was recovered separately from the attachment-local filesystem: Google Drive object `theseus-observatory-issue76-C10-supplement.zip`, 22406 bytes, SHA-256 `6bbd67159e16057e239b5a5d606d2535d4bec9086393ae686995a2fc14f9c0d7`, six verified members (original v3, two complete outputs/logs, crosscheck). Restore separately and verify its inventory.json. Both archive hashes verified by full Drive readback. No virtualenvs, credentials or raw private transcript are copied. C02/C03 source code can be restored from the pinned Git revision in their receipts.
- Restore Python 3.12.3 with NumPy 2.2.6 using C04/requirements.lock; R01 parsing environment is recorded in the private archive. Run in a scratch copy (historical scripts write result.json in the working directory). Set OPENBLAS_NUM_THREADS=1. Run `python -m unittest test_pilot -v` in C04, `python -m unittest test_factorial -v` in C05 and `python -m unittest test_calibration -v` in C06. Execute pilot.py, factorial.py or calibration.py in each corresponding directory, compare results to result-sha256.json. Cross-platform raw floating-point byte parity is not guaranteed; the recorded environment is the reference. The private archive readback and fresh restore passed all 74 file hashes, 12 tests and a byte-identical C06 repeat.

## Frozen conventions

Original series: NumPy default_rng(SeedSequence([base,j,rep])), C04 base 20261128 (rep 0..15), C05 base 20261129 and C06 base 20261130 (rep 0..31); j=0 Gaussian white, 1 iid Student t(df=3), 2 truncated ARFIMA d=.3, 3 randomized binary cascade p=.7. Exact generators are in the archived scripts, not merely their labels.

C04 IAAFT seed [20261128,100,j,k] k=0..18; C05 single permutation [20261129,100,j,rep,n] where n is prefix length; C06 permutation [20261130,100,j,rep,k] k=0..38. C05 39-permutation extension is distinct from historical C05. All use frozen generator code and literal .3.

Canonical C06 uses centered cumulative profile, two-end segmentation, quadratic QR direct residual projection, q=0 geometric limit, fixed scale grid, OLS log-log h(q), tau=q*h-1, np.gradient(tau,q,edge_order=2) on each selected grid, width np.ptp(alpha), signed endpoint delta_h. Interior central differences; second-order one-sided only at boundaries. Narrow width is 2*abs(delta_h), not independent evidence. Permutation p=(1+count(T_perm>=T_obs))/(B+1). Exchangeability, not physical mechanism.

Original peer v4 (private backup SHA-256 3556a3562db5dce9cf95c28e72d84e88ae8837dd409abea2ea54daa791267d5d) replayed from restored bytes with C06, max observed metric error 3.73e-14, 128/128 p-values. No general receipt admission: config n_real, finite input guards, endian and surrogate hashes/counts remain separate issues. Peer source not publicly redistributed.

## Next work

C11 Wavelet Leaders: separate predeclared qualification and control tests after recovery. GOES/IGETS acquisition remains unresolved. Use narrow issues for hypothesis cards; #13 holds existing scientific receipts. No exact historical selection is asserted for the recovered observations.
