"""
Routes d'exécution asynchrone réelle des tests pytest (Module 4) et persistance SQLite.
"""
import json
import re
import threading
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from modules.analyzer.models import APISpecification
from modules.executor import TestExecutor
from modules.validator import ContractValidator
from ..database import SessionLocal, get_db
from ..db_models import ApiSpecRecord, ExecutionRunRecord
from ..security import CONFIG_PATH, ROOT_DIR

router = APIRouter(tags=["Test Execution"])
TESTS_DIR = ROOT_DIR / "generated_tests"


class RunExecutionRequest(BaseModel):
    spec_id: Optional[int] = None
    include_destructive: bool = False
    keyword: Optional[str] = None
    endpoint_filter: Optional[str] = None


def _execute_in_background(run_id: int, payload: RunExecutionRequest) -> None:
    db = SessionLocal()
    try:
        run_rec = db.query(ExecutionRunRecord).filter(ExecutionRunRecord.id == run_id).first()
        if not run_rec:
            return
        run_rec.status = "RUNNING"
        db.commit()

        cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        executor = TestExecutor(cfg)

        kw = payload.keyword
        if not kw and payload.endpoint_filter:
            # Convertit "POST /api/societes/{id}" -> "post_societes" pour -k pytest
            parts = payload.endpoint_filter.strip().split(" ", 1)
            if len(parts) == 2:
                route = re.sub(r"^/api/", "", parts[1])
                route_id = re.sub(r"\W+", "_", route).strip("_").lower()
                kw = f"test_{parts[0].lower()}_{route_id}"

        exec_out = ROOT_DIR / "reports" / "execution_report.json"
        report = executor.run(
            tests_dir=TESTS_DIR,
            output_report=exec_out,
            include_destructive=payload.include_destructive,
            keyword=kw,
        )

        # Validation Module 5
        spec = None
        if payload.spec_id:
            spec_rec = db.query(ApiSpecRecord).filter(ApiSpecRecord.id == payload.spec_id).first()
            if spec_rec:
                spec = APISpecification(**json.loads(spec_rec.spec_json))
        if spec is None:
            parsed_path = ROOT_DIR / "config" / "parsed_api_spec.json"
            if parsed_path.exists():
                spec = APISpecification(**json.loads(parsed_path.read_text(encoding="utf-8")))

        val_dict = {}
        cov_pct = 0.0
        if spec:
            allow_null = bool(cfg.get("validation", {}).get("allow_null", False))
            metrics = ContractValidator(spec=spec, allow_null=allow_null).evaluate(report.model_dump())
            cov_pct = metrics.endpoint_coverage_pct
            val_dict = metrics.model_dump()
            val_dict["run_id"] = run_id
            val_out = ROOT_DIR / "reports" / "validation_report.json"
            val_out.parent.mkdir(parents=True, exist_ok=True)
            val_out.write_text(json.dumps(val_dict, indent=2, ensure_ascii=False), encoding="utf-8")

        run_rec.total_tests = report.total_tests
        run_rec.passed = report.passed
        run_rec.failed = report.failed
        run_rec.skipped = report.skipped
        run_rec.errors = report.errors
        run_rec.duration_ms = report.total_duration_ms
        run_rec.coverage_pct = cov_pct
        run_rec.execution_report_json = report.model_dump_json()
        run_rec.validation_report_json = json.dumps(val_dict, ensure_ascii=False)
        if not report.health_check_ok or report.errors > 0:
            run_rec.status = "ERROR"
        elif report.failed > 0:
            run_rec.status = "FAILED"
        else:
            run_rec.status = "PASSED"
        db.commit()
    except Exception as exc:
        run_rec = db.query(ExecutionRunRecord).filter(ExecutionRunRecord.id == run_id).first()
        if run_rec:
            run_rec.status = "ERROR"
            run_rec.execution_report_json = json.dumps({"error": str(exc)})
            db.commit()
    finally:
        db.close()


@router.post("/executions/run")
def start_execution(payload: RunExecutionRequest, db: Session = Depends(get_db)):
    if not TESTS_DIR.exists() or not list(TESTS_DIR.glob("test_*.py")):
        raise HTTPException(status_code=400, detail="Aucun fichier test_*.py généré. Générez la suite d'abord.")

    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    api_title = "API"
    if payload.spec_id:
        spec_rec = db.query(ApiSpecRecord).filter(ApiSpecRecord.id == payload.spec_id).first()
        if spec_rec:
            api_title = spec_rec.title

    run_rec = ExecutionRunRecord(
        spec_id=payload.spec_id,
        api_title=api_title,
        api_base_url=cfg.get("api", {}).get("base_url", ""),
        status="PENDING",
    )
    db.add(run_rec)
    db.commit()
    db.refresh(run_rec)

    t = threading.Thread(target=_execute_in_background, args=(run_rec.id, payload), daemon=True)
    t.start()
    return {"run_id": run_rec.id, "status": "PENDING"}


@router.get("/executions/{run_id}")
def get_execution(run_id: int, db: Session = Depends(get_db)):
    rec = db.query(ExecutionRunRecord).filter(ExecutionRunRecord.id == run_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Exécution introuvable.")
    exec_data = json.loads(rec.execution_report_json or "{}")
    return {
        "id": rec.id,
        "status": rec.status,
        "api_title": rec.api_title,
        "total_tests": rec.total_tests,
        "passed": rec.passed,
        "failed": rec.failed,
        "skipped": rec.skipped,
        "errors": rec.errors,
        "duration_ms": rec.duration_ms,
        "coverage_pct": rec.coverage_pct,
        "results": exec_data.get("results", []),
        "health_check_message": exec_data.get("health_check_message", ""),
        "created_at": rec.created_at.isoformat(),
    }


@router.get("/executions")
def list_executions(db: Session = Depends(get_db)):
    rows = db.query(ExecutionRunRecord).order_by(ExecutionRunRecord.id.desc()).limit(50).all()
    return {
        "items": [
            {
                "id": r.id,
                "api_title": r.api_title,
                "status": r.status,
                "total_tests": r.total_tests,
                "passed": r.passed,
                "failed": r.failed,
                "skipped": r.skipped,
                "duration_ms": r.duration_ms,
                "coverage_pct": r.coverage_pct,
                "created_at": r.created_at.strftime("%Y-%m-%d %H:%M:%S"),
                "created_at_short": r.created_at.strftime("%H:%M:%S"),
            }
            for r in rows
        ]
    }
