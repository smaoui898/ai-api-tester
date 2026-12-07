"""
Générateur de code pytest déterministe à partir des scénarios du Module 2.
"""
import pprint
import re
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from modules.ai_engine.models import EndpointTestSuite, TestPlan, TestScenario
from modules.analyzer.models import APISpecification
from .templates import (
    CONFTEST_TEMPLATE,
    TEST_FILE_HEADER_TEMPLATE,
    TEST_FUNCTION_TEMPLATE,
)


def extract_resource_name(path: str) -> str:
    """Extrait le nom de ressource depuis un path (ex: /api/societes/{id} -> societes)."""
    parts = [p for p in path.strip("/").split("/") if p and not p.startswith("{")]
    if not parts:
        return "root"
    resource = parts[1] if parts[0].lower() == "api" and len(parts) > 1 else parts[0]
    sanitized = re.sub(r"\W+", "_", resource).strip("_").lower()
    return sanitized or "api"


def sanitize_identifier(raw: str) -> str:
    """Transforme une chaîne en identifiant Python valide."""
    cleaned = re.sub(r"\W+", "_", raw).strip("_").lower()
    return cleaned or "scenario"


ZERO_UUID = "00000000-0000-0000-0000-000000000000"


def _literal(value, indent: int) -> str:
    """Littéral Python lisible, correctement indenté dans l'appel."""
    return pprint.pformat(value, width=88).replace("\n", "\n" + " " * indent)


def _without_lookups(value):
    """Un test 401 n'a pas besoin d'une vraie donnée (et ne doit pas pouvoir la modifier)."""
    if isinstance(value, str):
        return re.sub(r"\{\{existing:[^}]+\}\}", ZERO_UUID, value)
    if isinstance(value, list):
        return [_without_lookups(v) for v in value]
    if isinstance(value, dict):
        return {k: _without_lookups(v) for k, v in value.items()}
    return value


class PytestCodeGenerator:
    """Transforme un TestPlan (Module 2) en fichiers pytest exécutables."""

    def __init__(self, spec: Optional[APISpecification] = None):
        self.content_types: Dict[Tuple[str, str], str] = {}
        self.response_schemas: Dict[Tuple[str, str, str], dict] = {}
        if spec:
            for ep in spec.endpoints:
                method = ep.method.upper()
                if ep.request_body:
                    self.content_types[(method, ep.path)] = ep.request_body.content_type
                for status_str, resp_info in ep.responses.items():
                    if resp_info.schema_details:
                        self.response_schemas[(method, ep.path, str(status_str))] = resp_info.schema_details

    def _render_test_function(
        self,
        suite: EndpointTestSuite,
        scenario: TestScenario,
        used_names: Set[str],
    ) -> str:
        route = sanitize_identifier(re.sub(r"^/api/", "", suite.path))
        base_func = f"test_{suite.method.lower()}_{route}__{sanitize_identifier(scenario.name)}"
        func_name = base_func
        idx = 2
        while func_name in used_names:
            func_name = f"{base_func}_{idx}"
            idx += 1
        used_names.add(func_name)

        content_type = self.content_types.get(
            (suite.method.upper(), suite.path), "application/json"
        )
        expected_schema = self.response_schemas.get(
            (suite.method.upper(), suite.path, str(scenario.expected_status))
        )
        path_params, query_params, body = scenario.path_params, scenario.query_params, scenario.body
        if scenario.category == "security" and scenario.expected_status == 401:
            path_params, query_params, body = map(_without_lookups, (path_params, query_params, body))

        markers = [f"@pytest.mark.{scenario.category}"]
        if suite.method.upper() == "DELETE":
            markers.append("@pytest.mark.destructive")

        description = " ".join((scenario.description or scenario.name).split())
        doc = f"[{scenario.category}] {suite.method} {suite.path} - {description}"

        return TEST_FUNCTION_TEMPLATE.format(
            markers="\n".join(markers),
            func_name=func_name,
            doc_repr=repr(doc),  # guillemets et antislashs sans risque
            method_repr=repr(suite.method),
            path_repr=repr(suite.path),
            path_params_repr=_literal(path_params, 20),
            query_params_repr=_literal(query_params, 21),
            headers_repr=_literal(scenario.headers, 16),
            body_repr=_literal(body, 13),
            requires_auth_repr=repr(scenario.requires_auth),
            content_type_repr=repr(content_type),
            expected_status=scenario.expected_status,
            expected_schema_repr=_literal(expected_schema, 24),
        )

    def generate(
        self,
        test_plan: TestPlan,
        output_dir: Path,
        clean: bool = True,
    ) -> Dict[str, int]:
        """
        Génère conftest.py et les fichiers test_<resource>.py dans output_dir.
        Retourne un dictionnaire {nom_fichier: nombre_de_tests}.
        """
        output_dir.mkdir(parents=True, exist_ok=True)

        if clean:
            for old_file in output_dir.glob("test_*.py"):
                old_file.unlink()

        # 1. Écrire conftest.py
        conftest_path = output_dir / "conftest.py"
        conftest_path.write_text(CONFTEST_TEMPLATE, encoding="utf-8")

        # record_property exige le format JUnit xunit1
        (output_dir / "pytest.ini").write_text("[pytest]\njunit_family = xunit1\n", encoding="utf-8")

        # 2. Regrouper les suites par ressource
        grouped: Dict[str, List[EndpointTestSuite]] = defaultdict(list)
        for suite in test_plan.suites:
            if not suite.scenarios:
                continue
            resource = extract_resource_name(suite.path)
            grouped[resource].append(suite)

        # 3. Générer un fichier test_<resource>.py par ressource
        summary: Dict[str, int] = {}
        for resource, suites in sorted(grouped.items()):
            file_name = f"test_{resource}.py"
            file_path = output_dir / file_name

            blocks = [
                TEST_FILE_HEADER_TEMPLATE.format(
                    resource=resource,
                    api_title=" ".join(test_plan.api_title.split()),
                    api_version=test_plan.api_version,
                )
            ]
            used_names: Set[str] = set()
            count = 0

            for suite in suites:
                for scenario in suite.scenarios:
                    blocks.append(self._render_test_function(suite, scenario, used_names))
                    count += 1

            code = "\n".join(blocks)
            compile(code, file_name, "exec")  # échoue tout de suite si le code est invalide
            file_path.write_text(code, encoding="utf-8")
            summary[file_name] = count

        return summary
