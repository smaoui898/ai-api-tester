"""
Modèles Pydantic pour les résultats bruts d'exécution du Module 4 (Executor).
"""
from typing import ClassVar, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


TestOutcome = Literal["PASSED", "FAILED", "SKIPPED", "ERROR"]


class TestCaseResult(BaseModel):
    """Résultat détaillé d'un cas de test exécuté par pytest."""

    __test__: ClassVar[bool] = False

    nodeid: str
    test_name: str
    resource: str
    category: Optional[str] = None
    method: Optional[str] = None
    endpoint: Optional[str] = None
    url: Optional[str] = None
    expected_status: Optional[int] = None
    status_code: Optional[int] = None
    response_time_ms: Optional[float] = None
    pytest_duration_ms: float = 0.0
    outcome: TestOutcome
    content_type: Optional[str] = None
    response_body: str = ""
    response_truncated: bool = False  # si True, le JSON est incomplet : ne pas le valider
    error_message: Optional[str] = None


class ExecutionReport(BaseModel):
    """Rapport brut complet d'une campagne d'exécution pytest."""

    api_base_url: str
    executed_at: str
    health_check_ok: bool
    health_check_url: str
    health_check_message: str = ""
    pytest_exit_code: Optional[int] = None
    execution_error: Optional[str] = None  # campagne inutilisable (collecte, usage, crash)
    filters: Dict[str, str] = Field(default_factory=dict)
    total_tests: int = 0
    passed: int = 0
    failed: int = 0
    skipped: int = 0
    errors: int = 0
    total_duration_ms: float = 0.0
    by_category: Dict[str, Dict[str, int]] = Field(default_factory=dict)
    results: List[TestCaseResult] = Field(default_factory=list)
