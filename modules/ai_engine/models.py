"""
Modèles de données Pydantic pour les scénarios de tests générés par le Module 2 (AI Engine).
"""
from typing import Any, ClassVar, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


TestCategory = Literal["positive", "negative", "boundary", "security"]


class TestScenario(BaseModel):
    """Représente un scénario de test abstrait pour un endpoint."""

    __test__: ClassVar[bool] = False  # évite que pytest collecte la classe

    name: str
    description: str = ""
    category: TestCategory
    path_params: Dict[str, Any] = Field(default_factory=dict)
    query_params: Dict[str, Any] = Field(default_factory=dict)
    headers: Dict[str, Any] = Field(default_factory=dict)
    body: Optional[Any] = None  # objet, tableau ou valeur invalide volontaire
    requires_auth: bool = True
    expected_status: int


class EndpointTestSuite(BaseModel):
    """Ensemble des scénarios générés pour un endpoint spécifique."""

    endpoint_id: str
    path: str
    method: str
    provider_used: str = ""
    model_used: str = ""
    scenarios: List[TestScenario] = Field(default_factory=list)
    rejected: List[str] = Field(default_factory=list)  # motifs de rejet
    error: Optional[str] = None


class TestPlan(BaseModel):
    """Plan de test complet regroupant tous les endpoints analysés."""

    __test__: ClassVar[bool] = False

    api_title: str
    api_version: str
    total_endpoints: int
    total_scenarios: int
    suites: List[EndpointTestSuite] = Field(default_factory=list)
