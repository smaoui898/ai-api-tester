"""
Script d'exécution du Module 2 (AI Engine) :
Lit config/parsed_api_spec.json et génère config/generated_scenarios.json.
"""
import argparse
import json
from pathlib import Path

from modules.analyzer.models import APISpecification
from modules.ai_engine import MultiLLMClient, ScenarioGenerator


def main() -> None:
    parser = argparse.ArgumentParser(description="Module 2 : Génération de scénarios par IA")
    parser.add_argument("--limit", type=int, default=3, help="Nombre max d'endpoints à traiter (0 = tous)")
    parser.add_argument("--filter", type=str, default=None, help="Filtrer les endpoints par sous-chaîne de path (ex: /api/auth)")
    parser.add_argument("--endpoints", nargs="+", default=None, help='Cibler des endpoints exacts (ex: "POST /api/societes" "PUT /api/societes/{id}")')
    args = parser.parse_args()

    root = Path(__file__).parent
    config_path = root / "config" / "config.json"
    spec_path = root / "config" / "parsed_api_spec.json"
    output_path = root / "config" / "generated_scenarios.json"

    if not spec_path.exists():
        print("❌ Fichier config/parsed_api_spec.json introuvable. Lancez d'abord main.py (Module 1).")
        return

    config = json.loads(config_path.read_text(encoding="utf-8"))
    spec = APISpecification(**json.loads(spec_path.read_text(encoding="utf-8")))

    llm_client = MultiLLMClient(config.get("llm", {}))
    generator = ScenarioGenerator(llm_client)

    limit = None if args.limit == 0 else args.limit
    print("=" * 70)
    print("  MODULE 2 : GÉNÉRATION DE SCÉNARIOS PAR IA (MULTI-LLM FALLBACK)")
    print(f"  Ordre configuré : {' -> '.join(llm_client.provider_order)}")
    print("=" * 70)

    try:
        test_plan = generator.generate_test_plan(
            spec, limit=limit, path_filter=args.filter, endpoints_filter=args.endpoints
        )
    except Exception as exc:
        print(f"\n❌ Échec du Module 2 :\n{exc}")
        return

    output_path.write_text(
        json.dumps(test_plan.model_dump(), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print("\n" + "=" * 70)
    print(f"✅ Terminé ! {test_plan.total_scenarios} scénarios générés pour {test_plan.total_endpoints} endpoints.")
    print(f"📄 Résultat sauvegardé dans : {output_path}")


if __name__ == "__main__":
    main()
