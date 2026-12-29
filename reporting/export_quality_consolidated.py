"""Export a truthful quality snapshot from a completed test-only campaign."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from decimal import Decimal
import json
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from reporting.validate_quality import (
    TARGET, PROJECT, PROFILES, collect_paths, enabled_tests, evidence_from,
    graph_digest, init_or_check_session, now, read_json, source_digest,
    status_summary, write_json,
)

OUTPUT = ROOT / "reporting" / "quality_summary.json"

CATALOG_SQL = """
SELECT current_database() AS database_name,
       n.nspname AS schema_name,
       c.relname AS relation_name,
       c.relkind AS relation_kind
FROM pg_catalog.pg_class c
JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
WHERE c.relkind IN ('r', 'p', 'v', 'm')
  AND n.nspname NOT IN ('pg_catalog', 'information_schema')
  AND n.nspname NOT LIKE 'pg_temp_%'
  AND n.nspname NOT LIKE 'pg_toast%'
"""


def model_catalog(manifest: dict[str, Any], catalog: list[dict[str, Any]]) -> list[dict[str, Any]]:
    actual = {
        (r["database_name"], r["schema_name"], r["relation_name"]): r["relation_kind"]
        for r in catalog
    }
    acceptable = {
        "table": {"r", "p"},
        "incremental": {"r", "p"},
        "view": {"v"},
        "materialized_view": {"m"},
    }
    details = []
    for uid, node in sorted(manifest["nodes"].items()):
        cfg = node.get("config", {})
        if node.get("resource_type") != "model" or not cfg.get("enabled", True):
            continue
        materialization = cfg.get("materialized")
        if materialization == "ephemeral":
            continue
        key = (node.get("database"), node.get("schema"), node.get("alias"))
        relkind = actual.get(key)
        status = (
            "missing" if relkind is None else
            "present" if relkind in acceptable.get(materialization, set()) else
            "materialization_mismatch"
        )
        details.append({
            "unique_id": uid,
            "name": node["name"],
            "schema": key[1],
            "relation": key[2],
            "materialization": materialization,
            "relation_kind": relkind,
            "status": status,
            "execution_seconds": None,
        })
    if not details:
        raise RuntimeError("Nenhum modelo materializado habilitado no manifesto.")
    return sorted(details, key=lambda row: row["name"])


def json_ready(value: Any) -> Any:
    def convert(obj):
        if isinstance(obj, (datetime, date)):
            return obj.isoformat()
        if isinstance(obj, Decimal):
            return str(obj)
        raise TypeError(f"Tipo nao serializavel: {type(obj).__name__}")
    return json.loads(json.dumps(value, default=convert, ensure_ascii=False))


def batch_snapshot(rows: list[dict[str, Any]], checked_at: str) -> dict[str, Any]:
    if not rows:
        raise RuntimeError("Nenhum lote encontrado para reconciliacao.")
    numbers = [r["batch_number"] for r in rows]
    if len(set(numbers)) != len(numbers):
        raise RuntimeError("Numeros de lote duplicados.")
    for r in rows:
        if r.get("reconciled") is not True or any(
            r.get("expected_" + metric) != r.get("actual_" + metric)
            or not isinstance(r.get("actual_" + metric), int)
            or r["actual_" + metric] < 0
            for metric in ("orders", "installments", "payments")
        ):
            raise RuntimeError(f"Lote nao reconciliado: {r['batch_number']}")
    return {
        "checked_at": checked_at,
        "total": len(rows),
        "reconciled": len(rows),
        "totals": {m: sum(r["actual_" + m] for r in rows)
                   for m in ("orders", "installments", "payments")},
        "details": json_ready(rows),
    }


def build_summary(manifest: dict[str, Any], progress: dict[str, Any],
                  models: list[dict[str, Any]], batches: dict[str, Any],
                  models_checked_at: str, exported_at: str) -> dict[str, Any]:
    tests = enabled_tests(manifest)
    evidence = progress["evidence"]
    missing = set(tests) - set(evidence)
    unapproved = [uid for uid in tests if uid in evidence and evidence[uid]["status"] != "pass"]
    if not tests or missing or unapproved or not progress["complete"]:
        raise RuntimeError(f"Campanha incompleta: {len(missing)} sem evidencia, {len(unapproved)} sem PASS.")
    if not models or any(row["status"] != "present" for row in models):
        bad = [(r["name"], r["status"]) for r in models if r["status"] != "present"]
        raise RuntimeError(f"Modelos ausentes ou com materializacao divergente: {bad}")
    if batches["reconciled"] != batches["total"] or not batches["total"]:
        raise RuntimeError("Reconciliacao de lotes incompleta.")

    test_types: dict[str, Counter] = defaultdict(Counter)
    kinds = Counter()
    grouped_runs = {}
    for uid, node in tests.items():
        record = evidence[uid]
        name = (node.get("test_metadata") or {}).get("name", "singular")
        test_types[name]["pass"] += 1
        kind = record["kind"]
        kinds[kind] += 1
        if not record.get("invocation_id"):
            raise RuntimeError(f"Evidencia sem invocation_id: {uid}")
        run_id = record["invocation_id"]
        row = grouped_runs.setdefault(run_id, {
            "invocation_id": run_id,
            "generated_at": record["generated_at"],
            "kind": kind,
            "approved_tests": 0,
        })
        if row["kind"] != kind or row["generated_at"] != record["generated_at"]:
            raise RuntimeError(f"Metadados divergentes na invocacao {run_id}")
        row["approved_tests"] += 1
    runs = sorted(grouped_runs.values(), key=lambda row: (row["generated_at"], row["invocation_id"]))
    legacy_count = kinds["legacy_id_match"]
    fresh_count = kinds["paired_current_manifest"]
    if legacy_count + fresh_count != len(tests):
        raise RuntimeError("Tipos de evidencia nao reconhecidos.")
    return {
        "schema_version": 2,
        "validation_scope": "consolidated_tests_and_model_catalog",
        "generated_at": exported_at,
        "dbt_version": manifest.get("metadata", {}).get("dbt_version"),
        "validation_success": True,
        "build_success": None,
        "execution_seconds": None,
        "total_resources": len(models) + len(tests),
        "models": {
            "total": len(models),
            "present": len(models),
            "checked_at": models_checked_at,
            "status": {"present": len(models)},
            "materializations": dict(Counter(r["materialization"] for r in models)),
        },
        "tests": {
            "total": len(tests), "passed": len(tests), "status": {"pass": len(tests)},
            "pass_rate": 100.0,
            "by_type": {name: dict(counts) for name, counts in sorted(test_types.items())},
        },
        "evidence": {
            "legacy_passed": legacy_count,
            "fresh_passed": fresh_count,
            "executions": len(runs),
            "first_at": runs[0]["generated_at"],
            "last_at": runs[-1]["generated_at"],
            "runs": runs,
            "legacy_manifest_paired": False if legacy_count else None,
            "legacy_limitation": (
                "Evidencias anteriores reconciliadas por unique_id e status, sem manifesto "
                "historico pareado; presume-se que definicoes, dependencias e dados nao mudaram."
                if legacy_count else None
            ),
            "scope_note": "Modelos conferidos no catalogo; nenhum build completo foi executado nesta campanha.",
        },
        "batches": batches,
        "model_details": models,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", default="quality_evidence_v05")
    args = parser.parse_args()
    if not args.session or not all(c.isascii() and (c.isalnum() or c in "_-") for c in args.session):
        parser.error("Nome de sessao invalido.")
    session = TARGET / args.session
    ref = session / "session.json"
    if not ref.is_file():
        raise RuntimeError("Campanha de validacao nao encontrada.")
    settings = read_json(ref)
    manifest = read_json(TARGET / "manifest.json")
    # Re-verify source fingerprints and legacy file integrity. Do not start
    # a new validation campaign and do not rely on an editable progress.json.
    init_or_check_session(session, manifest, settings["reuse_legacy"])
    tests = enabled_tests(manifest)
    progress = status_summary(tests, evidence_from(
        collect_paths(session, settings["reuse_legacy"]), tests))
    if not progress["complete"]:
        raise RuntimeError(f"Campanha incompleta: {progress['pending']} testes ainda pendentes.")

    from api.database import query
    from api.routers.quality import reconcile_batches_live

    print("Conferindo as relacoes materializadas no catalogo do PostgreSQL...", flush=True)
    models = model_catalog(manifest, query(CATALOG_SQL))
    models_checked_at = now()
    bad = [(r["name"], r["status"]) for r in models if r["status"] != "present"]
    if bad:
        raise RuntimeError(f"Modelos ausentes ou divergentes: {bad}")
    print(f"Modelos disponiveis: {len(models)}", flush=True)
    print("Reconciliando lotes nas fatos V2 (pode levar alguns minutos)...", flush=True)
    batches = batch_snapshot(reconcile_batches_live(), now())
    if source_digest(PROJECT, PROFILES) != settings["source_digest"] or graph_digest(
            read_json(TARGET / "manifest.json")) != settings["graph_digest"]:
        raise RuntimeError("Definicoes alteradas durante exportacao.")
    summary = build_summary(manifest, progress, models, batches, models_checked_at, now())
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    # Only publish after all validations succeed; prior summary remains on error.
    write_json(OUTPUT, summary)
    print("\n=== RELATORIO CONSOLIDADO ===")
    print("Modelos disponiveis:", summary["models"]["present"])
    print("Testes aprovados:", summary["tests"]["passed"])
    print("Evidencias anteriores:", summary["evidence"]["legacy_passed"])
    print("Testes novos:", summary["evidence"]["fresh_passed"])
    print("Execucoes com evidencias:", summary["evidence"]["executions"])
    print("Lotes reconciliados:", summary["batches"]["reconciled"])
    print("Totais dos lotes:", summary["batches"]["totals"])
    print("Recursos conferidos:", summary["total_resources"])
    print("Build completo nesta campanha: nao")
    print("Arquivo:", OUTPUT)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RuntimeError, OSError, ValueError) as exc:
        print(f"ERRO: {exc}", file=sys.stderr)
        raise SystemExit(1)
