"""
Modèles SQLAlchemy pour persister specs OpenAPI, scénarios et historique d'exécutions.
"""
from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship
from .database import Base


def _utcnow():
    return datetime.now(timezone.utc)


class ApiSpecRecord(Base):
    __tablename__ = "api_specs"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), nullable=False)
    version = Column(String(64), default="1.0.0")
    base_url = Column(String(512), default="")
    source = Column(String(512), default="")
    spec_json = Column(Text, nullable=False)
    created_at = Column(DateTime, default=_utcnow)

    scenarios = relationship("ScenarioRecord", back_populates="spec", cascade="all, delete-orphan")


class ScenarioRecord(Base):
    __tablename__ = "scenarios"

    id = Column(Integer, primary_key=True, index=True)
    spec_id = Column(Integer, ForeignKey("api_specs.id", ondelete="CASCADE"), nullable=False, index=True)
    endpoint_key = Column(String(512), nullable=False, index=True)  # ex: "POST /api/societes"
    method = Column(String(16), nullable=False)
    path = Column(String(512), nullable=False)
    name = Column(String(255), nullable=False)
    description = Column(Text, default="")
    category = Column(String(32), nullable=False)
    path_params_json = Column(Text, default="{}")
    query_params_json = Column(Text, default="{}")
    headers_json = Column(Text, default="{}")
    body_json = Column(Text, default="null")
    requires_auth = Column(Boolean, default=True)
    expected_status = Column(Integer, default=200)
    provider_used = Column(String(64), default="")
    model_used = Column(String(128), default="")
    selected = Column(Boolean, default=True)
    pytest_code = Column(Text, default="")
    last_status = Column(String(32), nullable=True)

    spec = relationship("ApiSpecRecord", back_populates="scenarios")


class ExecutionRunRecord(Base):
    __tablename__ = "execution_runs"

    id = Column(Integer, primary_key=True, index=True)
    spec_id = Column(Integer, nullable=True)
    api_title = Column(String(255), default="API")
    api_base_url = Column(String(512), default="")
    status = Column(String(32), default="PENDING")  # PENDING, RUNNING, PASSED, FAILED, ERROR
    total_tests = Column(Integer, default=0)
    passed = Column(Integer, default=0)
    failed = Column(Integer, default=0)
    skipped = Column(Integer, default=0)
    errors = Column(Integer, default=0)
    duration_ms = Column(Float, default=0.0)
    coverage_pct = Column(Float, default=0.0)
    execution_report_json = Column(Text, default="{}")
    validation_report_json = Column(Text, default="{}")
    created_at = Column(DateTime, default=_utcnow)
