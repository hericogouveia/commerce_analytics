import json
from pathlib import Path
import tempfile
import unittest

from reporting.validate_quality import (
    check_selection, enabled_tests, evidence_from, graph_digest,
    parse_ls, selectors_for, status_summary,
)


class QualityValidationRunnerTests(unittest.TestCase):
    def setUp(self):
        self.tests = {
            "test.p.alpha": {"resource_type": "test", "fqn": ["p", "alpha"], "config": {"enabled": True}},
            "test.p.beta": {"resource_type": "test", "fqn": ["p", "beta"], "config": {"enabled": True}},
            "test.p.gamma": {"resource_type": "test", "fqn": ["p", "gamma"], "config": {"enabled": True}},
        }

    def test_latest_result_and_missing_coverage(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory)
            old = p / "old.json"
            retry = p / "retry.json"
            old.write_text(json.dumps({
                "metadata": {"generated_at": "2026-12-28T12:00:00Z"},
                "results": [
                    {"unique_id": "test.p.alpha", "status": "error"},
                    {"unique_id": "test.p.beta", "status": "pass"},
                    {"unique_id": "test.p.foreign", "status": "pass"},
                ],
            }))
            retry.write_text(json.dumps({
                "metadata": {"generated_at": "2026-12-28T12:01:00Z"},
                "results": [{"unique_id": "test.p.alpha", "status": "pass"}],
            }))
            latest = evidence_from([(retry, "paired_current_manifest"),
                                    (old, "legacy_id_match")], self.tests)
            summary = status_summary(self.tests, latest)
            self.assertEqual(summary["passed"], 2)
            self.assertEqual(summary["legacy_passed"], 1)
            self.assertEqual(summary["fresh_passed"], 1)
            self.assertEqual(summary["pending_ids"], ["test.p.gamma"])

            retry.write_text(json.dumps({
                "metadata": {"generated_at": "2026-12-28T12:01:00Z"},
                "results": [{"unique_id": "test.p.beta", "status": "fail"}],
            }))
            failed = status_summary(self.tests, evidence_from(
                [(old, "legacy_id_match"), (retry, "paired_current_manifest")], self.tests))
            self.assertEqual(failed["passed"], 0)

    def test_exact_selection(self):
        ids = ["test.p.alpha", "test.p.beta"]
        self.assertEqual(selectors_for(ids, self.tests), ["fqn:p.alpha", "fqn:p.beta"])
        selected = parse_ls('noise\n{"unique_id":"test.p.alpha"}\n{"unique_id":"test.p.beta"}\n')
        check_selection(set(ids), selected)
        with self.assertRaises(RuntimeError):
            check_selection(set(ids), {"test.p.alpha", "test.p.gamma"})

    def test_disabled_and_non_test_nodes_excluded(self):
        manifest = {"nodes": {**self.tests,
                    "model.p.x": {"resource_type": "model"},
                    "test.p.disabled": {"resource_type": "test", "config": {"enabled": False}}}}
        self.assertEqual(set(enabled_tests(manifest)), set(self.tests))

    def test_graph_fingerprint_ignores_runtime_metadata(self):
        a = {"metadata": {"dbt_version": "1.12.8", "invocation_id": "one"},
             "nodes": {"test.p.alpha": {**self.tests["test.p.alpha"], "raw_code": "select 1"}}}
        b = json.loads(json.dumps(a))
        b["metadata"]["invocation_id"] = "two"
        b["nodes"]["test.p.alpha"]["compiled_code"] = "select 1"
        self.assertEqual(graph_digest(a), graph_digest(b))
        b["nodes"]["test.p.alpha"]["raw_code"] = "select 2"
        self.assertNotEqual(graph_digest(a), graph_digest(b))


if __name__ == "__main__":
    unittest.main()
