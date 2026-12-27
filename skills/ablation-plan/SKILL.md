---
name: ablation-plan
description: "Expand a JSON spec of factors, seeds, claims, and budget into a full-factorial experiment matrix; validate that every claim's treatment/baseline/scope exists; estimate cost and warn over budget; export runs.csv, plan.md, report.json/html. Use for 消融实验计划、实验矩阵、种子规划、预算检查、ablation plan, experiment matrix or run planning."
---

# AblationPlan

Turn claims and factors into a complete, budget-aware run matrix before launching experiments.

1. Read the project's claims/ablations and define the JSON spec (see [the spec guide](references/spec.md)): `factors`, `seeds`, `claims`, optional `budget`.
2. Inspect the plan:

   ```sh
   python "<skill>/scripts/ablation_plan.py" scan spec.json
   ```

3. Generate outputs:

   ```sh
   python "<skill>/scripts/ablation_plan.py" plan spec.json --out "<report-dir>"
   ```

   Outputs: `runs.csv` (one row per factor combination × seed), `plan.md`, `report.json`, `report.html`.
   Exit codes: `0` no WARN/ERROR, `1` at least one WARN (`OVER_BUDGET`), `2` at least one ERROR (unknown factor/level, identical treatment/baseline, duplicate claim id, invalid spec, too many runs) or invalid input.
4. Verify that each claim's `treatment`, `baseline`, and `on` scope correspond to real factors/levels and to the manuscript's wording. The tool checks existence and difference, not whether the ablation is scientifically meaningful or complete; propose additional claims/ablations if a gap is obvious.
5. Do not invent results. The matrix is a plan (`status = planned`). Report runs, claims covered, cost vs budget, warnings, and what is not checked (actual runtime, variance, compute availability). Keep private plans local.

See [the spec guide](references/spec.md).
