"""
Modèles Pydantic pour la validation de contrat et les métriques (Module 5).
"""
from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field


DiscrepancyType = Literal[
    "status_mismatch",
    "schema_violation",
    "server_error_5xx",
    "invalid_json",
    "execution_error",
]


class ContractDiscrepancy(BaseModel):
    """Écart détecté entre le contrat OpenAPI et la réponse réelle de l'API."""

    test_name: str
    method: str = ""
    endpoint: str = ""
    expected_status: Optional[int] = None
    actual_status: Optional[int] = None
    issue_type: DiscrepancyType
    details: str


class EndpointCoverageItem(BaseModel):
    """Statut de couverture pour un endpoint OpenAPI."""

    method: str
    path: str
    tags: List[str] = Field(default_factory=list)
    tested: bool = False
    tests_total: int = 0
    tests_passed: int = 0
    tests_failed: int = 0
    tests_skipped: int = 0
    categories_covered: List[str] = Field(default_factory=list)


class CategoryStats(BaseModel):
    """Statistiques par catégorie de test."""

    total: int = 0
    passed: int = 0
    failed: int = 0
    skipped: int = 0


class ValidationMetrics(BaseModel):
    """Rapport consolidé prêt pour le tableau de bord."""

    api_title: str
    api_version: str
    api_base_url: str
    generated_at: str

    # Couverture OpenAPI
    total_openapi_endpoints: int = 0
    tested_endpoints: int = 0
    untested_endpoints: int = 0
    endpoint_coverage_pct: float = 0.0

    # Résultats des tests
    total_tests: int = 0
    passed: int = 0
    failed: int = 0
    skipped: int = 0
    errors: int = 0
    pass_rate_pct: float = 0.0
    valid_tests_pct: float = 0.0

    # Conformité au contrat OpenAPI (jsonschema + statuts)
    schemas_validated: int = 0
    schema_compliant_count: int = 0
    contract_compliance_pct: float = 0.0
    server_5xx_count: int = 0

    # Performance
    avg_response_time_ms: float = 0.0
    max_response_time_ms: float = 0.0

    by_category: Dict[str, CategoryStats] = Field(default_factory=dict)
    endpoint_coverage: List[EndpointCoverageItem] = Field(default_factory=list)
    discrepancies: List[ContractDiscrepancy] = Field(default_factory=list)
