# Wolfram dependency audit — R05-S

User suggested using Wolfram for graph relationships as well as symbolic
algebra. This is a bounded computational-provenance model, not a
replacement for Repo Search/Kusto's indexed knowledge graph and not a
causal or probabilistic graph. Nodes and edges explicitly model the
dataflow in r05.py and the ten recorded event identities in result.json.
The script binds both source hashes, generates integer-node graph input
and a Wolfram script from a fixed template, and independently traverses
the graph in Python. No new service or dependency.

Graph: 325 nodes, 520 directed edges. Acyclic. The 70 training and
padded analysis intervals (seven per event) are pairwise disjoint in
GPS sample support. All 100 within-event pairs of metric ranks share
seven raw-block ancestors. Each of ten PSD nodes reaches all five
aggregate sums. All 30 narrow MFDFA width nodes descend from the
corresponding signed contrast (exact formula 2*Abs[contrast]).
All 1125 cross-event pairs of rank nodes share no modeled ancestor.
This last result excludes common estimator code, calibration, selection,
detector noise processes and other unmodeled common causes by design:
it is NOT evidence of stochastic independence or exchangeability.
Disjoint sample support is not probabilistic independence either.
The graph does not establish statistical dependence solely from a
shared parent, but it exposes why independence cannot be assumed.

Wolfram functions Graph, AcyclicGraphQ, VertexInComponent,
VertexOutComponent, Intersection and interval-overlap graph independently
evaluate the same declared graph. Python and Wolfram payloads match
exactly. The graph is an explicit source-informed model, not a complete
automatically extracted Python dependency graph. Missing edges remain
unknown; no claim that it is exhaustive. No revised physical inference.

Reproduce in R05 directory:
  python -m unittest test_r05 test_graph_audit -v
  python graph_audit.py
  theseus-mcporter call wolfram.WolframLanguageEvaluator code=@graph-audit.wl timeConstraint=60
The generated .wl, template, input graph, raw and parsed witness, and
Python result are retained. Inspect exact structured payload, not just
transport success. Reference:
https://reference.wolfram.com/language/ref/VertexOutComponent.html
https://reference.wolfram.com/language/guide/GraphComponents.html

Also addressed Codex P1 on PR #89: valid HDF5 with altered strain
previously passed load; now compare receipt identity, length and SHA256
before parsing the same byte buffer. Regression fixture proves rejection.
Replaying the original sources leaves result.json byte-for-byte unchanged.

Review follow-up: require ten distinct expected event identities from
the pinned short source plan, not a summary count alone. Both graph
implementations require ten groups and seventy raw spans. Replay rejects
non-COMPLETE source receipts and verifies seven transitive estimator
source digests before importing the C14 estimator. Graph bindings include
the estimator manifest and source plan. Five added regression tests;
fourteen focused tests total. Original numerical result unchanged.

Second review follow-up: validate full source identity against both
plan and receipt, complete status even under Python -O, window timing,
all finite metric fields, derived narrow width, ranks recomputed from
the three recorded rows and training/PSD provenance before graph build.
New regression exercises corrupted and incomplete payloads. Fifteen
focused tests, matched Wolfram witness, no numerical result changes.
The existing Pages build now runs the offline historical suites with
a separate pinned research Python environment; Wolfram is not required.

Third review follow-up: validate all selected-window and PSD/training
digest syntax, independently recompute aggregate ranks/gate, enforce
group dimensions and nonvacuous rank coverage in both graph verifiers.
Short-source reader rejects unexpected size before opening and bounds
read to receipt size plus one (2 MB maximum); missing-source record
retains full pinned identity. Twenty focused tests, original result
unchanged, Wolfram witness matches.
