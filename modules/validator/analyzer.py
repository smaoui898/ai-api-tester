"""
Moteur de validation de contrat OpenAPI (jsonschema) et calcul des métriques (Module 5).
"""
from collections import defaultdict
from datetime import datetime, timezone
import json
import re
from typing import Any, Dict, List, Optional, Tuple
import jsonschema

from modules.analyzer.models import APISpecification
from .models import (
    CategoryStats,
    ContractDiscrepancy,
    EndpointCoverageItem,
    ValidationMetrics,
)


FORMAT_CHECKER = jsonschema.FormatChecker()


@FORMAT_CHECKER.checks("date-time", raises=ValueError)
def _is_datetime(value: Any) -> bool:
    """Accepte aussi les dates ISO sans fuseau (ex: LocalDateTime Spring)."""
    if not isinstance(value, str):
        return True
    if "T" not in value:
        return False
    cleaned = re.sub(r"(\.\d{6})\d+", r"\1", value.replace("Z", "+00:00"))
    datetime.fromisoformat(cleaned)
    return True


def _adapt_schema(schema: Any, allow_null: bool) -> Any:
    """Traduit `nullable` (OpenAPI 3.0) et tolère `null` sur champs non requis si allow_null=True."""
    if isinstance(schema, list):
        return [_adapt_schema(s, allow_null) for s in schema]
    if not isinstance(schema, dict):
        return schema

    result = {k: _adapt_schema(v, allow_null) for k, v in schema.items() if k != "properties"}
    if "properties" in schema:
        required = schema.get("required", [])
        result["properties"] = {}
        for name, sub in schema["properties"].items():
            adapted_sub = _adapt_schema(sub, allow_null)
            if allow_null and name not in required:
                adapted_sub = {"anyOf": [adapted_sub, {"type": "null"}]}
            result["properties"][name] = adapted_sub

    if result.get("nullable") is True and isinstance(result.get("type"), str):
        result["type"] = [result["type"], "null"]
    return result


