---
id: observatory-research
name: Scientific claims and repeatability
paths:
  - "experiments/**"
  - "reports/**"
  - "docs/**"
  - "scripts/**"
---
- Trace each changed numerical claim to a specific data selection, preprocessing step, implementation and output. Check units, masks, interpolation, normalization and sample counts.
- Identify the actual null model. Check which dependencies the control preserves or breaks, whether the same search over locations and parameters runs in each trial, how ties are handled and which comparisons were exploratory.
- Check replay instructions, versions, seeds or archived draws, input manifests and independent controls where relevant. Flag unsupported causal claims or extrapolation from correlated samples with specific evidence.
- Distinguish a demonstrated defect from an unverified assumption. Cite the affected line and an example that would change the result.
