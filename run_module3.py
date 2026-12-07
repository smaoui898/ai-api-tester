"""
Script d'exécution du Module 3 (Test Generator) :
Lit config/generated_scenarios.json et génère les fichiers pytest dans generated_tests/.
"""
import argparse
import json
from pathlib import Path

from modules.ai_engine.models import TestPlan
from modules.analyzer.models import APISpecification
from modules.generator import PytestCodeGenerator


def main() -> None:
    parser = argparse.ArgumentParser(description="Module 3 : Génération des tests pytest")
    parser.add_argument(
        "--scenarios",
        type=str,
        default="config/generated_scenarios.json",
        help="Chemin vers le plan de scénarios JSON du Module 2",
    )
    parser.add_argument(
        "--output",
        type=str,
        default="generated_tests",
        help="Dossier cible des fichiers pytest générés",
    )
    args = parser.parse_args()

    root = Path(__file__).parent
    scenarios_path = root / args.scenarios
    spec_path = root / "config" / "parsed_api_spec.json"
    output_dir = root / args.output

    if not scenarios_path.exists():
        print(f"❌ Fichier introuvable : {scenarios_path}. Lancez d'abord run_module2.py.")
        return

    test_plan = TestPlan(**json.loads(scenarios_path.read_text(encoding="utf-8")))
    spec = None
    if spec_path.exists():
        spec = APISpecification(**json.loads(spec_path.read_text(encoding="utf-8")))

    print("=" * 70)
    print("  MODULE 3 : GÉNÉRATION DU CODE DE TEST (PYTEST + REQUESTS)")
    print("=" * 70)

    generator = PytestCodeGenerator(spec=spec)
    summary = generator.generate(test_plan=test_plan, output_dir=output_dir, clean=True)

    total_tests = sum(summary.values())
    print(f"\n✅ Génération terminée : {total_tests} tests générés dans '{output_dir.name}/'")
    print("   • conftest.py (authentification JWT + résolution des placeholders)")
    for fname, count in summary.items():
        print(f"   • {fname} ({count} tests)")
    print(f"\n💡 Pour lancer les tests : .\\venv\\Scripts\\pytest.exe {args.output}/ -v")


if __name__ == "__main__":
    main()
