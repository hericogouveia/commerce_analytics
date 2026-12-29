"""Resume a dbt test-only validation campaign without rebuilding models.

Legacy results are matched by current unique_id, not by a historical manifest
that was not retained. Reuse requires an explicit flag. New executions have
paired run_results and manifest artifacts and verified selections.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from typing import Any
from uuid import uuid4


ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "commerce_transform"
PROFILES = ROOT / "config"
TARGET = PROJECT / "target"
LEGACY_NAMES = (
    "run_results_financial_validation.json",
    "run_results_financial_retry.json",
)


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path: Path, value: Any) -> None:
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temp.replace(path)


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def json_digest(value: Any) -> str:
    return digest(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))


def invocation(artifact: dict[str, Any]) -> str | None:
    return artifact.get("metadata", {}).get("invocation_id")


def enabled_tests(manifest: dict[str, Any]) -> dict[str, Any]:
    return {
        uid: node for uid, node in manifest["nodes"].items()
        if node.get("resource_type") == "test" and node.get("config", {}).get("enabled", True)
    }


def graph_digest(manifest: dict[str, Any]) -> str:
    """Stable graph identity; omit runtime results, timestamps and compiled SQL."""
    nodes = {}
    for uid, node in manifest["nodes"].items():
        if node.get("resource_type") not in ("model", "test"):
            continue
        nodes[uid] = {
            key: node.get(key)
            for key in ("resource_type", "fqn", "raw_code", "checksum", "database", "schema", "alias", "test_metadata")
        }
        nodes[uid]["config"] = {
            key: node.get("config", {}).get(key)
            for key in ("enabled", "materialized", "severity", "warn_if", "error_if")
        }
        nodes[uid]["depends_on"] = sorted(node.get("depends_on", {}).get("nodes", []))
    sources = {
        uid: {key: node.get(key) for key in ("database", "schema", "identifier", "name", "source_name")}
        for uid, node in manifest.get("sources", {}).items()
    }
    return json_digest({
        "dbt_version": manifest.get("metadata", {}).get("dbt_version"),
        "nodes": nodes,
        "sources": sources,
    })


def source_digest(project: Path, profiles: Path) -> str:
    files = []
    for filename in ("dbt_project.yml", "packages.yml", "dependencies.yml", "selectors.yml", "package-lock.yml"):
        p = project / filename
        if p.is_file():
            files.append(p)
    for dirname in ("models", "macros", "tests", "seeds", "snapshots", "analyses", "dbt_packages"):
        base = project / dirname
        if base.is_dir():
            files += [p for p in base.rglob("*") if p.is_file()
                      and not any(x in (".git", "__pycache__", "target", "logs") for x in p.relative_to(base).parts)]
    profile = profiles / "profiles.yml"
    entries = [(str(p.relative_to(project)).replace("\\", "/"), digest(p.read_bytes()))
               for p in sorted(set(files))]
    if profile.is_file():
        entries.append(("config/profiles.yml", digest(profile.read_bytes())))
    return json_digest(entries)


def evidence_from(paths: list[tuple[Path, str]], tests: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Latest result wins, including failure. Only actual pass counts."""
    records = []
    for path, kind in paths:
        art = read_json(path)
        timestamp = art.get("metadata", {}).get("generated_at")
        if not timestamp:
            raise RuntimeError(f"Artefato sem generated_at: {path.name}")
        instant = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        if instant.tzinfo is None:
            instant = instant.replace(tzinfo=timezone.utc)
        records.append((instant, path, kind, art))
    latest = {}
    for instant, path, kind, art in sorted(records, key=lambda x: (x[0], str(x[1]))):
        for result in art.get("results", []):
            uid = result.get("unique_id")
            if uid not in tests:
                continue
            latest[uid] = {
                "status": result["status"],
                "kind": kind,
                "artifact": str(path),
                "invocation_id": invocation(art),
                "generated_at": art["metadata"]["generated_at"],
                "execution_seconds": result.get("execution_time"),
            }
    return latest


