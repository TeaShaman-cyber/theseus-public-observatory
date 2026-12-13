# SIF / physical signal structure: first bounded pilot (#117)

Independent biological branch SW-LLM-004, refs #14/#44. No technical incident
or presumed causal relation defines the sample. This is exploratory evidence,
not confirmation of the withdrawn preprint or a change to #11.

## Source and reproducibility

FMI TROPOMI daily L3 SIF, https://sampo.fmi.fi/tropomi_l3/info.php .
FMI invites use of its L3 data with acknowledgement. TROPOMI on Copernicus
Sentinel-5P is co-funded by ESA and NSO; ESA supplies the L2 product and
FMI generates the L3 images and data. Preserve source/processor and revision
identity; no raw public mirror. Daily product labels are not exact UTC-day
integrals or simultaneous local observations. HARP gridding, validity>50,
0.05 degree latitude by 0.1 degree longitude, units mW/m2/sr/nm. The
reported retrieval uncertainty is not uncertainty of a regional median.

The reader uses the existing scientific runtime Python 3.12.3, numpy 1.26.4,
scipy 1.11.4 (optional, not added to the site dependencies). No persistence
of global arrays, no credentials. Maximum 8 files per request, 60 MB
compressed and 400 MB expanded per file, no redirects. A 404 is explicit
unavailable; other errors fail visibly. The source and grid identity,
global support, quality selection, coverage and uncertainty are preserved.

```sh
python3 -B -m scripts.sif_read --start 2026-12-02 --end 2026-12-09
```

[Saved regional summaries](sif-20261202-08-summary.json), not raw satellite
fields. Repeated live retrieval of all seven files matched the preceding
exploratory response digests. Source grid identity is pinned in the summary.
No automatic collection: provider-maintained historical files are read
on demand; no reason to copy tens of MB per day to Supabase. Reassess
latency/retention if source behavior changes.

Fixed geographic boxes reused from the prior SIF reconnaissance (not
validated land-cover masks): Amazon [-5,0)x[-65,-60), Congo [-2,2)x[20,25),
SE Australia [-35,-30)x[145,150). Filter finite SIF, finite nonnegative
uncertainty and finite positive weight. Retain negative retrievals and zero.
No all-seven-day common valid cells in any box. For each adjacent date pair,
compute the median of per-cell differences on its intersection, requiring
at least 100 matched cells (engineering coverage floor, not significance
threshold). Different transitions can select different sets of cells.

## Independent physical observations

GFZ Potsdam provisional (`pre`) 3h ap and Kp, CC BY 4.0, complete 64/64
intervals each Dec1–8. Exact source queries:
https://kp.gfz.de/app/json/?start=2026-12-01T00:00:00Z&end=2026-12-08T23:59:59Z&index=ap
and same with index=Kp. Response SHA256 respectively
`d7cee5161615a2815cb4238495133c87b88d016b38775df3d131dcf4e275bd65`,
`3e2db8f3bb3a1ce4db45fbcaf24ecca3de9b679855697159d28eca307f12a63e`.
Use arithmetic mean of the eight 3h ap values per UTC day. Kp is ordinal;
report its maximum for physical context, not a second independent exposure.

NMDB original corrected-for-efficiency product, two-minute aggregation,
OULU/APTY 5760/5760 valid bins each Dec1–8. NEST response digest
`9b9e3125bff07c1c61494a38d24e5d9b2cb7e0171fbdba1567acb1fc237fcabf`.
Read with `python3 -m scripts.particle_read nmdb --start 2026-12-01 --end 2026-12-09 --stations OULU APTY --step 2`.
Acknowledgement: NMDB (EU FP7 213007), Sodankyla Geophysical Observatory,
University of Oulu; Polar Geophysical Institute, Apatity. Noncommercial
research under provider conditions. See particle-sources.md. Values below
are aggregate medians in each instrument's own rate units; no pooling.

| UTC date | mean ap | max Kp | OULU median | APTY median |
|---|---:|---:|---:|---:|
| Dec1 |2.125|1.667|101.853|165.341|
| Dec2 |4.25|1.667|101.3835|164.9095|
| Dec3 |4|2|101.4925|164.26|
| Dec4 |13.125|3.333|101.4865|164.5045|
| Dec5 |7.75|3.333|101.3245|164.638|
| Dec6 |6.375|2.667|101.8215|165.924|
| Dec7 |7.75|2.667|101.481|165.5285|
| Dec8 |4.625|2|102.221|166.2015|

## Results: descriptive structural graph, not causal inference

Pairwise Pearson coefficients and actual temporal sample size. Level
edges use the daily regional median; change edges use the matched-cell
median difference vs physical daily first difference. Day-label matching
only: no claim of cell-specific overpass alignment. Missing samples
excluded per edge; no zero fill, no significance test, no PSD or joint
covariance claim for a pairwise-complete graph. Recomputed from saved
unrounded SIF summaries and physical daily values above:

| Region | Physical | level n,r | change n,r |
|---|---|---|---|
| Amazon | ap |6,+0.777|4,-0.055|
| Amazon | OULU |6,-0.482|4,-0.159|
| Amazon | APTY |6,-0.584|4,-0.661|
| Congo | ap |6,-0.444|4,-0.182|
| Congo | OULU |6,+0.151|4,-0.913|
| Congo | APTY |6,+0.600|4,-0.816|
| SE Australia | ap |4,-0.904|2,undefined|
| SE Australia | OULU |4,-0.078|2,undefined|
| SE Australia | APTY |4,-0.701|2,undefined|

Congo paired changes ending Dec4,5,7,8: -0.1025,+0.2073,+0.1524,-0.3112;
matched cells 939,671,1000,3396 respectively. Leave-one-transition-out
(rounded inputs) Congo/OULU r=-0.969,-0.963,-0.890,-0.746 and Congo/APTY
r=-0.817,-0.998,-0.905,-0.497. Three remaining dates per check: sensitivity
only, not validation. On those same four dates OULU/APTY change r=+0.913,
so the two station correlations are not two independent replications.
Dec7–8: Congo falls, Amazon rises +0.0291 (1056 cells), Australia rises
+0.0854 (3146 cells). No common-direction regional response established.
The Amazon/ap apparent level correlation largely disappears under paired
change analysis. Day2 file has only ~32 min global support and no valid
cells in the three boxes. No claim of global biological anomaly.

Next research gate: preselect longer matched historical windows with
multiple active/quiet episodes, same-cell or fixed coarser tile designs,
local overpass/illumination, temperature, water and cloud covariates;
compare zero-lag and physically motivated lag candidates with held-out
windows, spatial and temporal block resampling, and shared-factor vs
regional residuals. Do not equate spatial pixel counts with independent
time observations. FMI metadata/actual latest available file may lag
several days; for Dec12 absence of published data remains UNKNOWN.
Source admission is on-demand research only; independent instrument
validation and environmentally adjusted inference remain pending.