class ContractValidator:
    """Valide les réponses capturées contre OpenAPI et calcule les métriques globales."""

    def __init__(self, spec: APISpecification, allow_null: bool = False):
        self.spec = spec
        self.allow_null = allow_null
        self.response_schemas: Dict[Tuple[str, str, str], Dict[str, Any]] = {}

        for ep in spec.endpoints:
            method = ep.method.upper()
            for status_str, resp_info in ep.responses.items():
                if resp_info.schema_details:
                    self.response_schemas[(method, ep.path, str(status_str))] = resp_info.schema_details

    def _validate_body_against_schema(
        self, raw_body: str, schema: Dict[str, Any]
    ) -> Optional[str]:
        """Retourne un message d'erreur si le JSON ne respecte pas le schéma, sinon None."""
        if not raw_body.strip():
            return "Corps JSON vide alors qu'un schéma est attendu"
        try:
            payload = json.loads(raw_body)
        except ValueError as exc:
            return f"JSON invalide : {exc}"

        adapted = _adapt_schema(schema, self.allow_null)
        validator = jsonschema.Draft202012Validator(adapted, format_checker=FORMAT_CHECKER)
        errors = [
            f"{'.'.join(map(str, e.absolute_path)) or '(racine)'} : {e.message}"
            for e in validator.iter_errors(payload)
        ]
        if errors:
            return " ; ".join(errors[:5])
        return None

    def evaluate(self, execution_report: Dict[str, Any]) -> ValidationMetrics:
        """Analyse le rapport d'exécution (Module 4) face au contrat OpenAPI (Module 1)."""
        results: List[Dict[str, Any]] = execution_report.get("results", [])

        discrepancies: List[ContractDiscrepancy] = []
        by_category: Dict[str, CategoryStats] = {}
        ep_results: Dict[Tuple[str, str], List[Dict[str, Any]]] = defaultdict(list)

        schemas_validated = 0
        schema_compliant_count = 0
        server_5xx_count = 0
        latencies: List[float] = []

        for res in results:
            test_name = res.get("test_name", "")
            method = (res.get("method") or "").upper()
            endpoint = res.get("endpoint") or ""
            outcome = res.get("outcome", "ERROR")
            category = res.get("category") or "other"
            expected_status = res.get("expected_status")
            actual_status = res.get("status_code")
            raw_body = res.get("response_body") or ""
            resp_time = res.get("response_time_ms")

            # Stats par catégorie
            if category not in by_category:
                by_category[category] = CategoryStats()
            cat_stat = by_category[category]
            cat_stat.total += 1
            if outcome == "PASSED":
                cat_stat.passed += 1
            elif outcome == "SKIPPED":
                cat_stat.skipped += 1
            else:
                cat_stat.failed += 1

            # Groupement par endpoint
            if method and endpoint:
                ep_results[(method, endpoint)].append(res)

            # Latences
            if isinstance(resp_time, (int, float)):
                latencies.append(float(resp_time))

            # Erreurs 5xx
            if isinstance(actual_status, int) and actual_status >= 500:
                server_5xx_count += 1
                discrepancies.append(
                    ContractDiscrepancy(
                        test_name=test_name,
                        method=method,
                        endpoint=endpoint,
                        expected_status=expected_status,
                        actual_status=actual_status,
                        issue_type="server_error_5xx",
                        details=f"Erreur serveur HTTP {actual_status} : {raw_body[:200]}",
                    )
                )

            # Écart de code HTTP ou erreur d'exécution
            if outcome == "ERROR":
                discrepancies.append(
                    ContractDiscrepancy(
                        test_name=test_name,
                        method=method,
                        endpoint=endpoint,
                        expected_status=expected_status,
                        actual_status=actual_status,
                        issue_type="execution_error",
                        details=str(res.get("error_message") or "Erreur d'exécution"),
                    )
                )
            elif (
                expected_status is not None
                and actual_status is not None
                and expected_status != actual_status
            ):
                discrepancies.append(
                    ContractDiscrepancy(
                        test_name=test_name,
                        method=method,
                        endpoint=endpoint,
                        expected_status=expected_status,
                        actual_status=actual_status,
                        issue_type="status_mismatch",
                        details=f"Attendu HTTP {expected_status}, reçu HTTP {actual_status}",
                    )
                )

            # Re-validation JSON Schema sur les réponses 2xx documentées
            if (
                outcome != "SKIPPED"
                and isinstance(actual_status, int)
                and 200 <= actual_status < 300
                and method
                and endpoint
            ):
                schema = self.response_schemas.get((method, endpoint, str(actual_status)))
                if schema and "json" in (res.get("content_type") or "json").lower():
                    schemas_validated += 1
                    err = self._validate_body_against_schema(raw_body, schema)
                    if err is None:
                        schema_compliant_count += 1
                    else:
                        issue = "invalid_json" if err.startswith("JSON invalide") else "schema_violation"
                        discrepancies.append(
                            ContractDiscrepancy(
                                test_name=test_name,
                                method=method,
                                endpoint=endpoint,
                                expected_status=expected_status,
                                actual_status=actual_status,
                                issue_type=issue,
                                details=err,
                            )
                        )

        # Couverture des endpoints OpenAPI
        coverage_items: List[EndpointCoverageItem] = []
        tested_count = 0

        for ep in self.spec.endpoints:
            key = (ep.method.upper(), ep.path)
            ep_tests = ep_results.get(key, [])
            is_tested = any(t.get("outcome") != "SKIPPED" for t in ep_tests)
            if is_tested:
                tested_count += 1

            cats = sorted({t.get("category") for t in ep_tests if t.get("category")})
            coverage_items.append(
                EndpointCoverageItem(
                    method=ep.method.upper(),
                    path=ep.path,
                    tags=ep.tags,
                    tested=is_tested,
                    tests_total=len(ep_tests),
                    tests_passed=sum(1 for t in ep_tests if t.get("outcome") == "PASSED"),
                    tests_failed=sum(1 for t in ep_tests if t.get("outcome") in ("FAILED", "ERROR")),
                    tests_skipped=sum(1 for t in ep_tests if t.get("outcome") == "SKIPPED"),
                    categories_covered=cats,
                )
            )

        total_eps = len(self.spec.endpoints)
        total_tests = len(results)
        passed = sum(1 for r in results if r.get("outcome") == "PASSED")
        failed = sum(1 for r in results if r.get("outcome") == "FAILED")
        skipped = sum(1 for r in results if r.get("outcome") == "SKIPPED")
        errors = sum(1 for r in results if r.get("outcome") == "ERROR")
        executed = total_tests - skipped

        ep_cov_pct = round((tested_count / total_eps) * 100, 2) if total_eps else 0.0
        pass_rate_pct = round((passed / total_tests) * 100, 2) if total_tests else 0.0
        valid_tests_pct = round((passed / executed) * 100, 2) if executed else 0.0
        compliance_pct = (
            round((schema_compliant_count / schemas_validated) * 100, 2)
            if schemas_validated
            else (pass_rate_pct if executed else 0.0)
        )

        avg_ms = round(sum(latencies) / len(latencies), 2) if latencies else 0.0
        max_ms = round(max(latencies), 2) if latencies else 0.0

        return ValidationMetrics(
            api_title=self.spec.title,
            api_version=self.spec.version,
            api_base_url=execution_report.get("api_base_url", self.spec.base_url or ""),
            generated_at=datetime.now(timezone.utc).isoformat(),
            total_openapi_endpoints=total_eps,
            tested_endpoints=tested_count,
            untested_endpoints=total_eps - tested_count,
            endpoint_coverage_pct=ep_cov_pct,
            total_tests=total_tests,
            passed=passed,
            failed=failed,
            skipped=skipped,
            errors=errors,
            pass_rate_pct=pass_rate_pct,
            valid_tests_pct=valid_tests_pct,
            schemas_validated=schemas_validated,
            schema_compliant_count=schema_compliant_count,
            contract_compliance_pct=compliance_pct,
            server_5xx_count=server_5xx_count,
            avg_response_time_ms=avg_ms,
            max_response_time_ms=max_ms,
            by_category=by_category,
            endpoint_coverage=coverage_items,
            discrepancies=discrepancies,
        )