def collect_paths(session: Path, reuse: bool, target: Path = TARGET) -> list[tuple[Path, str]]:
    paths = []
    if reuse:
        legacy_dir = session / "legacy"
        if legacy_dir.is_dir():
            paths += [(legacy_dir / name, "legacy_id_match") for name in LEGACY_NAMES]
        else:
            paths += [(target / name, "legacy_id_match") for name in LEGACY_NAMES]
    for run_dir in sorted((session / "runs").glob("*")):
        if not run_dir.is_dir() or run_dir.name.startswith("."):
            continue
        selection = read_json(run_dir / "selection.json")
        run = read_json(run_dir / "run_results.json")
        manifest = read_json(run_dir / "manifest.json")
        if not invocation(run) or invocation(run) != invocation(manifest):
            raise RuntimeError(f"Artefatos novos incompatíveis: {run_dir.name}")
        actual = {r["unique_id"] for r in run.get("results", [])}
        if actual != set(selection["observed_ids"]) or not actual <= set(selection["requested_ids"]):
            raise RuntimeError(f"Seleção registrada incompatível: {run_dir.name}")
        if graph_digest(manifest) != read_json(session / "session.json")["graph_digest"]:
            raise RuntimeError(f"Manifesto de execução divergente: {run_dir.name}")
        paths.append((run_dir / "run_results.json", "paired_current_manifest"))
    return paths


def status_summary(tests: dict[str, Any], evidence: dict[str, Any]) -> dict[str, Any]:
    passed = {uid for uid, rec in evidence.items() if rec["status"] == "pass"}
    pending = sorted(set(tests) - passed, key=lambda uid: (tests[uid].get("original_file_path", ""), uid))
    status = Counter(rec["status"] for rec in evidence.values())
    return {
        "generated_at": now(),
        "tests_expected": len(tests),
        "passed": len(passed),
        "pending": len(pending),
        "legacy_passed": sum(evidence[uid]["kind"] == "legacy_id_match" for uid in passed),
        "fresh_passed": sum(evidence[uid]["kind"] == "paired_current_manifest" for uid in passed),
        "statuses": dict(status),
        "missing": len(set(tests) - set(evidence)),
        "pending_ids": pending,
        "complete": len(pending) == 0,
        "evidence": evidence,
        "legacy_limitation": "No paired historical manifest was retained; reuse assumes unchanged test logic, dependencies, and data.",
    }


def print_summary(summary: dict[str, Any]) -> None:
    print("\n=== COBERTURA DA VALIDACAO ===", flush=True)
    for label, key in (
        ("Testes no manifesto", "tests_expected"),
        ("Testes aprovados", "passed"),
        ("Evidencias anteriores reaproveitadas", "legacy_passed"),
        ("Testes novos aprovados", "fresh_passed"),
        ("Testes pendentes", "pending"),
    ):
        print(f"{label}: {summary[key]}", flush=True)


def selectors_for(ids: list[str], tests: dict[str, Any]) -> list[str]:
    selectors = []
    for uid in ids:
        fqn = tests[uid].get("fqn")
        if not fqn or not all(isinstance(x, str) and x for x in fqn):
            raise RuntimeError(f"FQN indisponivel: {uid}")
        selectors.append("fqn:" + ".".join(fqn))
    if len(set(selectors)) != len(ids):
        raise RuntimeError("FQNs duplicados; seleção não é inequívoca.")
    return selectors


def parse_ls(stdout: str) -> set[str]:
    ids = set()
    for line in stdout.splitlines():
        line = re.sub(r"\x1b\[[0-9;]*m", "", line).strip()
        if not line.startswith("{"):
            continue
        try:
            value = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict) and isinstance(value.get("unique_id"), str):
            ids.add(value["unique_id"])
    return ids


def check_selection(expected: set[str], selected: set[str]) -> None:
    if selected != expected:
        missing = sorted(expected - selected)
        extra = sorted(selected - expected)
        raise RuntimeError(
            f"Selecao divergente: {len(missing)} ausentes, {len(extra)} extras. "
            f"Ausentes: {missing[:5]}; extras: {extra[:5]}. Nenhum teste deste grupo executado."
        )


