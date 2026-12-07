"""
Routes de génération, consultation et téléchargement des suites pytest (Module 3).
"""
import io
import json
import zipfile
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from modules.ai_engine.models import TestPlan
from modules.analyzer.models import APISpecification
from modules.generator import PytestCodeGenerator
from ..database import get_db
from ..db_models import ApiSpecRecord, ScenarioRecord
from ..security import ROOT_DIR
from .scenarios import _sync_scenarios_json

router = APIRouter(tags=["Test Suites Pytest"])
TESTS_DIR = ROOT_DIR / "generated_tests"


class GenerateSuiteRequest(BaseModel):
    spec_id: Optional[int] = None


@router.post("/suites/generate")
def generate_suite(payload: GenerateSuiteRequest, db: Session = Depends(get_db)):
    spec = None
    if payload.spec_id:
        spec_rec = db.query(ApiSpecRecord).filter(ApiSpecRecord.id == payload.spec_id).first()
        if spec_rec:
            spec = APISpecification(**json.loads(spec_rec.spec_json))
            rows = db.query(ScenarioRecord).filter(ScenarioRecord.spec_id == spec_rec.id).all()
            if rows:
                _sync_scenarios_json(spec, rows)

    if spec is None:
        spec_path = ROOT_DIR / "config" / "parsed_api_spec.json"
        if spec_path.exists():
            spec = APISpecification(**json.loads(spec_path.read_text(encoding="utf-8")))

    scenarios_path = ROOT_DIR / "config" / "generated_scenarios.json"
    if not scenarios_path.exists():
        raise HTTPException(status_code=400, detail="Aucun scénario généré pour construire la suite.")

    plan = TestPlan(**json.loads(scenarios_path.read_text(encoding="utf-8")))
    summary = PytestCodeGenerator(spec=spec).generate(test_plan=plan, output_dir=TESTS_DIR, clean=True)
    return {"files": summary, "total_tests": sum(summary.values())}


@router.get("/suites")
def list_suite_files():
    if not TESTS_DIR.exists():
        return {"files": []}
    files = sorted(TESTS_DIR.glob("*.py"), key=lambda p: (p.name != "conftest.py", p.name))
    return {"files": [{"name": f.name, "size_bytes": f.stat().st_size} for f in files]}


@router.get("/suites/files/{filename}")
def read_suite_file(filename: str):
    if "/" in filename or "\\" in filename or ".." in filename:
        raise HTTPException(status_code=400, detail="Nom de fichier invalide.")
    target = TESTS_DIR / filename
    if not target.is_file():
        raise HTTPException(status_code=404, detail="Fichier introuvable.")
    return {"name": target.name, "content": target.read_text(encoding="utf-8")}


@router.get("/suites/download")
def download_suite_zip():
    if not TESTS_DIR.exists():
        raise HTTPException(status_code=404, detail="Aucune suite générée.")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in TESTS_DIR.glob("*.py"):
            zf.write(f, arcname=f"generated_tests/{f.name}")
        ini = TESTS_DIR / "pytest.ini"
        if ini.exists():
            zf.write(ini, arcname="generated_tests/pytest.ini")
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/zip",
        headers={"Content-Disposition": "attachment; filename=pytest_suite.zip"},
    )
