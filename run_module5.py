"""
Script d'exécution du Module 5 (Validation des Réponses, Métriques & Dashboard) :
Lit config/parsed_api_spec.json + reports/execution_report.json
et génère reports/validation_report.json + reports/dashboard.html.
"""
import argparse
import json
from pathlib import Path

from modules.analyzer.models import APISpecification
from modules.validator import ContractValidator, render_html_dashboard


def main() -> None:
    parser = argparse.ArgumentParser(description="Module 5 : Validation, métriques & dashboard")
    parser.add_argument("--config", type=str, default="config/config.json", help="Configuration")
    parser.add_argument("--spec", type=str, default="config/parsed_api_spec.json", help="Spécification parsée (Module 1)")
    parser.add_argument("--execution", type=str, default="reports/execution_report.json", help="Rapport brut (Module 4)")
    parser.add_argument("--output-json", type=str, default="reports/validation_report.json", help="Métriques JSON")
    parser.add_argument("--output-html", type=str, default="reports/dashboard.html", help="Tableau de bord HTML")
    args = parser.parse_args()

    root = Path(__file__).parent
    config_path = root / args.config
    spec_path = root / args.spec
    exec_path = root / args.execution
    out_json = root / args.output_json
    out_html = root / args.output_html

    if not spec_path.exists():
        print(f"❌ Spécification introuvable : {spec_path}. Lancez d'abord main.py (Module 1).")
        return
    if not exec_path.exists():
        print(f"❌ Rapport d'exécution introuvable : {exec_path}. Lancez d'abord run_module4.py.")
        return

    config = json.loads(config_path.read_text(encoding="utf-8"))
    allow_null = bool(config.get("validation", {}).get("allow_null", False))

    spec = APISpecification(**json.loads(spec_path.read_text(encoding="utf-8")))
    exec_report = json.loads(exec_path.read_text(encoding="utf-8"))

    validator = ContractValidator(spec=spec, allow_null=allow_null)
    metrics = validator.evaluate(exec_report)

    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(metrics.model_dump_json(indent=2), encoding="utf-8")
    out_html.write_text(render_html_dashboard(metrics), encoding="utf-8")

    print("=" * 70)
    print("  MODULE 5 : VALIDATION DES RÉPONSES & MÉTRIQUES")
    print("=" * 70)
    print(f"API                     : {metrics.api_title} (v{metrics.api_version})")
    print(f"Taux de réussite        : {metrics.pass_rate_pct}% ({metrics.passed}/{metrics.total_tests} PASSED)")
    print(f"Couverture endpoints    : {metrics.endpoint_coverage_pct}% ({metrics.tested_endpoints}/{metrics.total_openapi_endpoints})")
    print(f"Conformité schémas JSON : {metrics.contract_compliance_pct}% ({metrics.schema_compliant_count}/{metrics.schemas_validated})")
    print(f"Écarts détectés         : {len(metrics.discrepancies)} (5xx : {metrics.server_5xx_count})")
    print(f"Latence moyenne / max   : {metrics.avg_response_time_ms} ms / {metrics.max_response_time_ms} ms")
    print("-" * 70)
    print(f"📄 Rapport JSON : {out_json}")
    print(f"🌐 Dashboard    : {out_html}")


if __name__ == "__main__":
    main()
