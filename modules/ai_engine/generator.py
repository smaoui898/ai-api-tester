"""
Générateur de scénarios de test avec validation anti-hallucination.
"""
import re
from typing import List, Optional, Set, Tuple
from modules.analyzer.models import APISpecification, EndpointInfo
from .llm_client import MultiLLMClient
from .models import EndpointTestSuite, TestPlan, TestScenario
from .prompt_builder import SYSTEM_PROMPT, build_endpoint_prompt


class ScenarioGenerator:
    """Génère et valide les scénarios de test pour une spécification OpenAPI."""

    def __init__(self, llm_client: MultiLLMClient):
        self.llm_client = llm_client

    def _is_public_auth(self, endpoint: EndpointInfo) -> bool:
        """Les routes publiques d'authentification ne doivent pas exiger un token préalable."""
        return endpoint.path.rstrip("/").lower().endswith(("/login", "/register", "/signin", "/signup"))

    def _check(self, sc: TestScenario, endpoint: EndpointInfo) -> Optional[str]:
        """Filtre anti-hallucination : retourne le motif de rejet, ou None."""
        documented = set(endpoint.expected_statuses)
        success = {s for s in documented if 200 <= s < 300} or {200}
        client_errors = {s for s in documented if 400 <= s < 500}
        allowed = {
            "positive": success,
            "negative": client_errors | {400, 404},
            "boundary": success | client_errors | {400},
            "security": {401, 403},
        }[sc.category]
        if sc.expected_status not in allowed:
            return f"code {sc.expected_status} non autorisé pour la catégorie {sc.category}"
        if sc.category == "security" and (not endpoint.is_authenticated or self._is_public_auth(endpoint)):
            return "test de sécurité sur un endpoint public"

        names = {loc: {p.name for p in endpoint.parameters if p.location == loc}
                 for loc in ("path", "query")}
        if set(sc.path_params) != names["path"]:
            return "paramètres de chemin manquants ou inventés"
        if set(sc.query_params) - names["query"]:
            return "paramètre de requête inventé"

        rb = endpoint.request_body
        if sc.body is not None:
            if rb is None:
                return "corps de requête sur un endpoint qui n'en attend pas"
            # Seuls les tests positifs doivent coller strictement au schéma
            if sc.category == "positive" and rb.properties:
                if not isinstance(sc.body, dict) or set(sc.body) - set(rb.properties):
                    return "champ inventé ou type de corps incorrect"
        if sc.category == "positive" and rb and set(rb.required_fields) - set(sc.body or {}):
            return "champ obligatoire absent d'un test positif"
        return None

    def _validate_scenarios(
        self, raw_scenarios: list, endpoint: EndpointInfo
    ) -> Tuple[List[TestScenario], List[str]]:
        """Valide et nettoie les scénarios produits par le LLM."""
        valid: List[TestScenario] = []
        rejected: List[str] = []
        seen_names: Set[str] = set()

        for item in raw_scenarios:
            try:
                scenario = TestScenario(**item)
            except Exception as exc:
                rejected.append(f"format invalide : {exc}")
                continue

            reason = self._check(scenario, endpoint)
            if reason:
                rejected.append(f"{scenario.name} : {reason}")
                continue

            # Le token est géré par le Module 3, pas par le LLM
            if scenario.category != "security":
                scenario.headers = {
                    k: v for k, v in scenario.headers.items() if k.lower() != "authorization"
                }
                scenario.requires_auth = endpoint.is_authenticated
            else:
                # 401 : sans token valide ; 403 : authentifié mais non autorisé
                scenario.requires_auth = scenario.expected_status == 403

            # Nom utilisable comme nom de fonction Python, sans doublon
            base_name = re.sub(r"\W+", "_", scenario.name).strip("_").lower() or "scenario"
            unique_name = base_name
            idx = 2
            while unique_name in seen_names:
                unique_name = f"{base_name}_{idx}"
                idx += 1
            scenario.name = unique_name
            seen_names.add(unique_name)

            valid.append(scenario)

        return valid, rejected

    def _ensure_security_test(
        self, scenarios: List[TestScenario], endpoint: EndpointInfo
    ) -> None:
        """Ajoute le test 401 sans token si le LLM l'a oublié (déterministe)."""
        if not endpoint.is_authenticated or self._is_public_auth(endpoint):
            return
        if any(s.category == "security" and s.expected_status == 401 and not s.headers
               for s in scenarios):
            return
        scenarios.append(TestScenario(
            name="auto_sans_token",
            description="Appel sans token JWT",
            category="security",
            path_params={p.name: "00000000-0000-0000-0000-000000000000"
                         for p in endpoint.parameters if p.location == "path"},
            requires_auth=False,
            expected_status=401,
        ))

    def _select_profile(self, endpoint: EndpointInfo) -> str:
        """Choisit le profil LLM adapté à la complexité de l'endpoint."""
        rb = endpoint.request_body
        if not rb and endpoint.method in ("GET", "DELETE") and len(endpoint.parameters) <= 2:
            return "fast"

        if rb:
            props = rb.properties or {}
            has_constraints = any(
                isinstance(v, dict)
                and (
                    any(k in v for k in ("minLength", "maxLength", "minimum", "maximum", "pattern", "enum"))
                    or v.get("type") in ("object", "array")
                )
                for v in props.values()
            )
            if len(props) >= 5 or has_constraints:
                return "reasoning"

        return "standard"

    def generate_for_endpoint(self, endpoint: EndpointInfo) -> EndpointTestSuite:
        """Génère la suite de scénarios ; une erreur LLM n'interrompt pas le plan."""
        suite = EndpointTestSuite(
            endpoint_id=endpoint.endpoint_id, path=endpoint.path, method=endpoint.method
        )
        profile = self._select_profile(endpoint)
        try:
            raw_json, suite.provider_used, suite.model_used = self.llm_client.generate_json(
                SYSTEM_PROMPT, build_endpoint_prompt(endpoint), task_profile=profile
            )
            raw = raw_json.get("scenarios")
            if not isinstance(raw, list):
                raise ValueError("clé 'scenarios' absente ou invalide")
            suite.scenarios, suite.rejected = self._validate_scenarios(raw, endpoint)
        except Exception as exc:
            suite.error = str(exc)

        self._ensure_security_test(suite.scenarios, endpoint)
        return suite

    def generate_test_plan(
        self,
        spec: APISpecification,
        limit: Optional[int] = None,
        path_filter: Optional[str] = None,
        endpoints_filter: Optional[List[str]] = None,
    ) -> TestPlan:
        """Génère le plan de test pour tout ou partie des endpoints de l'API."""
        endpoints = spec.endpoints
        if path_filter:
            endpoints = [ep for ep in endpoints if path_filter in ep.path]
        if endpoints_filter:
            targets = {t.strip().upper() for t in endpoints_filter}
            endpoints = [
                ep for ep in endpoints
                if f"{ep.method} {ep.path}".upper() in targets or ep.path.upper() in targets
            ]
        if limit is not None and limit > 0:
            endpoints = endpoints[:limit]

        suites: List[EndpointTestSuite] = []
        total_scenarios = 0

        for idx, ep in enumerate(endpoints, start=1):
            print(f"[{idx}/{len(endpoints)}] Génération IA : {ep.method} {ep.path} ...")
            suite = self.generate_for_endpoint(ep)
            print(
                f"    -> {len(suite.scenarios)} scénarios validés "
                f"(via {suite.provider_used}/{suite.model_used}), "
                f"{len(suite.rejected)} rejetés"
            )
            if suite.error:
                print(f"    !! Échec IA : {suite.error}")
            suites.append(suite)
            total_scenarios += len(suite.scenarios)

        return TestPlan(
            api_title=spec.title,
            api_version=spec.version,
            total_endpoints=len(suites),
            total_scenarios=total_scenarios,
            suites=suites,
        )
