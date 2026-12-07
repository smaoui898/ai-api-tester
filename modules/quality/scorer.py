"""
Calculateur déterministe de l'API Quality Score (0 à 100), indépendant de l'IA.
Évalue : Naming conventions, HTTP semantics, Documentation, Response codes,
Error handling, Schema consistency et Versioning.
"""
import re
from typing import Any, Dict, List
from modules.analyzer.models import APISpecification


def compute_quality_score(spec: APISpecification) -> Dict[str, Any]:
    endpoints = spec.endpoints
    total = len(endpoints)
    issues: List[Dict[str, str]] = []

    if total == 0:
        return {
            "overall_score": 0,
            "categories": [],
            "issues": [
                {
                    "category": "Documentation",
                    "message": "Aucun endpoint détecté dans la spécification.",
                    "suggestion": "Vérifiez que la section paths contient au moins une route.",
                }
            ],
        }

    # 1. Naming conventions (15 pts) : lowercase, plurals/resources, no verbs in paths
    verb_pattern = re.compile(r"/(get|create|update|delete|fetch|add|remove)[A-Za-z]*", re.I)
    bad_naming = [ep for ep in endpoints if verb_pattern.search(ep.path) or "_" in ep.path]
    naming_score = max(0, round(15 * (1 - len(bad_naming) / total)))
    if bad_naming:
        issues.append(
            {
                "category": "Naming Conventions",
                "message": f"{len(bad_naming)} endpoint(s) utilisent des verbes ou underscores dans l'URL (ex: {bad_naming[0].path}).",
                "suggestion": "Utilisez des noms de ressources au pluriel en kebab-case (ex: /api/orders).",
            }
        )

    # 2. HTTP semantics (15 pts) : GET sans requestBody, POST/PUT/PATCH avec body ou params
    bad_semantics = [
        ep for ep in endpoints if ep.method in ("GET", "DELETE") and ep.request_body is not None
    ]
    semantics_score = max(0, round(15 * (1 - len(bad_semantics) / total)))
    if bad_semantics:
        issues.append(
            {
                "category": "HTTP Semantics",
                "message": f"{len(bad_semantics)} endpoint(s) GET/DELETE déclarent un requestBody.",
                "suggestion": "Utilisez des paramètres query/path pour GET et DELETE.",
            }
        )

    # 3. Documentation (15 pts) : summary / description / tags présents
    documented = sum(1 for ep in endpoints if (ep.summary or ep.description) and ep.tags)
    doc_score = round(15 * (documented / total))
    if documented < total:
        issues.append(
            {
                "category": "Documentation",
                "message": f"{total - documented} endpoint(s) n'ont pas de summary/description ou de tag.",
                "suggestion": "Ajoutez @Operation(summary=...) et @Tag(...) sur tous vos contrôleurs.",
            }
        )

    # 4. Response codes (15 pts) : POST -> 201, DELETE -> 204/200, statuts explicites
    post_eps = [ep for ep in endpoints if ep.method == "POST"]
    post_with_201 = sum(1 for ep in post_eps if 201 in ep.expected_statuses or 200 in ep.expected_statuses)
    resp_ratio = (post_with_201 / len(post_eps)) if post_eps else 1.0
    post_missing_201 = [ep for ep in post_eps if 201 not in ep.expected_statuses]
    if post_missing_201:
        resp_ratio = max(0.4, resp_ratio - 0.3 * (len(post_missing_201) / len(post_eps)))
        issues.append(
            {
                "category": "Response Codes",
                "message": f"{len(post_missing_201)} endpoint(s) POST ne documentent pas HTTP 201.",
                "suggestion": "Documentez @ApiResponse(responseCode = \"201\") pour les créations de ressources.",
            }
        )
    resp_score = round(15 * resp_ratio)

    # 5. Error handling (15 pts) : 4xx documentés (400/401/403/404)
    with_4xx = sum(
        1 for ep in endpoints if any(400 <= s < 500 for s in ep.expected_statuses)
    )
    err_score = round(15 * (with_4xx / total))
    if with_4xx < total * 0.5:
        issues.append(
            {
                "category": "Error Handling",
                "message": f"Seulement {with_4xx}/{total} endpoints documentent des réponses 4xx (400/401/404).",
                "suggestion": "Ajoutez les réponses d'erreur attendues (400, 401, 404) dans votre contrat OpenAPI.",
            }
        )

    # 6. Schema consistency (15 pts) : réponses 2xx avec schéma défini
    with_schema = sum(
        1
        for ep in endpoints
        if any(
            k.startswith("2") and v.schema_details
            for k, v in ep.responses.items()
        )
    )
    schema_score = round(15 * (with_schema / total))
    if with_schema < total * 0.7:
        issues.append(
            {
                "category": "Schema Consistency",
                "message": f"{total - with_schema} endpoint(s) n'ont pas de schéma JSON documenté sur leur réponse 2xx.",
                "suggestion": "Définissez le schéma de réponse pour permettre la validation automatique.",
            }
        )

    # 7. Versioning (10 pts) : version semver + /v1/ ou info.version
    has_semver = bool(re.match(r"^\d+\.\d+", str(spec.version or "")))
    has_url_ver = any(re.search(r"/v\d+/", ep.path) for ep in endpoints)
    ver_score = (6 if has_semver else 2) + (4 if has_url_ver else 2)
    if not has_url_ver:
        issues.append(
            {
                "category": "Versioning",
                "message": "Les chemins d'URL ne contiennent pas de préfixe de version (ex: /api/v1/...).",
                "suggestion": "Envisagez un versionnement d'URL (/v1/) pour faciliter l'évolution de l'API.",
            }
        )

    categories = [
        {"name": "Naming Conventions", "score": naming_score, "max_score": 15, "summary": f"{total - len(bad_naming)}/{total} URLs conformes"},
        {"name": "HTTP Semantics", "score": semantics_score, "max_score": 15, "summary": f"{total - len(bad_semantics)}/{total} méthodes cohérentes"},
        {"name": "Documentation", "score": doc_score, "max_score": 15, "summary": f"{documented}/{total} endpoints documentés"},
        {"name": "Response Codes", "score": resp_score, "max_score": 15, "summary": "Codes 2xx / 201 / 204"},
        {"name": "Error Handling", "score": err_score, "max_score": 15, "summary": f"{with_4xx}/{total} avec erreurs 4xx"},
        {"name": "Schema Consistency", "score": schema_score, "max_score": 15, "summary": f"{with_schema}/{total} avec schéma 2xx"},
        {"name": "Versioning", "score": ver_score, "max_score": 10, "summary": f"Version {spec.version}"},
    ]

    overall = sum(c["score"] for c in categories)
    return {"overall_score": overall, "categories": categories, "issues": issues}