def init_or_check_session(session: Path, manifest: dict[str, Any], reuse: bool) -> dict[str, Any]:
    ref = session / "session.json"
    current = {
        "source_digest": source_digest(PROJECT, PROFILES),
        "graph_digest": graph_digest(manifest),
        "reuse_legacy": reuse,
    }
    if ref.is_file():
        old = read_json(ref)
        for key, value in current.items():
            if old.get(key) != value:
                raise RuntimeError(f"A campanha mudou ({key}). Nao misture evidencias de versoes distintas.")
        if reuse:
            for name, sha in old["legacy_sha256"].items():
                if digest((session / "legacy" / name).read_bytes()) != sha:
                    raise RuntimeError(f"Evidencia anterior alterada: {name}")
        return old

    session.mkdir(parents=True, exist_ok=True)
    if any(session.iterdir()):
        raise RuntimeError("Diretorio de campanha nao vazio sem sessao valida; preserve-o e use outro nome.")
    legacy_hashes = {}
    if reuse:
        (session / "legacy").mkdir()
        for name in LEGACY_NAMES:
            path = TARGET / name
            artifact = read_json(path)
            if not artifact.get("results"):
                raise RuntimeError(f"Artefato anterior vazio: {path}")
            if artifact.get("metadata", {}).get("dbt_version") != manifest.get("metadata", {}).get("dbt_version"):
                raise RuntimeError(f"Versao dbt divergente: {name}")
            shutil.copy2(path, session / "legacy" / name)
            legacy_hashes[name] = digest(path.read_bytes())
    shutil.copy2(TARGET / "manifest.json", session / "manifest_reference.json")
    (session / "runs").mkdir()
    current.update({"started_at": now(), "legacy_sha256": legacy_hashes})
    write_json(ref, current)
    return current


def archive_run(session: Path, requested: list[str], exit_code: int, previous_id: str | None) -> Path:
    run = read_json(TARGET / "run_results.json")
    manifest = read_json(TARGET / "manifest.json")
    current_id = invocation(run)
    if not current_id or current_id == previous_id or current_id != invocation(manifest):
        raise RuntimeError("Novo run_results.json nao confirmado ou manifesto divergente; grupo nao reaproveitado.")
    conf = read_json(session / "session.json")
    if source_digest(PROJECT, PROFILES) != conf["source_digest"] or graph_digest(manifest) != conf["graph_digest"]:
        raise RuntimeError("Definicoes alteradas durante a execucao; grupo nao reaproveitado.")
    results = run.get("results", [])
    observed = {r["unique_id"] for r in results}
    if not observed <= set(requested) or len(observed) != len(results):
        raise RuntimeError("Resultados nao correspondem a selecao pedida; grupo nao reaproveitado.")
    if exit_code == 0 and observed != set(requested):
        raise RuntimeError("Execucao terminou sem todos os resultados previstos.")
    marker = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "_" + uuid4().hex[:8]
    tmp = session / "runs" / ("." + marker)
    final = session / "runs" / marker
    tmp.mkdir()
    shutil.copy2(TARGET / "run_results.json", tmp / "run_results.json")
    shutil.copy2(TARGET / "manifest.json", tmp / "manifest.json")
    write_json(tmp / "selection.json", {
        "requested_ids": requested,
        "observed_ids": sorted(observed),
        "exit_code": exit_code,
        "archived_at": now(),
        "invocation_id": current_id,
    })
    tmp.rename(final)
    return final


