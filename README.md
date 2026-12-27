# AblationPlan

**Which runs do you actually need to support each claim — and will they fit the budget?**

AblationPlan is an agent skill and offline Python planner that expands factors, seeds, and claims into a full-factorial run matrix, validates that every claim's treatment/baseline/scope exists, estimates cost, warns over budget, and exports `runs.csv`, `plan.md`, and JSON/HTML reports.

## Try it locally

Run from the repository root with Python 3.9+. Only the standard library is required.

```sh
python skills/ablation-plan/scripts/ablation_plan.py scan demo/spec.json
python skills/ablation-plan/scripts/ablation_plan.py plan demo/spec.json --out demo/preview
```

The synthetic demo has 2 factors (3 methods × 2 datasets), 3 seeds → 18 runs, cost 36 GPU-hours against a 30 limit. It reports **0 ERROR, 1 WARN (OVER_BUDGET)** and exits with code 1.

## Spec and outputs

Input: `factors`, `seeds`, optional `claims`, optional `budget` (see [the spec guide](skills/ablation-plan/references/spec.md)).
Outputs: `runs.csv`, `plan.md`, `report.json`, `report.html`.

Checks: unknown factor/level, identical treatment/baseline, duplicate claim id, missing claim config, invalid scope, over budget, no claims.

## Use with an agent

Copy `skills/ablation-plan` into `$CODEX_HOME/skills`, `~/.codex/skills`, or `.claude/skills`. Then:

> Use $ablation-plan to turn these claims, factors, seeds, and budget into a run matrix, check every claim is covered, and tell me if it exceeds the budget.

## Scope and limitations

- Offline, Python standard library only, no network.
- Full factorial only; linear cost estimate; no scheduling/adaptive designs.
- Syntactic claim coverage only; verify scientific sufficiency yourself.
- Plans contain project metadata; keep private plans local.

## License

MIT. The demo is synthetic and contains no private data.
