"""Tests for the AblationPlan experiment matrix planner."""
import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "ablation-plan" / "scripts" / "ablation_plan.py"
spec = importlib.util.spec_from_file_location("ablation_plan", SCRIPT)
ap = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ap)


def base_spec(**overrides):
    data = {
        "title": "Plan",
        "factors": {"method": ["baseline", "method_b", "ablation_a"], "dataset": ["easy", "hard"]},
        "seeds": [1, 2],
        "claims": [
            {"id": "C1", "statement": "B beats baseline", "treatment": {"method": "method_b"},
             "baseline": {"method": "baseline"}, "on": {"dataset": "hard"}},
        ],
        "budget": {"cost_per_run": 2.0, "limit": 100, "unit": "GPU-hours"},
    }
    data.update(overrides)
    return data


def run(args):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = ap.main(args)
    return code, out.getvalue(), err.getvalue()


def write(root, name, content):
    path = root / name
    path.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")
    return path


class AblationPlanTests(unittest.TestCase):
    def test_load_spec_and_defaults(self):
        with tempfile.TemporaryDirectory() as temp:
            path = write(Path(temp), "spec.json", base_spec())
            spec = ap.load_spec(path)
        self.assertEqual(spec["title"], "Plan")
        self.assertEqual(spec["seeds"], ["1", "2"])
        self.assertEqual(spec["budget"]["cost_per_run"], 2.0)
        self.assertEqual(spec["budget"]["unit"], "GPU-hours")

    def test_invalid_specs(self):
        bad = [
            {},
            {"factors": {}, "seeds": [1]},
            {"factors": {"m": []}, "seeds": [1]},
            {"factors": {"m": ["a", "a"]}, "seeds": [1]},
            {"factors": {"m": ["a"]}, "seeds": []},
            {"factors": {"m": ["a"]}, "seeds": [1, 1]},
            {"factors": {"m": ["a"]}, "seeds": [1], "budget": {"cost_per_run": -1}},
            {"factors": {"m": ["a"]}, "seeds": [1], "claims": "nope"},
        ]
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for index, item in enumerate(bad):
                path = write(root, f"bad{index}.json", item)
                with self.assertRaises(ValueError, msg=repr(item)):
                    ap.load_spec(path)

    def test_expand_runs(self):
        spec = ap.load_spec(write(Path(tempfile.mkdtemp()), "s.json", base_spec()))
        runs = ap.expand_runs(spec)
        self.assertEqual(len(runs), 3 * 2 * 2)
        self.assertEqual(list(runs[0]), ["run_id", "seed", "method", "dataset", "cost", "status"])
        self.assertEqual(runs[0]["run_id"], "R0001")
        self.assertEqual(runs[-1]["run_id"], f"R{len(runs):04d}")
        self.assertEqual(runs[0]["method"], "baseline")
        self.assertEqual(runs[0]["dataset"], "easy")
        self.assertEqual(runs[0]["seed"], "1")

    def test_max_runs_error(self):
        with tempfile.TemporaryDirectory() as temp:
            spec = ap.load_spec(write(Path(temp), "spec.json", base_spec()))
            with self.assertRaises(ValueError):
                ap.expand_runs(spec, max_runs=5)

    def test_claim_validation_errors(self):
        cases = [
            ({"id": "C1", "treatment": {"unknown": "x"}, "baseline": {"method": "baseline"}}, "UNKNOWN_FACTOR"),
            ({"id": "C1", "treatment": {"method": "nope"}, "baseline": {"method": "baseline"}}, "UNKNOWN_LEVEL"),
            ({"id": "C1", "treatment": {"method": "baseline"}, "baseline": {"method": "baseline"}}, "SAME_CONFIG"),
            ({"id": "C1", "treatment": {}, "baseline": {"method": "baseline"}}, "MISSING_CLAIM_CONFIG"),
            ({"id": "C1", "treatment": {"method": "method_b"}}, "MISSING_CLAIM_CONFIG"),
            ({"id": "C1", "treatment": {"method": "method_b"}, "baseline": {"method": "baseline"}, "on": []}, "INVALID_SCOPE"),
            ({"id": "C1", "treatment": {"method": "method_b"}, "baseline": {"method": "baseline"}, "on": {"dataset": "nope"}}, "UNKNOWN_LEVEL"),
        ]
        for claim, code in cases:
            spec = ap.load_spec(write(Path(tempfile.mkdtemp()), "s.json", base_spec(claims=[claim])))
            issues = []
            ap.validate_claims(spec, issues)
            self.assertIn(code, [i["code"] for i in issues], claim)

    def test_duplicate_claim_id(self):
        claim = {"id": "C1", "treatment": {"method": "method_b"}, "baseline": {"method": "baseline"}}
        spec = ap.load_spec(write(Path(tempfile.mkdtemp()), "s.json", base_spec(claims=[claim, claim])))
        issues = []
        valid = ap.validate_claims(spec, issues)
        self.assertIn("DUPLICATE_CLAIM", [i["code"] for i in issues])
        self.assertEqual(len(valid), 1)

    def test_plan_clean_and_budget(self):
        spec = ap.load_spec(write(Path(tempfile.mkdtemp()), "s.json", base_spec()))
        report = ap.plan(spec)
        self.assertEqual(report["issues"], [])
        self.assertEqual(report["summary"]["runs"], 12)
        self.assertEqual(report["summary"]["valid_claims"], 1)
        self.assertEqual(report["summary"]["total_cost"], 24.0)

        spec = ap.load_spec(write(Path(tempfile.mkdtemp()), "s.json", base_spec(
            budget={"cost_per_run": 2.0, "limit": 10, "unit": "GPU-hours"})))
        report = ap.plan(spec)
        self.assertIn("OVER_BUDGET", [i["code"] for i in report["issues"]])
        self.assertEqual(report["summary"]["warnings"], 1)

        spec = ap.load_spec(write(Path(tempfile.mkdtemp()), "s.json", base_spec(budget=None)))
        report = ap.plan(spec)
        self.assertNotIn("OVER_BUDGET", [i["code"] for i in report["issues"]])
        self.assertIsNone(report["summary"]["unit"])

    def test_no_claims_info(self):
        spec = ap.load_spec(write(Path(tempfile.mkdtemp()), "s.json", base_spec(claims=[])))
        report = ap.plan(spec)
        self.assertIn("NO_CLAIMS", [i["code"] for i in report["issues"] if i["severity"] == "INFO"])

    def test_csv_and_markdown(self):
        spec = ap.load_spec(write(Path(tempfile.mkdtemp()), "s.json", base_spec()))
        report = ap.plan(spec)
        csv_text = ap.render_csv(report)
        self.assertTrue(csv_text.startswith("run_id,method,dataset,seed,cost,status\n"))
        self.assertIn("R0001,baseline,easy,1,2.0,planned", csv_text)
        md = ap.render_markdown(report, max_rows=3)
        self.assertIn("# Experiment plan", md)
        self.assertIn("| C1 |", md)
        self.assertIn("Showing first 3 of 12 runs", md)

    def test_html_escaping(self):
        spec = ap.load_spec(write(Path(tempfile.mkdtemp()), "s.json", base_spec(
            claims=[{"id": "C1", "statement": "<script>alert(1)</script>",
                     "treatment": {"method": "method_b"}, "baseline": {"method": "baseline"}}])))
        report = ap.plan(spec)
        html = ap.render_html(report)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", html)
        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertIn("ABLATION PLAN", html)

    def test_cli_exit_codes_and_outputs(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            clean = write(root, "clean.json", base_spec())
            code, stdout, _ = run(["plan", str(clean), "--out", str(root / "out")])
            self.assertEqual(code, 0, stdout)
            for name in ("runs.csv", "plan.md", "report.json", "report.html"):
                self.assertTrue((root / "out" / name).exists(), name)
            report = json.loads((root / "out" / "report.json").read_text(encoding="utf-8"))
            self.assertEqual(set(report["summary"]),
                             {"runs", "errors", "warnings", "infos", "claims", "valid_claims",
                              "total_cost", "unit", "budget_limit"})

            over = write(root, "over.json", base_spec(budget={"cost_per_run": 2.0, "limit": 10, "unit": "h"}))
            code, stdout, _ = run(["plan", str(over), "--out", str(root / "out2")])
            self.assertEqual(code, 1, stdout)

            bad = write(root, "bad.json", base_spec(claims=[{"id": "C1", "treatment": {"method": "nope"},
                                                             "baseline": {"method": "baseline"}}]))
            code, stdout, _ = run(["plan", str(bad), "--out", str(root / "out3")])
            self.assertEqual(code, 2, stdout)

    def test_scan_matrix_and_invalid(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            spec = write(root, "spec.json", base_spec())
            code, stdout, _ = run(["scan", str(spec)])
            self.assertEqual(code, 0)
            self.assertIn("Runs: 12", stdout)
            code, stdout, _ = run(["matrix", str(spec), "--format", "csv"])
            self.assertEqual(code, 0)
            self.assertIn("run_id,method,dataset,seed,cost,status", stdout)
            code, stdout, _ = run(["matrix", str(spec), "--format", "markdown"])
            self.assertEqual(code, 0)
            self.assertIn("## Runs", stdout)
            self.assertEqual(run(["scan", str(root / "missing.json")])[0], 2)
            self.assertEqual(run(["plan", str(spec), "--max-runs", "0"])[0], 2)


if __name__ == "__main__":
    unittest.main()