def dbt_command(dbt: str, subcommand: str, args: list[str], quiet: bool = False) -> list[str]:
    return [dbt, *(["--quiet"] if quiet else []), subcommand,
            "--project-dir", str(PROJECT), "--profiles-dir", str(PROFILES), *args]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true", help="Execute somente os testes sem evidencia de PASS.")
    parser.add_argument("--reuse-financial-evidence", action="store_true", help="Aceitar a suposicao explicita de que os 276 testes historicos nao mudaram.")
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("--chunk-size", type=int, default=40)
    parser.add_argument("--session", default="quality_evidence_v05", help="Nome da campanha sob target/.")
    args = parser.parse_args()
    if not 1 <= args.threads <= 4 or not 1 <= args.chunk_size <= 100:
        parser.error("threads deve estar entre 1 e 4 e chunk-size entre 1 e 100")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", args.session):
        parser.error("Nome de sessao invalido.")
    session = TARGET / args.session
    if args.reuse_financial_evidence:
        print("ATENCAO: evidencias anteriores sem manifestos pareados serao reutilizadas por unique_id/status.")
        print("Pressuposto: logica, dependencias e dados correspondentes permanecem inalterados.")
    if args.execute:
        dbt = shutil.which("dbt")
        if not dbt:
            raise RuntimeError("dbt nao encontrado. Ative a .venv.")
        env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
        subprocess.run(dbt_command(dbt, "parse", []), cwd=ROOT, env=env, check=True)
    manifest = read_json(TARGET / "manifest.json")
    tests = enabled_tests(manifest)
    if not tests:
        raise RuntimeError("Nenhum teste habilitado no manifesto.")
    if args.execute or (session / "session.json").is_file():
        conf = init_or_check_session(session, manifest, args.reuse_financial_evidence)
    else:
        conf = None

    def refresh() -> dict[str, Any]:
        status = status_summary(tests, evidence_from(collect_paths(session, args.reuse_financial_evidence), tests))
        if args.execute:
            write_json(session / "progress.json", status)
        print_summary(status)
        return status

    status = refresh()
    if not args.execute or status["complete"]:
        return 0
    pending = status["pending_ids"]
    chunks = [pending[i:i+args.chunk_size] for i in range(0, len(pending), args.chunk_size)]
    for idx, requested in enumerate(chunks, 1):
        if source_digest(PROJECT, PROFILES) != conf["source_digest"]:
            raise RuntimeError("Arquivos do projeto alterados; campanha interrompida.")
        selectors = selectors_for(requested, tests)
        # Verify the selector expansion without querying the database.
        print(f"\n=== GRUPO {idx}/{len(chunks)}: {len(requested)} testes ===", flush=True)
        selected = subprocess.run(
            dbt_command(dbt, "ls", ["--resource-type", "test", "--output", "json",
                        "--output-keys", "unique_id", "--select", *selectors], quiet=True),
            cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        if selected.returncode:
            print(selected.stdout[-3000:], selected.stderr[-3000:], file=sys.stderr)
            raise RuntimeError("dbt ls falhou; nenhum teste selecionado foi iniciado.")
        check_selection(set(requested), parse_ls(selected.stdout))
        print("Selecao conferida; executando testes.", flush=True)
        previous = invocation(read_json(TARGET / "run_results.json")) if (TARGET / "run_results.json").exists() else None
        result = subprocess.run(
            dbt_command(dbt, "test", ["--threads", str(args.threads), "--select", *selectors]),
            cwd=ROOT, env=env,
        )
        archive = archive_run(session, requested, result.returncode, previous)
        print(f"Artefatos preservados: {archive}", flush=True)
        status = refresh()
        if result.returncode or set(requested).intersection(status["pending_ids"]):
            print("Grupo com testes nao aprovados. Corrija a causa e repita o comando; PASS anteriores serao preservados.", flush=True)
            return 2
    if not status["complete"]:
        raise RuntimeError("Campanha incompleta apos os grupos planejados.")
    print("\nVALIDACAO CONSOLIDADA COMPLETA. Nao foi realizado um build integral.", flush=True)
    print("Relatorio:", session / "progress.json", flush=True)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\nInterrompido. Grupos ja arquivados permanecem validos; repita o comando para retomar.", file=sys.stderr)
        raise SystemExit(130)
    except (RuntimeError, OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"ERRO: {exc}", file=sys.stderr)
        raise SystemExit(1)
