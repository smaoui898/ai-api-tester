"""
Moteur d'exécution automatique des tests pytest (Module 4 - Executor).
"""
import os
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest

from .health import check_api_health
from .models import ExecutionReport, TestCaseResult, TestOutcome

CATEGORIES = ("positive", "negative", "boundary", "security")
# Codes de sortie pytest : 0 tout OK, 1 des tests échouent (normal), le reste = campagne cassée
EXIT_MEANING = {
    2: "exécution interrompue",
    3: "erreur interne de pytest",
    4: "erreur d'usage de pytest",
    5: "aucun test exécuté (filtre trop strict ou dossier vide)",
}


def _error_message(report: Any) -> Optional[str]:
    """Message complet de l'échec (et non les 4 dernières lignes de la trace)."""
    longrepr = getattr(report, "longrepr", None)
    if longrepr is None:
        return None
    crash = getattr(longrepr, "reprcrash", None)
    if crash is not None:
        return str(crash.message)[:2000]
    if isinstance(longrepr, tuple) and len(longrepr) >= 3:
        return str(longrepr[2])
    return str(longrepr)[:2000]


class ReportCollectorPlugin:
    """Plugin pytest interne capturant les résultats et métadonnées HTTP de chaque test."""

    def __init__(self) -> None:
        self.results: List[TestCaseResult] = []
        self.collect_errors: List[str] = []

    def pytest_collectreport(self, report: Any) -> None:
        # Fichier de test illisible (erreur de syntaxe, import) : sinon il disparaîtrait sans bruit
        if report.failed:
            lines = [ln.strip() for ln in (getattr(report, "longreprtext", "") or "").splitlines() if ln.strip()]
            self.collect_errors.append(f"{report.nodeid} : {' / '.join(lines[-2:])[:300]}")

    def pytest_runtest_logreport(self, report: Any) -> None:
        if report.when == "teardown":
            return
        if report.when == "setup":
            if report.passed:
                return
            outcome: TestOutcome = "SKIPPED" if report.skipped else "ERROR"
        else:
            outcome = "PASSED" if report.passed else "SKIPPED" if report.skipped else "FAILED"

        props: Dict[str, Any] = dict(getattr(report, "user_properties", []) or [])
        parts = report.nodeid.split("::")
        message = _error_message(report) if outcome != "PASSED" else None

        self.results.append(
            TestCaseResult(
                nodeid=report.nodeid,
                test_name=parts[-1],
                resource=Path(parts[0]).name,
                category=next((c for c in CATEGORIES if c in report.keywords), None),
                method=props.get("method"),
                endpoint=props.get("endpoint"),
                url=props.get("url"),
                expected_status=props.get("expected_status"),
                status_code=props.get("status_code"),
                response_time_ms=props.get("duration_ms"),
                pytest_duration_ms=round(float(getattr(report, "duration", 0.0)) * 1000, 2),
                outcome=outcome,
                content_type=props.get("content_type"),
                response_body=str(props.get("response_body", "")),
                response_truncated=bool(props.get("response_truncated", False)),
                error_message=message,
            )
        )


class TestExecutor:
    """Orchestre le Health Check, l'exécution pytest et la génération du rapport brut."""

    __test__ = False

    def __init__(self, config: Dict[str, Any], config_path: Optional[Path] = None):
        self.config = config
        self.config_path = config_path
        self.api_cfg = config.get("api", {})
        self.base_url: str = self.api_cfg.get("base_url", "http://localhost:8080").rstrip("/")
        self.openapi_url: Optional[str] = self.api_cfg.get("openapi_url")
        self.health_endpoint: Optional[str] = self.api_cfg.get("health_endpoint")

    def _save(self, report: ExecutionReport, output_report: Optional[Path]) -> ExecutionReport:
        if output_report:
            output_report.parent.mkdir(parents=True, exist_ok=True)
            output_report.write_text(report.model_dump_json(indent=2), encoding="utf-8")
        return report

    def run(
        self,
        tests_dir: Path,
        output_report: Optional[Path] = None,
        skip_health_check: bool = False,
        include_destructive: Optional[bool] = None,
        categories: Optional[List[str]] = None,
        keyword: Optional[str] = None,
    ) -> ExecutionReport:
        executed_at = datetime.now(timezone.utc).isoformat()

        if skip_health_check:
            health_ok, health_url, health_msg = True, self.base_url, "Health check ignoré"
        else:
            health_ok, health_url, health_msg = check_api_health(
                self.base_url, self.health_endpoint, self.openapi_url,
                timeout=int(self.api_cfg.get("timeout_seconds", 5)),
            )

        report = ExecutionReport(
            api_base_url=self.base_url, executed_at=executed_at, health_check_ok=health_ok,
            health_check_url=health_url, health_check_message=health_msg,
        )
        if not health_ok:
            return self._save(report, output_report)

        allow_destructive = (
            include_destructive if include_destructive is not None
            else bool(self.config.get("execution", {}).get("allow_destructive", False))
        )

        # On ne filtre pas les DELETE par marqueur : les tests 401/404 sont inoffensifs et utiles.
        # Le conftest généré ignore lui-même les suppressions de données réelles.
        pytest_args = [str(tests_dir), "-v", "--tb=short", "-p", "no:cacheprovider",
                       "--continue-on-collection-errors"]  # un fichier cassé ne bloque pas les autres
        if categories:
            unknown = set(categories) - set(CATEGORIES)
            if unknown:
                report.execution_error = f"Catégories inconnues : {sorted(unknown)}"
                return self._save(report, output_report)
            pytest_args += ["-m", " or ".join(categories)]
            report.filters["categories"] = ",".join(categories)
        if keyword:
            pytest_args += ["-k", keyword]
            report.filters["keyword"] = keyword

        # Le conftest généré lit ces variables (autre fichier de config, autorisation des DELETE)
        env_backup = {k: os.environ.get(k) for k in ("API_TESTER_CONFIG", "API_TESTER_ALLOW_DESTRUCTIVE")}
        os.environ["API_TESTER_ALLOW_DESTRUCTIVE"] = "1" if allow_destructive else "0"
        if self.config_path:
            os.environ["API_TESTER_CONFIG"] = str(Path(self.config_path).resolve())

        collector = ReportCollectorPlugin()
        start = datetime.now(timezone.utc)
        try:
            exit_code = int(pytest.main(pytest_args, plugins=[collector]))
        finally:
            for k, v in env_backup.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        report.total_duration_ms = round((datetime.now(timezone.utc) - start).total_seconds() * 1000, 2)

        results = collector.results
        report.pytest_exit_code = exit_code
        report.results = results
        report.total_tests = len(results)
        report.passed = sum(r.outcome == "PASSED" for r in results)
        report.failed = sum(r.outcome == "FAILED" for r in results)
        report.skipped = sum(r.outcome == "SKIPPED" for r in results)
        report.errors = sum(r.outcome == "ERROR" for r in results)

        by_cat: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
        for r in results:
            by_cat[r.category or "unknown"][r.outcome] += 1
        report.by_category = {k: dict(v) for k, v in by_cat.items()}

        problems = list(collector.collect_errors)
        if exit_code in EXIT_MEANING and not (exit_code == 5 and results):
            problems.insert(0, EXIT_MEANING[exit_code])
        if problems:
            report.execution_error = " | ".join(problems)[:3000]
        return self._save(report, output_report)
