"""
Point d'entrée principal pour tester le Module 1 (OpenAPI Analyzer)
sur l'application Spring Boot 'inno'.
"""
import json
from pathlib import Path
from modules.analyzer import OpenAPIParser


def load_config() -> dict:
    config_path = Path(__file__).parent / "config" / "config.json"
    if not config_path.exists():
        raise FileNotFoundError(f"Fichier de configuration introuvable : {config_path}")
    with open(config_path, "r", encoding="utf-8") as f:
        return json.load(f)


def main():
    print("=" * 70)
    print("  TEST DU MODULE 1 : ANALYSEUR DE SPÉCIFICATION OPENAPI")
    print("=" * 70)

    # 1. Charger la configuration
    config = load_config()
    openapi_url = config.get("api", {}).get("openapi_url", "http://localhost:8080/v3/api-docs")
    print(f"\n[1] Chargement de la spécification depuis : {openapi_url}")

    # 2. Initialiser et exécuter le parser
    try:
        parser = OpenAPIParser(source=openapi_url)
        spec = parser.parse()
    except Exception as e:
        print(f"\n❌ Erreur lors de la récupération ou du parsing de l'OpenAPI : {e}")
        print("💡 Vérifiez que votre application Spring Boot 'inno' est bien lancée sur le port 8080.")
        return

    # 3. Afficher les métadonnées de l'API
    print(f"\n[2] Analyse réussie !")
    print(f"    • Titre de l'API : {spec.title}")
    print(f"    • Version        : {spec.version}")
    print(f"    • Total endpoints: {len(spec.endpoints)}")

    # 4. Afficher la liste détaillée des endpoints détectés
    print("\n[3] Endpoints extraits :")
    print("-" * 70)
    print(f"{'MÉTHODE':<8} {'ENDPOINT':<35} {'BODY REQUIS':<12} {'RÉPONSES'}")
    print("-" * 70)

    for ep in spec.endpoints:
        has_body = "Oui" if (ep.request_body and ep.request_body.required) else ("Optionnel" if ep.request_body else "Non")
        responses = ", ".join(ep.responses.keys()) if ep.responses else "N/A"
        print(f"{ep.method:<8} {ep.path:<35} {has_body:<12} {responses}")

    # 5. Exemple détaillé sur le premier endpoint avec Body (ex: /api/auth/login)
    print("\n[4] Focus sur un exemple d'endpoint avec Request Body :")
    post_endpoints = [ep for ep in spec.endpoints if ep.request_body and ep.request_body.properties]
    if post_endpoints:
        sample = post_endpoints[0]
        print(f"    Endpoint   : {sample.method} {sample.path}")
        print(f"    Champs req : {sample.request_body.required_fields}")
        print(f"    Propriétés : {list(sample.request_body.properties.keys())}")
        print(f"    Statuts exp: {sample.expected_statuses}")

    # 6. Sauvegarder la représentation structurée pour le Module 2 (AI Engine)
    output_cache = Path(__file__).parent / "config" / "parsed_api_spec.json"
    with open(output_cache, "w", encoding="utf-8") as f:
        json.dump(spec.model_dump(), f, indent=2, ensure_ascii=False)
    print(f"\n[5] Représentation intermédiaire sauvegardée dans : {output_cache.name}")
    print("\n✅ Module 1 opérationnel !")


if __name__ == "__main__":
    main()
