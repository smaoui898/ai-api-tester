"""
Routes de génération et de gestion CRUD des scénarios (IA ou déterministe).
"""
import json
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from modules.ai_engine import EndpointTestSuite, MultiLLMClient, ScenarioGenerator, TestPlan, TestScenario
from modules.ai_engine.deterministic import generate_deterministic_plan, generate_deterministic_suite
from modules.analyzer.models import APISpecification
from modules.generator import PytestCodeGenerator
from ..database import get_db
from ..db_models import ApiSpecRecord, ScenarioRecord
from ..security import CONFIG_PATH, ROOT_DIR

router = APIRouter(tags=["Scénarios IA"])


class GenerateScenariosRequest(BaseModel):
    spec_id: int
    limit: Optional[int] = None
    path_filter: Optional[str] = None
    endpoints: Optional[List[str]] = None
    provider: str = "auto"


class UpdateScenarioRequest(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    expected_status: Optional[int] = None
    body: Optional[Any] = None
    query_params: Optional[Dict[str, Any]] = None
    path_params: Optional[Dict[str, Any]] = None
    requires_auth: Optional[bool] = None


class SelectScenarioRequest(BaseModel):
    selected: bool


def _serialize_scenario(r: ScenarioRecord) -> Dict[str, Any]:
    return {
        "id": r.id,
        "spec_id": r.spec_id,
        "endpoint_key": r.endpoint_key,
        "method": r.method,
        "path": r.path,
        "name": r.name,
        "description": r.description,
        "category": r.category,
        "path_params": json.loads(r.path_params_json or "{}"),
        "query_params": json.loads(r.query_params_json or "{}"),
        "headers": json.loads(r.headers_json or "{}"),
        "body": json.loads(r.body_json or "null"),
        "requires_auth": r.requires_auth,
        "expected_status": r.expected_status,
        "provider_used": r.provider_used,
        "model_used": r.model_used,
        "selected": r.selected,
        "pytest_code": r.pytest_code,
        "last_status": r.last_status,
    }


def _sync_scenarios_json(spec: APISpecification, rows: List[ScenarioRecord]) -> None:
    """Maintient config/generated_scenarios.json synchronisé avec les scénarios sélectionnés."""
    by_ep: Dict[str, EndpointTestSuite] = {}
    for r in rows:
        if not r.selected:
            continue
        if r.endpoint_key not in by_ep:
            by_ep[r.endpoint_key] = EndpointTestSuite(
                endpoint_id=r.endpoint_key,
                path=r.path,
                method=r.method,
                provider_used=r.provider_used,
                model_used=r.model_used,
                scenarios=[],
            )
        by_ep[r.endpoint_key].scenarios.append(
            TestScenario(
                name=r.name,
                description=r.description,
                category=r.category,
                path_params=json.loads(r.path_params_json or "{}"),
                query_params=json.loads(r.query_params_json or "{}"),
                headers=json.loads(r.headers_json or "{}"),
                body=json.loads(r.body_json or "null"),
                requires_auth=r.requires_auth,
                expected_status=r.expected_status,
            )
        )
    suites = list(by_ep.values())
    plan = TestPlan(
        api_title=spec.title,
        api_version=spec.version,
        total_endpoints=len(suites),
        total_scenarios=sum(len(s.scenarios) for s in suites),
        suites=suites,
    )
    out = ROOT_DIR / "config" / "generated_scenarios.json"
    out.write_text(plan.model_dump_json(indent=2), encoding="utf-8")


@router.get("/scenarios")
def list_scenarios(
    spec_id: Optional[int] = None,
    endpoint_key: Optional[str] = None,
    db: Session = Depends(get_db),
):
    q = db.query(ScenarioRecord)
    if spec_id is not None:
        q = q.filter(ScenarioRecord.spec_id == spec_id)
    if endpoint_key:
        q = q.filter(ScenarioRecord.endpoint_key == endpoint_key)
    rows = q.order_by(ScenarioRecord.id.asc()).all()
    return {"items": [_serialize_scenario(r) for r in rows]}


@router.post("/scenarios/generate")
def generate_scenarios(payload: GenerateScenariosRequest, db: Session = Depends(get_db)):
    spec_rec = db.query(ApiSpecRecord).filter(ApiSpecRecord.id == payload.spec_id).first()
    if not spec_rec:
        raise HTTPException(status_code=404, detail="Spécification introuvable.")

    spec = APISpecification(**json.loads(spec_rec.spec_json))
    endpoints = spec.endpoints
    if payload.path_filter:
        endpoints = [ep for ep in endpoints if payload.path_filter in ep.path]
    if payload.endpoints:
        targets = {e.strip().upper() for e in payload.endpoints}
        endpoints = [ep for ep in endpoints if f"{ep.method} {ep.path}".upper() in targets]
    if payload.limit and payload.limit > 0:
        endpoints = endpoints[: payload.limit]

    if not endpoints:
        raise HTTPException(status_code=400, detail="Aucun endpoint correspondant trouvé.")

    if payload.provider == "deterministic":
        plan = generate_deterministic_plan(spec, endpoints)
    else:
        cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8")) if CONFIG_PATH.exists() else {}
        llm_cfg = dict(cfg.get("llm", {}))
        if payload.provider != "auto":
            llm_cfg["provider_order"] = [payload.provider]
        try:
            client = MultiLLMClient(llm_cfg)
            generator = ScenarioGenerator(client)
            plan = generator.generate_test_plan(
                spec,
                limit=payload.limit if payload.limit and payload.limit > 0 else None,
                path_filter=payload.path_filter,
                endpoints_filter=payload.endpoints,
            )
            # Si un endpoint a échoué côté LLM (suite.error), bascule sur le générateur déterministe
            ep_map = {(ep.method.upper(), ep.path): ep for ep in endpoints}
            fixed_suites = []
            for s in plan.suites:
                if s.error or not s.scenarios:
                    ep_obj = ep_map.get((s.method.upper(), s.path))
                    if ep_obj:
                        fixed_suites.append(generate_deterministic_suite(ep_obj))
                        continue
                fixed_suites.append(s)
            plan.suites = fixed_suites
        except Exception:
            # Fallback déterministe garanti si aucun fournisseur IA n'est disponible
            plan = generate_deterministic_plan(spec, endpoints)

    codegen = PytestCodeGenerator(spec=spec)
    ep_keys_replaced = {f"{s.method} {s.path}" for s in plan.suites}
    db.query(ScenarioRecord).filter(
        ScenarioRecord.spec_id == spec_rec.id,
        ScenarioRecord.endpoint_key.in_(ep_keys_replaced),
    ).delete(synchronize_session=False)

    created = 0
    for suite in plan.suites:
        used_names = set()
        for sc in suite.scenarios:
            code = codegen._render_test_function(suite, sc, used_names)
            rec = ScenarioRecord(
                spec_id=spec_rec.id,
                endpoint_key=f"{suite.method} {suite.path}",
                method=suite.method,
                path=suite.path,
                name=sc.name,
                description=sc.description,
                category=sc.category,
                path_params_json=json.dumps(sc.path_params),
                query_params_json=json.dumps(sc.query_params),
                headers_json=json.dumps(sc.headers),
                body_json=json.dumps(sc.body),
                requires_auth=sc.requires_auth,
                expected_status=sc.expected_status,
                provider_used=suite.provider_used,
                model_used=suite.model_used,
                selected=True,
                pytest_code=code,
            )
            db.add(rec)
            created += 1

    db.commit()
    all_rows = db.query(ScenarioRecord).filter(ScenarioRecord.spec_id == spec_rec.id).all()
    _sync_scenarios_json(spec, all_rows)
    return {"generated": created, "endpoints": len(plan.suites)}


@router.patch("/scenarios/{scenario_id}/select")
def toggle_select(scenario_id: int, payload: SelectScenarioRequest, db: Session = Depends(get_db)):
    rec = db.query(ScenarioRecord).filter(ScenarioRecord.id == scenario_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Scénario introuvable.")
    rec.selected = payload.selected
    db.commit()
    return {"id": rec.id, "selected": rec.selected}


@router.put("/scenarios/{scenario_id}")
def update_scenario(scenario_id: int, payload: UpdateScenarioRequest, db: Session = Depends(get_db)):
    rec = db.query(ScenarioRecord).filter(ScenarioRecord.id == scenario_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Scénario introuvable.")
    if payload.name is not None:
        rec.name = payload.name
    if payload.description is not None:
        rec.description = payload.description
    if payload.expected_status is not None:
        rec.expected_status = payload.expected_status
    if payload.body is not None:
        rec.body_json = json.dumps(payload.body)
    if payload.query_params is not None:
        rec.query_params_json = json.dumps(payload.query_params)
    if payload.path_params is not None:
        rec.path_params_json = json.dumps(payload.path_params)
    if payload.requires_auth is not None:
        rec.requires_auth = payload.requires_auth
    db.commit()
    return _serialize_scenario(rec)


@router.delete("/scenarios/{scenario_id}")
def delete_scenario(scenario_id: int, db: Session = Depends(get_db)):
    rec = db.query(ScenarioRecord).filter(ScenarioRecord.id == scenario_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Scénario introuvable.")
    db.delete(rec)
    db.commit()
    return {"deleted": scenario_id}
