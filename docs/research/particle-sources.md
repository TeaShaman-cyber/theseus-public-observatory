# Particle observations: bounded source evaluation (#114)

Independent source admission under #14/#44. No continuous collector,
public raw-data mirror, new credential or paid resource is introduced.

## Neutron monitor rate series

NMDB NEST HTTPS, [parameter contract](https://www.nmdb.eu/nest/help.php),
[provider rights](https://www.nmdb.eu/nest/statements.html). Original
`corr_for_efficiency` product, absolute rates (`yunits=0`); keep source
station, product, actual averaging interval and explicit nulls. UTC
interval-start labels; source may coarsen the requested best resolution.
Do not treat an averaged value as proof that every contributing minute
was present. The original table is not necessarily fully validated.

```sh
python3 -m scripts.particle_read nmdb --start 2026-12-12 --end 2026-12-13
python3 -m scripts.particle_read nmdb --start 2026-12-05 --end 2026-12-13 --step 2
```

End is exclusive; 1–8 UTC days; fixed four-station cohort. Column order
comes from the response, not request order. No interpolation. Store
per-station baseline and calibration separately; do not pool absolute rates.

### Live canary, 2026-12-13 09:58 UTC

* Dec12 best resolution: 1440 1-minute bins, JUNG 1438 valid, OULU 1440,
  APTY 1440, SOPO 18. Full HTTP response 90921 B, SHA256
  `a5d923efeeabfdc24c188af98904499147024210227d4fb59707a7db40932bf6`.
* Dec5–12 inclusive, explicit 2-minute resolution: 5760 bins, JUNG 5758,
  OULU/APTY 5760 each, SOPO 3326. Response 321867 B, SHA256
  `8f8397c35d351598ef4e6e14c62dfe43a10159876e0a91b76e6a9123daffa3e7`.
  First best-resolution eight-day exploratory query was also averaged to
  two minutes. HTML hashes cover transport body, including mutable page
  metadata; they are not immutable dataset version IDs.
* Daily medians in the two-minute product (source rate units):

| Station | Dec5 | Dec7 | Dec8 | Dec11 | Dec12 |
|---|---:|---:|---:|---:|---:|
| OULU | 101.325 | 101.481 | 102.221 | 103.216 | 103.250 |
| APTY | 164.638 | 165.529 | 166.202 | 167.593 | 167.193 |
| JUNG | 52275.855 | 49729.874 | 155.562 | 155.369 | 156.444 |
| SOPO | unknown | 281.873 | 283.377 | 284.280 | 287.070 (9/720 only) |

OULU and APTY gradual multi-day increase, not a simultaneous Dec12 jump.
JUNG >300-fold discontinuity on Dec7–8: unresolved source/instrument
regime break; exclude cross-break normalization, investigate provider metadata.
SOPO incomplete coverage excludes full-day inference. The two high-latitude
northern stations do not establish global coverage. No causal or statistical
significance claim. Longer matched baseline, station quality and geographic
controls are needed. Do not label the user's technical anomaly as absent.

Acknowledgement: NMDB (https://www.nmdb.eu/), EU FP7 contract 213007;
IGY Jungfraujoch (Physikalisches Institut, University of Bern), Oulu
(Sodankyla Geophysical Observatory, University of Oulu), Apatity (Polar
Geophysical Institute), South Pole (University of Wisconsin, River Falls).
Noncommercial use subject to individual providers' restrictions; verify
station-specific storage/redistribution terms before recurring custody.
No raw dataset committed; the canary retains aggregate results and response
identity, not an independently replayable frozen response.

## Solar neutrinos

Super-Kamiokande Collaboration, [publication and release](https://www-sk.icrr.u-tokyo.ac.jp/en/sk/for-reseacher/),
Phys. Rev. Lett. 132, 241803 (2024), DOI 10.1103/PhysRevLett.132.241803.
Public 1996–2018 solar neutrino flux file, dated 2023-10-16 in its header.

```sh
python3 -m scripts.particle_read superk
```

Live canary: 86213 bytes, 1343 bins, first support 1996-05-30 19:31 UTC,
last support end 2018-05-25 04:38:19 UTC; median interval 5.01162 days.
Pinned SHA256 `f29bfd099e5340e38a5077a676725d319bb759c0b05f76b64930ad2e3a08a46b`.
Ten columns: mean epoch seconds, left/right support offsets in seconds,
flux, asymmetric upper/lower uncertainties, squared Sun–Earth distance
in AU², corrected flux and corrected asymmetric uncertainties. Flux units
10^6 cm^-2 s^-1. Preserve all columns, no hourly resampling or assumption
of continuous live time. Archive is not a Dec2026 sensor; no live solar
neutrino flux access established. Reuse subject to release terms.

## Sparse neutrino events (candidate only)

[NASA GCN Super-K](https://gcn.nasa.gov/missions/sksn) documents topic
`gcn.notice.superk.sn_alert`, real/test alerts, event epoch, detection
interval, pipeline and partial/full sample revisions. [SNEWS](https://gcn.nasa.gov/missions/snews)
coincidence notices are a derived cross-observatory event stream, not
independent continuous flux. [IceCube data releases](https://icecube.wisc.edu/science/data-releases/)
remain a separate archive candidate. [GCN Classic SK table](https://gcn.gsfc.nasa.gov/sk_sn_events.html)
and [SNEWS table](https://gcn.gsfc.nasa.gov/snews_trans.html) are discovery
routes; no Dec12 complete event-coverage proof. New GCN Kafka/email
subscription requires account setup; none performed. Preserve REAL/TEST,
revision, retraction, event vs receipt timestamps, source identity and
connection health. No alert does not mean zero neutrino flux.

Next: station-specific rights/metadata and another geographically
independent reference, then a bounded private operational pilot if
admitted. No automatic schedule or new database grant in this slice.
