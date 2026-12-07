"""
Générateur déterministe de scénarios sans IA (utilisable si aucun fournisseur LLM n'est configuré).
"""
from typing import Any, Dict, List
from modules.analyzer.models import APISpecification, EndpointInfo
from modules.ai_engine.models import EndpointTestSuite, TestPlan, TestScenario


def _sample_value(prop_name: str, schema: Dict[str, Any]) -> Any:
    if "enum" in schema and isinstance(schema["enum"], list) and schema["enum"]:
        return schema["enum"][0]
    fmt = schema.get("format", "")
    ptype = schema.get("type", "string")
    if fmt == "uuid":
        return f"{{{{existing:{prop_name}}}}}"
    if fmt == "email":
        return "test_{{unique}}@example.com"
    if fmt == "date-time":
        return "2026-06-01T10:00:00Z"
    if fmt == "date":
        return "2026-06-01"
    if fmt == "binary":
        return "{{file}}"
    if ptype == "integer":
        return max(1, int(schema.get("minimum", 1)))
    if ptype == "number":
        return float(schema.get("minimum", 1.0))
    if ptype == "boolean":
        return True
    if ptype == "array":
        return []
    if ptype == "object":
        return {}
    min_len = int(schema.get("minLength", 3))
    return "Test_" + ("x" * max(1, min_len))


def generate_deterministic_suite(endpoint: EndpointInfo) -> EndpointTestSuite:
    """Produit des scénarios Happy Path, Negative, Boundary et Auth sans appel LLM."""
    scenarios: List[TestScenario] = []
    success_code = next((s for s in endpoint.expected_statuses if 200 <= s < 300), 200)

    path_params = {
        p.name: _sample_value(p.name, p.schema_details)
        for p in endpoint.parameters
        if p.location == "path"
    }
    query_params = {
        p.name: _sample_value(p.name, p.schema_details)
        for p in endpoint.parameters
        if p.location == "query" and p.required
    }
    body = None
    if endpoint.request_body and endpoint.request_body.properties:
        body = {
            k: _sample_value(k, v if isinstance(v, dict) else {})
            for k, v in endpoint.request_body.properties.items()
        }

    # 1. Happy Path
    scenarios.append(
        TestScenario(
            name="happy_path_valid_request",
            description=f"Requête nominale valide sur {endpoint.method} {endpoint.path}",
            category="positive",
            path_params=path_params,
            query_params=query_params,
            body=body,
            requires_auth=endpoint.is_authenticated,
            expected_status=success_code,
        )
    )

    # 2. Security (401) si protégé
    is_public_auth = endpoint.path.rstrip("/").lower().endswith(("/login", "/register"))
    if endpoint.is_authenticated and not is_public_auth:
        scenarios.append(
            TestScenario(
                name="security_without_token",
                description="Vérifie le rejet HTTP 401 sans token d'authentification",
                category="security",
                path_params={k: "00000000-0000-0000-0000-000000000000" for k in path_params},
                query_params=query_params,
                body=body,
                requires_auth=False,
                expected_status=401,
            )
        )

    # 3. Negative : champ ou paramètre requis manquant
    if endpoint.request_body and endpoint.request_body.required_fields and isinstance(body, dict):
        missing_field = endpoint.request_body.required_fields[0]
        bad_body = {k: v for k, v in body.items() if k != missing_field}
        scenarios.append(
            TestScenario(
                name=f"negative_missing_{missing_field}",
                description=f"Champ obligatoire '{missing_field}' absent",
                category="negative",
                path_params=path_params,
                query_params=query_params,
                body=bad_body,
                requires_auth=endpoint.is_authenticated,
                expected_status=400,
            )
        )

    # 4. Negative : ID inexistant
    if path_params:
        bad_path = {k: "00000000-0000-0000-0000-000000000000" for k in path_params}
        scenarios.append(
            TestScenario(
                name="negative_nonexistent_id",
                description="Ressource introuvable pour un ID inexistant",
                category="negative",
                path_params=bad_path,
                query_params=query_params,
                body=body,
                requires_auth=endpoint.is_authenticated,
                expected_status=404,
            )
        )

    return EndpointTestSuite(
        endpoint_id=endpoint.endpoint_id,
        path=endpoint.path,
        method=endpoint.method,
        provider_used="deterministic",
        model_used="rules-v1",
        scenarios=scenarios,
    )


def generate_deterministic_plan(
    spec: APISpecification, endpoints_subset: List[EndpointInfo]
) -> TestPlan:
    suites = [generate_deterministic_suite(ep) for ep in endpoints_subset]
    return TestPlan(
        api_title=spec.title,
        api_version=spec.version,
        total_endpoints=len(suites),
        total_scenarios=sum(len(s.scenarios) for s in suites),
        suites=suites,
    )
