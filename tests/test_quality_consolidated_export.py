from unittest import TestCase

from reporting.export_quality_consolidated import batch_snapshot, build_summary, model_catalog


class QualityConsolidatedExportTests(TestCase):
    def setUp(self):
        self.manifest = {
            "metadata": {"dbt_version": "1.12.8"},
            "nodes": {
                "model.p.fact": {
                    "resource_type": "model", "name": "fact", "database": "commerce",
                    "schema": "gold", "alias": "fact", "config": {"materialized": "incremental"},
                },
                "model.p.dim": {
                    "resource_type": "model", "name": "dim", "database": "commerce",
                    "schema": "gold", "alias": "dim", "config": {"materialized": "view"},
                },
                "test.p.a": {"resource_type": "test", "test_metadata": {"name": "not_null"}},
                "test.p.b": {"resource_type": "test"},
            },
        }
        self.catalog = [
            {"database_name": "commerce", "schema_name": "gold", "relation_name": "fact", "relation_kind": "r"},
            {"database_name": "commerce", "schema_name": "gold", "relation_name": "dim", "relation_kind": "v"},
        ]
        self.progress = {
            "complete": True,
            "evidence": {
                "test.p.a": {"status": "pass", "kind": "legacy_id_match",
                             "invocation_id": "prior", "generated_at": "2026-12-28T10:00:00Z"},
                "test.p.b": {"status": "pass", "kind": "paired_current_manifest",
                             "invocation_id": "fresh", "generated_at": "2026-12-28T12:00:00Z"},
            },
        }
        self.rows = [{
            "batch_number": 1, "expected_orders": 10, "actual_orders": 10,
            "expected_installments": 30, "actual_installments": 30,
            "expected_payments": 33, "actual_payments": 33, "reconciled": True,
        }]

    def test_catalog_checks_actual_materialization(self):
        details = model_catalog(self.manifest, self.catalog)
        self.assertEqual({r["status"] for r in details}, {"present"})
        bad = model_catalog(self.manifest, [{**self.catalog[0], "relation_kind": "v"}])
        self.assertEqual({r["status"] for r in bad}, {"missing", "materialization_mismatch"})

    def test_summary_does_not_claim_build_or_model_execution(self):
        result = build_summary(
            self.manifest, self.progress, model_catalog(self.manifest, self.catalog),
            batch_snapshot(self.rows, "checked"), "checked", "exported",
        )
        self.assertIsNone(result["build_success"])
        self.assertTrue(result["validation_success"])
        self.assertEqual(result["total_resources"], 4)
        self.assertEqual(result["models"]["present"], 2)
        self.assertEqual(result["evidence"]["legacy_passed"], 1)
        self.assertEqual(result["evidence"]["fresh_passed"], 1)
        self.assertEqual(sum(r["approved_tests"] for r in result["evidence"]["runs"]), 2)
        self.assertTrue(all(r["execution_seconds"] is None for r in result["model_details"]))

    def test_refuses_missing_test_and_model(self):
        batches = batch_snapshot(self.rows, "checked")
        with self.assertRaises(RuntimeError):
            build_summary(self.manifest, {"complete": False, "evidence": {}},
                          model_catalog(self.manifest, self.catalog), batches, "checked", "exported")
        with self.assertRaises(RuntimeError):
            build_summary(self.manifest, self.progress,
                          model_catalog(self.manifest, self.catalog[:1]), batches, "checked", "exported")

    def test_refuses_inconsistent_batch(self):
        with self.assertRaises(RuntimeError):
            batch_snapshot([{**self.rows[0], "actual_orders": 9}], "checked")
        with self.assertRaises(RuntimeError):
            batch_snapshot(self.rows + self.rows, "checked")
