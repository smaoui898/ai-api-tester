"""
Routes de rapports (Module 5), API Quality Score et exports JSON/HTML/PDF.
"""
import json
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse, Response
from sqlalchemy.orm import Session

from modules.analyzer.models import APISpecification
from modules.quality import compute_quality_score
from modules.validator import ValidationMetrics, render_html_dashboard
from ..database import get_db
from ..db_models import ApiSpecRecord, ExecutionRunRecord
from ..security import ROOT_DIR

router = APIRouter(tags=["Reports & Quality Score"])


def _build_simple_pdf(lines: list) -> bytes:
    """Génère un PDF minimal valide 1.4 sans dépendance externe."""
    safe_lines = [
        ln.encode("latin-1", "replace").decode("latin-1").replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        for ln in lines[:42]
    ]
    text_ops = ["BT", "/F1 11 Tf", "50 780 Td", "16 TL"]
    for i, ln in enumerate(safe_lines):
        if i == 0:
            text_ops.append(f"({ln}) Tj")
        else:
            text_ops.append(f"T* ({ln}) Tj")
    text_ops.append("ET")
    stream = "\n".join(text_ops).encode("latin-1")

    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n",
        f"4 0 obj << /Length {len(stream)} >> stream\n".encode("latin-1") + stream + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = []
    for obj in objs:
        offsets.append(len(pdf))
        pdf.extend(obj)
    xref_pos = len(pdf)
    pdf.extend(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode("latin-1"))
    for off in offsets:
        pdf.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    pdf.extend(
        f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("latin-1")
    )
    return bytes(pdf)


def _get_report_dict(run_id: Optional[str], db: Session) -> dict:
    if run_id and run_id != "latest":
        rec = db.query(ExecutionRunRecord).filter(ExecutionRunRecord.id == int(run_id)).first()
        if not rec or not rec.validation_report_json or rec.validation_report_json == "{}":
            raise HTTPException(status_code=404, detail="Rapport introuvable.")
        data = json.loads(rec.validation_report_json)
        data["run_id"] = rec.id
        return data

    rec = db.query(ExecutionRunRecord).order_by(ExecutionRunRecord.id.desc()).first()
    if rec and rec.validation_report_json and rec.validation_report_json != "{}":
        data = json.loads(rec.validation_report_json)
        data["run_id"] = rec.id
        return data

    val_path = ROOT_DIR / "reports" / "validation_report.json"
    if val_path.exists():
        data = json.loads(val_path.read_text(encoding="utf-8"))
        data["run_id"] = "latest"
        return data

    raise HTTPException(status_code=404, detail="Aucun rapport disponible.")


@router.get("/reports/latest")
def latest_report(db: Session = Depends(get_db)):
    return _get_report_dict("latest", db)


@router.get("/reports/{run_id}")
def report_by_run(run_id: str, db: Session = Depends(get_db)):
    return _get_report_dict(run_id, db)


@router.get("/reports/{run_id}/export")
def export_report(run_id: str, fmt: str = "json", db: Session = Depends(get_db)):
    data = _get_report_dict(run_id, db)
    if fmt == "json":
        return JSONResponse(
            content=data,
            headers={"Content-Disposition": "attachment; filename=validation_report.json"},
        )
    metrics = ValidationMetrics(**{k: v for k, v in data.items() if k != "run_id"})
    if fmt == "html":
        return HTMLResponse(
            content=render_html_dashboard(metrics),
            headers={"Content-Disposition": "attachment; filename=dashboard.html"},
        )
    if fmt == "pdf":
        lines = [
            f"API Test Intelligence - Rapport ({metrics.api_title} v{metrics.api_version})",
            f"Cible : {metrics.api_base_url}",
            f"Date  : {metrics.generated_at}",
            "----------------------------------------------------------------",
            f"Tests executes   : {metrics.total_tests} (PASSED: {metrics.passed} | FAILED: {metrics.failed} | SKIPPED: {metrics.skipped})",
            f"Taux de reussite : {metrics.pass_rate_pct}% (Valid Test Rate: {metrics.valid_tests_pct}%)",
            f"Couverture API   : {metrics.endpoint_coverage_pct}% ({metrics.tested_endpoints}/{metrics.total_openapi_endpoints})",
            f"Conformite JSON  : {metrics.contract_compliance_pct}% ({metrics.schema_compliant_count}/{metrics.schemas_validated})",
            f"Latence moyenne  : {metrics.avg_response_time_ms} ms (Max: {metrics.max_response_time_ms} ms)",
            "----------------------------------------------------------------",
            f"Ecarts detectes ({len(metrics.discrepancies)}) :",
        ]
        for d in metrics.discrepancies[:25]:
            lines.append(f"- [{d.issue_type}] {d.method} {d.endpoint} : {d.details[:75]}")
        return Response(
            content=_build_simple_pdf(lines),
            media_type="application/pdf",
            headers={"Content-Disposition": "attachment; filename=api_test_report.pdf"},
        )
    raise HTTPException(status_code=400, detail="Format non supporté (json, html, pdf).")


@router.get("/quality-score")
def quality_score(spec_id: Optional[int] = None, db: Session = Depends(get_db)):
    spec = None
    if spec_id:
        rec = db.query(ApiSpecRecord).filter(ApiSpecRecord.id == spec_id).first()
        if rec:
            spec = APISpecification(**json.loads(rec.spec_json))
    if spec is None:
        parsed_path = ROOT_DIR / "config" / "parsed_api_spec.json"
        if parsed_path.exists():
            spec = APISpecification(**json.loads(parsed_path.read_text(encoding="utf-8")))
    if spec is None:
        raise HTTPException(status_code=404, detail="Aucune spécification chargée.")
    return compute_quality_score(spec)
