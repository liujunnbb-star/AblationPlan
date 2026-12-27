"""AblationPlan | build an experiment matrix from factors, seeds, claims, and budget.

Offline, Python 3.9+ standard library only. Expands a JSON spec into a full
factorial run matrix, checks claim coverage, estimates cost, and exports
runs.csv / plan.md / report.json / report.html.
"""
import argparse
import csv
import io
import itertools
import json
import sys
from html import escape
from pathlib import Path

SEV_ORDER = {"ERROR": 0, "WARN": 1, "INFO": 2}


def issue(severity, code, claim=None, message="", hint=""):
    return {"severity": severity, "code": code, "claim": claim, "message": message, "hint": hint}


def load_spec(path):
    path = Path(path)
    if not path.exists() or not path.is_file():
        raise ValueError(f"spec file not found: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except ValueError as error:
        raise ValueError(f"{path.name}: invalid JSON: {error}") from error
    if not isinstance(data, dict):
        raise ValueError("spec must be a JSON object")
    factors = data.get("factors")
    if not isinstance(factors, dict) or not factors:
        raise ValueError("spec needs a nonempty 'factors' object")
    clean_factors = {}
    for name, levels in factors.items():
        if not isinstance(name, str) or not name.strip():
            raise ValueError("factor names must be non-empty strings")
        if not isinstance(levels, list) or not levels:
            raise ValueError(f"factor '{name}' needs a nonempty list of levels")
        clean = [str(level).strip() for level in levels]
        if any(not level for level in clean):
            raise ValueError(f"factor '{name}' has an empty level")
        if len(set(clean)) != len(clean):
            raise ValueError(f"factor '{name}' has duplicate levels")
        clean_factors[name.strip()] = clean
    seeds = data.get("seeds")
    if not isinstance(seeds, list) or not seeds:
        raise ValueError("spec needs a nonempty 'seeds' list")
    clean_seeds = []
    for seed in seeds:
        value = str(seed).strip()
        if not value:
            raise ValueError("seed values must be non-empty")
        if value in clean_seeds:
            raise ValueError(f"duplicate seed: {value}")
        clean_seeds.append(value)
    claims = data.get("claims", [])
    if not isinstance(claims, list):
        raise ValueError("'claims' must be a list")
    budget = data.get("budget")
    if budget is not None:
        if not isinstance(budget, dict):
            raise ValueError("'budget' must be an object")
        cost = budget.get("cost_per_run", 0)
        limit = budget.get("limit")
        if isinstance(cost, bool) or not isinstance(cost, (int, float)) or cost < 0:
            raise ValueError("budget.cost_per_run must be a non-negative number")
        if limit is not None and (isinstance(limit, bool) or not isinstance(limit, (int, float)) or limit < 0):
            raise ValueError("budget.limit must be a non-negative number")
        budget = {"cost_per_run": float(cost), "limit": float(limit) if limit is not None else None,
                  "unit": str(budget.get("unit", "units"))}
    return {
        "title": str(data.get("title", "Experiment plan")).strip() or "Experiment plan",
        "factors": clean_factors, "seeds": clean_seeds, "claims": claims, "budget": budget,
    }


def expand_runs(spec, max_runs=500):
    factor_names = list(spec["factors"])
    levels = [spec["factors"][name] for name in factor_names]
    configs = list(itertools.product(*levels))
    count = len(configs) * len(spec["seeds"])
    if count > max_runs:
        raise ValueError(f"too many runs ({count} > max_runs={max_runs}); reduce factors or raise --max-runs")
    runs = []
    index = 1
    for config in configs:
        for seed in spec["seeds"]:
            row = {"run_id": f"R{index:04d}", "seed": seed}
            for name, value in zip(factor_names, config):
                row[name] = value
            cost = spec["budget"]["cost_per_run"] if spec["budget"] else 0.0
            row["cost"] = cost
            row["status"] = "planned"
            runs.append(row)
            index += 1
    return runs


def validate_claims(spec, issues):
    factors = spec["factors"]
    seen = {}
    valid_claims = []
    for index, claim in enumerate(spec["claims"], 1):
        if not isinstance(claim, dict):
            issues.append(issue("ERROR", "INVALID_CLAIM", None,
                                f"claim #{index} must be an object", "Use {id, statement, treatment, baseline}."))
            continue
        cid = str(claim.get("id", f"C{index}")).strip() or f"C{index}"
        if cid in seen:
            issues.append(issue("ERROR", "DUPLICATE_CLAIM", cid,
                                f"claim id '{cid}' appears more than once", "Give each claim a unique id."))
            continue
        seen[cid] = True
        record = {"id": cid, "statement": str(claim.get("statement", "")).strip(),
                  "treatment": claim.get("treatment"), "baseline": claim.get("baseline"),
                  "on": claim.get("on", {})}
        if not isinstance(record["treatment"], dict) or not record["treatment"]:
            issues.append(issue("ERROR", "MISSING_CLAIM_CONFIG", cid,
                                f"claim '{cid}' needs a nonempty treatment object",
                                "Specify which factor levels are the treatment."))
            continue
        if not isinstance(record["baseline"], dict) or not record["baseline"]:
            issues.append(issue("ERROR", "MISSING_CLAIM_CONFIG", cid,
                                f"claim '{cid}' needs a nonempty baseline object",
                                "Specify which factor levels are the baseline."))
            continue
        if not isinstance(record["on"], dict):
            issues.append(issue("ERROR", "INVALID_SCOPE", cid,
                                f"claim '{cid}' has an invalid 'on' filter", "'on' must be an object."))
            continue
        bad = False
        for label, config in (("treatment", record["treatment"]), ("baseline", record["baseline"]),
                              ("on", record["on"])):
            for factor, level in config.items():
                if factor not in factors:
                    issues.append(issue("ERROR", "UNKNOWN_FACTOR", cid,
                                        f"claim '{cid}' {label} uses unknown factor '{factor}'",
                                        "Use a factor defined under 'factors'."))
                    bad = True
                elif str(level) not in factors[factor]:
                    issues.append(issue("ERROR", "UNKNOWN_LEVEL", cid,
                                        f"claim '{cid}' {label} uses unknown level '{level}' for '{factor}'",
                                        "Use a level defined under 'factors'."))
                    bad = True
        if bad:
            continue
        if all(str(record["treatment"].get(f)) == str(record["baseline"].get(f))
               for f in set(record["treatment"]) | set(record["baseline"])):
            issues.append(issue("ERROR", "SAME_CONFIG", cid,
                                f"claim '{cid}' treatment and baseline are identical",
                                "Change at least one factor level."))
            continue
        valid_claims.append(record)
    return valid_claims


def plan(spec, max_runs=500):
    issues = []
    runs = expand_runs(spec, max_runs)
    claims = validate_claims(spec, issues)
    total_cost = sum(run["cost"] for run in runs)
    budget = spec["budget"]
    if budget and budget["limit"] is not None and total_cost > budget["limit"]:
        issues.append(issue("WARN", "OVER_BUDGET", None,
                            f"estimated cost {total_cost:g} {budget['unit']} exceeds limit {budget['limit']:g}",
                            "Reduce runs, seeds, or factor levels, or raise the budget."))
    if not spec["claims"]:
        issues.append(issue("INFO", "NO_CLAIMS", None,
                            "no claims specified; the plan covers the full factorial grid only",
                            "Add claims to check that every ablation/baseline is covered."))
    issues.sort(key=lambda item: (SEV_ORDER[item["severity"]], item.get("claim") or "", item["code"]))
    counts = {sev: sum(1 for item in issues if item["severity"] == sev) for sev in SEV_ORDER}
    return {
        "summary": {
            "runs": len(runs), "errors": counts["ERROR"], "warnings": counts["WARN"],
            "infos": counts["INFO"], "claims": len(spec["claims"]),
            "valid_claims": len(claims), "total_cost": round(total_cost, 6),
            "unit": budget["unit"] if budget else None,
            "budget_limit": budget["limit"] if budget else None,
        },
        "factors": spec["factors"], "seeds": spec["seeds"],
        "claims": claims, "runs": runs, "issues": issues,
    }


def run_columns(report):
    return ["run_id"] + list(report["factors"]) + ["seed", "cost", "status"]


def render_csv(report):
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    columns = run_columns(report)
    writer.writerow(columns)
    for run in report["runs"]:
        writer.writerow([run.get(col, "") for col in columns])
    return buffer.getvalue()


def render_markdown(report, max_rows=30):
    s = report["summary"]
    lines = [
        "# Experiment plan",
        "",
        f"- Runs: {s['runs']}",
        f"- Claims: {s['claims']} ({s['valid_claims']} valid)",
        f"- Estimated cost: {s['total_cost']:g} {s['unit'] or ''}".rstrip(),
    ]
    if s["budget_limit"] is not None:
        lines.append(f"- Budget limit: {s['budget_limit']:g} {s['unit'] or ''}".rstrip())
    lines += ["", "## Claims", "", "| ID | Statement | Treatment | Baseline | Scope |", "|---|---|---|---|---|"]
    for claim in report["claims"]:
        lines.append("| " + " | ".join([
            claim["id"], claim["statement"].replace("|", "\\|"),
            json.dumps(claim["treatment"], ensure_ascii=False),
            json.dumps(claim["baseline"], ensure_ascii=False),
            json.dumps(claim["on"], ensure_ascii=False),
        ]) + " |")
    lines += ["", "## Runs", "", "| " + " | ".join(run_columns(report)) + " |",
              "|" + "|".join(["---"] * len(run_columns(report))) + "|"]
    for run in report["runs"][:max_rows]:
        lines.append("| " + " | ".join(str(run.get(col, "")) for col in run_columns(report)) + " |")
    if len(report["runs"]) > max_rows:
        lines.append(f"\n_Showing first {max_rows} of {len(report['runs'])} runs; see runs.csv for all._")
    return "\n".join(lines) + "\n"


def render_html(report):
    def h(value):
        return escape(str(value), quote=True)
    s = report["summary"]
    head = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>AblationPlan · Report</title><style>
*{box-sizing:border-box}body{margin:0 auto;padding:5vw 4vw;max-width:1120px;font:15px/1.55 system-ui,sans-serif;color:#1e2a2d;background:#faf8f2}
header{font:bold 13px/1.2 ui-monospace,Consolas,monospace;letter-spacing:2.4px;color:#0b6158}
h1{font:normal clamp(30px,5vw,48px) Georgia,serif;margin:18px 0 6px}p,small{color:#58686b}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px;margin:22px 0}
.card{background:#fff;border:1px solid #e2ded2;border-radius:10px;padding:14px 16px}
.card b{display:block;font:700 28px/1.1 Georgia,serif;margin-bottom:4px}
.card span{font:600 11px/1.3 ui-monospace,Consolas,monospace;letter-spacing:1.2px;color:#6a787a}
.card.ERROR b{color:#b23a2a}.card.WARN b{color:#9a6a00}
section{margin:30px 0}h2{font:normal 24px/1.2 Georgia,serif;margin:0 0 12px}
table{width:100%;border-collapse:collapse;background:#fff;border:1px solid #e2ded2;font-size:13px}
th,td{padding:9px;border-bottom:1px solid #ece8dc;text-align:left;vertical-align:top}
th{background:#f1eee4;font:600 11px/1.3 ui-monospace,Consolas,monospace;letter-spacing:1px;text-transform:uppercase;color:#526265}
.badge{display:inline-block;padding:2px 7px;border-radius:999px;font:700 11px/1.4 ui-monospace,Consolas,monospace}
.badge.ERROR{background:#f7dfd9;color:#9c2f20}.badge.WARN{background:#f6ecd0;color:#7c5600}
code{font-family:ui-monospace,Consolas,monospace}.table-wrap{overflow-x:auto}
.note{background:#fff;border-left:3px solid #0b6158;padding:12px 16px;margin:18px 0;color:#4c5c5f}
@media(max-width:760px){th,td{padding:7px;font-size:12px}}</style>
<header>◩ &nbsp; ABLATION PLAN &nbsp; / &nbsp; REPORT</header><h1>Does the matrix cover every claim?</h1>
<p>Full factorial plan over <b>""" + str(len(report["factors"])) + """</b> factor(s) and
<b>""" + str(len(report["seeds"])) + """</b> seed(s).</p>"""
    cards = '<div class="cards">'
    cards += f'<div class="card"><b>{s["runs"]}</b><span>RUNS</span></div>'
    cards += f'<div class="card"><b>{s["valid_claims"]}/{s["claims"]}</b><span>CLAIMS</span></div>'
    cards += f'<div class="card"><b>{s["total_cost"]:g}</b><span>{h(s["unit"] or "COST")}</span></div>'
    cards += f'<div class="card ERROR"><b>{s["errors"]}</b><span>ERROR</span></div>'
    cards += f'<div class="card WARN"><b>{s["warnings"]}</b><span>WARN</span></div>'
    cards += "</div>"
    claim_rows = []
    for claim in report["claims"]:
        claim_rows.append(
            f'<tr><td><code>{h(claim["id"])}</code></td><td>{h(claim["statement"])}</td>'
            f'<td>{h(json.dumps(claim["treatment"], ensure_ascii=False))}</td>'
            f'<td>{h(json.dumps(claim["baseline"], ensure_ascii=False))}</td>'
            f'<td>{h(json.dumps(claim["on"], ensure_ascii=False))}</td></tr>'
        )
    claims_html = ('<section><h2>Claims</h2><div class="table-wrap"><table><thead><tr>'
                   '<th>ID</th><th>Statement</th><th>Treatment</th><th>Baseline</th><th>Scope</th>'
                   '</tr></thead><tbody>'
                   + ("".join(claim_rows) or '<tr><td colspan="5">No claims specified.</td></tr>')
                   + "</tbody></table></div></section>")
    columns = run_columns(report)
    run_rows = []
    for run in report["runs"][:60]:
        run_rows.append("<tr>" + "".join(f"<td>{h(run.get(col, ''))}</td>" for col in columns) + "</tr>")
    runs_html = ('<section><h2>Runs</h2><div class="table-wrap"><table><thead><tr>'
                 + "".join(f"<th>{h(c)}</th>" for c in columns) + "</tr></thead><tbody>"
                 + "".join(run_rows) + "</tbody></table></div>"
                 + (f"<p>Showing first 60 of {len(report['runs'])} runs; see runs.csv for all.</p>"
                    if len(report["runs"]) > 60 else "") + "</section>")
    issue_rows = []
    for item in report["issues"]:
        issue_rows.append(
            f'<tr><td><span class="badge {h(item["severity"])}">{h(item["severity"])}</span></td>'
            f'<td><code>{h(item["code"])}</code></td><td>{h(item.get("claim") or "—")}</td>'
            f'<td>{h(item["message"])}</td><td>{h(item["hint"])}</td></tr>'
        )
    issues_html = ('<section><h2>Issues</h2><div class="table-wrap"><table><thead><tr>'
                   '<th>Severity</th><th>Code</th><th>Claim</th><th>Message</th><th>Hint</th>'
                   '</tr></thead><tbody>'
                   + ("".join(issue_rows) or '<tr><td colspan="5">No issues found.</td></tr>')
                   + "</tbody></table></div></section>")
    tail = """<div class="note">This is a planning matrix, not an executed experiment. Verify the
factor levels, seeds, and cost estimate against your real compute budget. Reports contain
experiment plans; keep private material local.
<br><br>这是实验计划矩阵，不是已完成的实验。请核对因子、种子和成本估算；报告含实验计划，私有材料请留在本地。</div></html>"""
    return head + cards + claims_html + runs_html + issues_html + tail


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    scan = sub.add_parser("scan", help="summarize factors, seeds, claims, and run count")
    scan.add_argument("spec", type=Path)
    scan.add_argument("--max-runs", type=int, default=500)
    plan_p = sub.add_parser("plan", help="generate runs.csv, plan.md, report.json/html")
    plan_p.add_argument("spec", type=Path)
    plan_p.add_argument("--out", type=Path, default=Path("out"))
    plan_p.add_argument("--max-runs", type=int, default=500)
    matrix = sub.add_parser("matrix", help="print the run matrix")
    matrix.add_argument("spec", type=Path)
    matrix.add_argument("--format", choices=["csv", "markdown"], default="markdown")
    matrix.add_argument("--max-runs", type=int, default=500)
    args = parser.parse_args(argv)
    try:
        if args.max_runs < 1:
            raise ValueError("--max-runs must be at least 1")
        spec = load_spec(args.spec)
        report = plan(spec, args.max_runs)
        if args.command == "scan":
            s = report["summary"]
            print(f"Factors: {len(spec['factors'])}  Seeds: {len(spec['seeds'])}  "
                  f"Runs: {s['runs']}  Claims: {s['claims']}  Cost: {s['total_cost']:g} {s['unit'] or ''}")
            for item in report["issues"]:
                print(f"  {item['severity']:<5} {item['code']} — {item['message']}")
            return 0
        if args.command == "matrix":
            if args.format == "csv":
                print(render_csv(report), end="")
            else:
                print(render_markdown(report), end="")
            return 0
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "runs.csv").write_text(render_csv(report), encoding="utf-8")
        (args.out / "plan.md").write_text(render_markdown(report), encoding="utf-8")
        (args.out / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        (args.out / "report.html").write_text(render_html(report), encoding="utf-8")
        s = report["summary"]
        print(f"RUNS {s['runs']}  CLAIMS {s['valid_claims']}/{s['claims']}  "
              f"COST {s['total_cost']:g} {s['unit'] or ''}  ERROR {s['errors']}  WARN {s['warnings']}")
        for item in report["issues"]:
            print(f"  {item['severity']:<5} {item['code']} {item.get('claim') or '-'} — {item['message']}")
        if s["errors"]:
            return 2
        if s["warnings"]:
            return 1
        return 0
    except (OSError, ValueError) as error:
        print(f"Input error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
