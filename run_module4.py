"""
Module 4 (Test Execution Engine) :
1. Health Check de l'API  2. Exécution de pytest sur generated_tests/  3. Rapport brut JSON.
"""
import argparse
import json
import sys
from pathlib import Path

from modules.executor import TestExecutor


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):  # évite UnicodeEncodeError (console Windows, redirection)
        sys.stdout.reconfigure(errors="replace")

    parser = argparse.ArgumentParser(description="Module 4 : Exécution automatique des tests")
    parser.add_argument("--config", default="config/config.json", help="Fichier de configuration")
    parser.add_argument("--tests-dir", default="generated_tests", help="Dossier des tests pytest")
    parser.add_argument("--output", default="reports/execution_report.json", help="Rapport JSON de sortie")
    parser.add_argument("--skip-health-check", action="store_true")
    parser.add_argument("--include-destructive", action="store_true",
                        help="Autorise les suppressions de données réelles (DELETE) : base de TEST uniquement")
    parser.add_argument("--category", action="append", choices=["positive", "negative", "boundary", "security"],
                        help="Limiter à une catégorie (répétable)")
    parser.add_argument("-k", dest="keyword", help="Limiter aux tests dont le nom contient ce texte")
    args = parser.parse_args()

    root = Path(__file__).parent
    config_path, tests_dir, output_path = (root / args.config), root / args.tests_dir, root / args.output

    if not config_path.exists():
        print(f"[ERREUR] Configuration introuvable : {config_path}")
        return 2
    if not tests_dir.exists():
        print(f"[ERREUR] Dossier introuvable : {tests_dir}. Lancez d'abord run_module3.py.")
        return 2

    executor = TestExecutor(json.loads(config_path.read_text(encoding="utf-8")), config_path)
    print("=" * 70)
    print("  MODULE 4 : EXÉCUTION AUTOMATIQUE DES TESTS (PYTEST)")
    print(f"  Cible : {executor.base_url}")
    print("=" * 70)

    report = executor.run(
        tests_dir=tests_dir, output_report=output_path, skip_health_check=args.skip_health_check,
        include_destructive=True if args.include_destructive else None,
        categories=args.category, keyword=args.keyword,
    )

    if not report.health_check_ok:
        print(f"\n[ERREUR] Health check échoué : {report.health_check_message}")
        print(f"Rapport enregistré dans : {output_path}")
        return 2

    print(f"\nHealth check OK : {report.health_check_url} ({report.health_check_message})")
    print("-" * 70)
    print(f"Résultats : {report.passed} PASSED | {report.failed} FAILED | "
          f"{report.skipped} SKIPPED | {report.errors} ERRORS "
          f"(Total : {report.total_tests} en {report.total_duration_ms} ms)")
    for cat, counts in sorted(report.by_category.items()):
        print(f"  {cat:<9} " + " | ".join(f"{k} {v}" for k, v in sorted(counts.items())))
    if report.execution_error:
        print(f"\n[ATTENTION] Campagne incomplète : {report.execution_error}")
    print(f"Rapport brut sauvegardé dans : {output_path}")
    return 3 if report.execution_error else 0


if __name__ == "__main__":
    sys.exit(main())
