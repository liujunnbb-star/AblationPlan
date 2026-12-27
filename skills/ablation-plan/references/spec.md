# AblationPlan spec guide

```json
{
  "title": "Ablation plan",
  "factors": {"method": ["baseline", "method_b", "ablation_a"], "dataset": ["easy", "hard"]},
  "seeds": [1, 2, 3],
  "claims": [
    {
      "id": "C1",
      "statement": "Method B beats baseline on hard.",
      "treatment": {"method": "method_b"},
      "baseline": {"method": "baseline"},
      "on": {"dataset": "hard"}
    }
  ],
  "budget": {"cost_per_run": 2.0, "limit": 30, "unit": "GPU-hours"}
}
```

- `factors`: nonempty object of factor name → nonempty list of unique levels. The plan expands the **full factorial** grid (all combinations of all levels), then crosses it with all `seeds`.
- `seeds`: nonempty list of unique seed values (normalized to strings).
- `claims`: optional list. Each claim needs `treatment` and `baseline` objects containing factor→level pairs, plus optional `on` scope filter. `on` is validated against factors/levels and recorded; it does not filter the generated full matrix.
- `budget`: optional. `cost_per_run >= 0`; `limit >= 0` optional; `unit` defaults to `units`. Total cost = runs × cost_per_run.
- `--max-runs` (default 500): the plan refuses larger grids.

## Checks

| Code | Severity | Trigger |
|---|---|---|
| `DUPLICATE_CLAIM` | ERROR | repeated claim id |
| `INVALID_CLAIM` | ERROR | claim is not an object |
| `MISSING_CLAIM_CONFIG` | ERROR | claim lacks nonempty `treatment` or `baseline` |
| `INVALID_SCOPE` | ERROR | claim `on` is not an object |
| `UNKNOWN_FACTOR` | ERROR | claim uses a factor not defined under `factors` |
| `UNKNOWN_LEVEL` | ERROR | claim uses a level not defined for that factor |
| `SAME_CONFIG` | ERROR | treatment and baseline choose the same level for every shared factor |
| `OVER_BUDGET` | WARN | total cost exceeds `budget.limit` |
| `NO_CLAIMS` | INFO | no claims specified |

`on` keys/levels are checked like treatment/baseline.

## Outputs

- `runs.csv`: `run_id`, factor columns in spec order, `seed`, `cost`, `status` (`planned`).
- `plan.md`: summary, claims table, first 30 runs.
- `report.json`: `summary`, `factors`, `seeds`, `claims` (valid only), `runs`, `issues`.
- `report.html`: self-contained report with summary cards, claims, runs (first 60), issues.

Exit codes: `0` no WARN/ERROR, `1` at least one WARN, `2` ERROR or invalid input.

## Limitations

- Full factorial only; no fractional designs, random search, or adaptive stopping.
- Cost is a simple linear estimate; no per-configuration cost, wall-clock, or parallel scheduling.
- Claim coverage is syntactic (factors/levels exist and differ); it cannot judge scientific sufficiency.
- Plans contain project metadata; keep private plans local.
