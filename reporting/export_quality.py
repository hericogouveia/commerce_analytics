import json

from pathlib import Path
from collections import Counter, defaultdict


ROOT = Path(__file__).resolve().parents[1]

TARGET = ROOT / "commerce_transform" / "target"
OUTPUT = ROOT / "reporting" / "quality_summary.json"


def read_json(path):

    if not path.is_file():
        raise FileNotFoundError(path)

    return json.loads(
        path.read_text(encoding="utf-8")
    )


manifest = read_json(TARGET / "manifest.json")
run = read_json(TARGET / "run_results.json")

nodes = manifest["nodes"]
results = run["results"]

manifest_metadata = manifest.get("metadata", {})
run_metadata = run.get("metadata", {})

manifest_id = manifest_metadata.get("invocation_id")
run_id = run_metadata.get("invocation_id")

if manifest_id and run_id and manifest_id != run_id:
    raise RuntimeError(
        "Os artefatos pertencem a execucoes diferentes."
    )


expected_ids = {
    uid
    for uid, node in nodes.items()
    if node["resource_type"] in ("model", "test")
    and node.get("config", {}).get("enabled", True)
    and node.get("config", {}).get("materialized") != "ephemeral"
}

executed_ids = {
    result["unique_id"]
    for result in results
}

missing_ids = expected_ids - executed_ids

if missing_ids:
    raise RuntimeError(
        "Execucao parcial detectada. "
        f"{len(missing_ids)} recursos nao executados."
    )


model_status = Counter()
test_status = Counter()
materializations = Counter()

test_types = defaultdict(Counter)

model_details = []


for result in results:

    node = nodes.get(result["unique_id"])

    if node is None:
        continue

    resource_type = node["resource_type"]
    status = result["status"]

    execution_time = round(
        result.get("execution_time", 0), 3
    )

    if resource_type == "model":

        materialized = node.get(
            "config", {}
        ).get("materialized", "unknown")

        model_status[status] += 1
        materializations[materialized] += 1

        model_details.append({
            "name": node["name"],
            "materialization": materialized,
            "status": status,
            "execution_seconds": execution_time
        })

    elif resource_type == "test":

        test_status[status] += 1

        metadata = node.get("test_metadata") or {}

        test_type = metadata.get(
            "name",
            "singular"
        )

        test_types[test_type][status] += 1


total_models = sum(model_status.values())
total_tests = sum(test_status.values())

successful_models = model_status.get("success", 0)
passed_tests = test_status.get("pass", 0)


summary = {

    "generated_at": run_metadata.get("generated_at"),

    "dbt_version": run_metadata.get("dbt_version"),

    "execution_seconds": round(
        run.get("elapsed_time", 0), 2
    ),

    "build_success": (
        successful_models == total_models
        and passed_tests == total_tests
    ),

    "total_operations": total_models + total_tests,

    "models": {
        "total": total_models,
        "status": dict(model_status),
        "materializations": dict(materializations)
    },

    "tests": {
        "total": total_tests,
        "passed": passed_tests,
        "status": dict(test_status),

        "pass_rate": round(
            passed_tests / total_tests * 100, 2
        ) if total_tests else 0,

        "by_type": {
            name: dict(counts)

            for name, counts
            in sorted(test_types.items())
        }
    },

    "model_details": sorted(
        model_details,
        key=lambda item: item["name"]
    )

}


OUTPUT.parent.mkdir(
    parents=True,
    exist_ok=True
)

OUTPUT.write_text(
    json.dumps(
        summary,
        indent=2,
        ensure_ascii=False
    ),
    encoding="utf-8"
)


print("Resumo de qualidade exportado.")
print("Modelos:", total_models)
print("Testes:", total_tests)
print("Testes aprovados:", passed_tests)
print("Operacoes:", summary["total_operations"])
print("Arquivo:", OUTPUT)