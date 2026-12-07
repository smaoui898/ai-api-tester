"""
Routes OpenAPI : import URL/JSON/YAML (3.x et Swagger 2.0), consultation et proxy Send Request.
"""
import json
from typing import Any, Dict, Optional
from urllib.parse import quote
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
import jsonschema
from pydantic import BaseModel
import requests
from sqlalchemy.orm import Session
import yaml

from modules.analyzer import APISpecification, OpenAPIParser
from modules.validator.analyzer import FORMAT_CHECKER, _adapt_schema
from ..database import get_db
from ..db_models import ApiSpecRecord
from ..security import CONFIG_PATH, MAX_UPLOAD_BYTES, ROOT_DIR, validate_target_url

router = APIRouter(tags=["OpenAPI & Workspace"])


def _normalize_swagger_v2(raw: Dict[str, Any], source_url: Optional[str] = None) -> Dict[str, Any]:
    """Convertit une spec Swagger 2.0 minimale en structure OpenAPI 3.0 compatible OpenAPIParser."""
    if not isinstance(raw, dict) or not str(raw.get("swagger", "")).startswith("2."):
        return raw

    schemes = raw.get("schemes") or ["https"]
    host = raw.get("host") or ""
    base_path = raw.get("basePath") or ""
    server_url = f"{schemes[0]}://{host}{base_path}" if host else base_path
    if not server_url and source_url:
        from urllib.parse import urlparse
        p = urlparse(source_url)
        server_url = f"{p.scheme}://{p.netloc}{base_path}"

    converted: Dict[str, Any] = {
        "openapi": "3.0.0",
        "info": raw.get("info", {"title": "Swagger API", "version": "1.0.0"}),
        "servers": [{"url": server_url}] if server_url else [],
        "paths": {},
        "components": {
            "schemas": raw.get("definitions", {}),
            "securitySchemes": raw.get("securityDefinitions", {}),
        },
        "security": raw.get("security", []),
    }

    def _rewrite_refs(obj: Any) -> Any:
        if isinstance(obj, list):
            return [_rewrite_refs(x) for x in obj]
        if isinstance(obj, dict):
            return {
                k: (v.replace("#/definitions/", "#/components/schemas/") if k == "$ref" and isinstance(v, str) else _rewrite_refs(v))
                for k, v in obj.items()
            }
        return obj

    for path_str, path_item in raw.get("paths", {}).items():
        if not isinstance(path_item, dict):
            continue
        new_item: Dict[str, Any] = {}
        for method, op in path_item.items():
            if method.lower() not in ("get", "post", "put", "delete", "patch") or not isinstance(op, dict):
                continue
            new_op = dict(op)
            params = []
            rb_schema = None
            rb_req = False
            for p in op.get("parameters", []):
                if p.get("in") == "body":
                    rb_schema = _rewrite_refs(p.get("schema", {}))
                    rb_req = bool(p.get("required", False))
                else:
                    params.append(_rewrite_refs(p))
            new_op["parameters"] = params
            if rb_schema is not None:
                ct = (op.get("consumes") or ["application/json"])[0]
                new_op["requestBody"] = {
                    "required": rb_req,
                    "content": {ct: {"schema": rb_schema}},
                }
            new_resps = {}
            for code, r_obj in op.get("responses", {}).items():
                r_copy = {"description": r_obj.get("description", "")}
                if "schema" in r_obj:
                    ct = (op.get("produces") or ["application/json"])[0]
                    r_copy["content"] = {ct: {"schema": _rewrite_refs(r_obj["schema"])}}
                new_resps[str(code)] = r_copy
            new_op["responses"] = new_resps
            new_item[method] = new_op
        converted["paths"][path_str] = new_item

    converted["components"] = _rewrite_refs(converted["components"])
    return converted


def _save_spec(spec: APISpecification, source: str, db: Session) -> Dict[str, Any]:
    spec_json = spec.model_dump_json()
    rec = ApiSpecRecord(
        title=spec.title,
        version=spec.version,
        base_url=spec.base_url or "",
        source=source,
        spec_json=spec_json,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)

    # Synchronise parsed_api_spec.json et config.json pour garder les CLI compatibles
    parsed_path = ROOT_DIR / "config" / "parsed_api_spec.json"
    parsed_path.write_text(spec_json, encoding="utf-8")
    if CONFIG_PATH.exists():
        cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        if spec.base_url:
            cfg.setdefault("api", {})["base_url"] = spec.base_url
        if source.startswith("http"):
            cfg.setdefault("api", {})["openapi_url"] = source
        CONFIG_PATH.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")

    data = spec.model_dump()
    data["id"] = rec.id
    return data


class ImportUrlRequest(BaseModel):
    openapi_url: str
    base_url: Optional[str] = None


class ProxyRequest(BaseModel):
    base_url: str
    method: str
    path: str
    path_params: Dict[str, Any] = {}
    query_params: Dict[str, Any] = {}
    headers: Dict[str, Any] = {}
    body: Optional[Any] = None
    use_auth: bool = False
    expected_schemas: Dict[str, Any] = {}


@router.get("/health")
def health():
    return {"status": "ok", "service": "API Test Intelligence"}


@router.get("/specs/current")
def get_current_spec(db: Session = Depends(get_db)):
    rec = db.query(ApiSpecRecord).order_by(ApiSpecRecord.id.desc()).first()
    if not rec:
        parsed_path = ROOT_DIR / "config" / "parsed_api_spec.json"
        if parsed_path.exists():
            spec = APISpecification(**json.loads(parsed_path.read_text(encoding="utf-8")))
            return _save_spec(spec, spec.base_url or "local", db)
        raise HTTPException(status_code=404, detail="Aucune spécification importée.")
    data = json.loads(rec.spec_json)
    data["id"] = rec.id
    return data


@router.get("/specs")
def list_specs(db: Session = Depends(get_db)):
    rows = db.query(ApiSpecRecord).order_by(ApiSpecRecord.id.desc()).limit(20).all()
    return {
        "items": [
            {"id": r.id, "title": r.title, "version": r.version, "base_url": r.base_url, "created_at": r.created_at.isoformat()}
            for r in rows
        ]
    }


@router.post("/specs/import-url")
def import_from_url(payload: ImportUrlRequest, db: Session = Depends(get_db)):
    try:
        validate_target_url(payload.openapi_url)
        resp = requests.get(payload.openapi_url, timeout=15)
        resp.raise_for_status()
        if len(resp.content) > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="Spécification trop volumineuse (> 5 Mo).")
        try:
            raw = resp.json()
        except ValueError:
            raw = yaml.safe_load(resp.text)
        raw = _normalize_swagger_v2(raw, payload.openapi_url)
        spec = OpenAPIParser(raw).parse()
        if payload.base_url:
            spec.base_url = payload.base_url.rstrip("/")
        return _save_spec(spec, payload.openapi_url, db)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Impossible d'analyser l'URL OpenAPI : {exc}") from exc


@router.post("/specs/import-file")
async def import_from_file(
    file: UploadFile = File(...),
    base_url: Optional[str] = Form(None),
    db: Session = Depends(get_db),
):
    content = await file.read()
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Fichier trop volumineux (> 5 Mo).")
    try:
        text = content.decode("utf-8")
        if (file.filename or "").lower().endswith((".yaml", ".yml")):
            raw = yaml.safe_load(text)
        else:
            raw = json.loads(text)
        raw = _normalize_swagger_v2(raw)
        spec = OpenAPIParser(raw).parse()
        if base_url:
            spec.base_url = base_url.rstrip("/")
        return _save_spec(spec, file.filename or "upload", db)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Fichier OpenAPI invalide : {exc}") from exc


@router.post("/specs/proxy-request")
def proxy_request(payload: ProxyRequest):
    """Exécute une requête en direct depuis le Workspace et valide le schéma de réponse."""
    try:
        validate_target_url(payload.base_url)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    url_path = payload.path
    for k, v in payload.path_params.items():
        url_path = url_path.replace(f"{{{k}}}", quote(str(v), safe=""))
    url = f"{payload.base_url.rstrip('/')}{url_path}"

    headers = dict(payload.headers)
    if payload.use_auth and CONFIG_PATH.exists():
        cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        auth_cfg = cfg.get("auth", {})
        if auth_cfg.get("enabled") and auth_cfg.get("type") == "bearer":
            try:
                login_url = f"{payload.base_url.rstrip('/')}{auth_cfg.get('login_endpoint', '/api/auth/login')}"
                lr = requests.post(login_url, json=auth_cfg.get("credentials", {}), timeout=10)
                if lr.status_code in (200, 201):
                    token = lr.json().get(auth_cfg.get("token_key", "token"), "")
                    if token:
                        headers[auth_cfg.get("header_name", "Authorization")] = f"{auth_cfg.get('token_prefix', 'Bearer')} {token}".strip()
            except requests.RequestException:
                pass

    try:
        resp = requests.request(
            method=payload.method.upper(),
            url=url,
            headers=headers,
            params={k: v for k, v in payload.query_params.items() if v != ""},
            json=payload.body if payload.body is not None else None,
            timeout=15,
        )
    except requests.RequestException as exc:
        raise HTTPException(status_code=502, detail=f"Erreur réseau vers {url} : {exc}") from exc

    try:
        resp_body: Any = resp.json()
    except ValueError:
        resp_body = resp.text[:5000]

    schema_valid = None
    schema_errors = []
    resp_info = payload.expected_schemas.get(str(resp.status_code)) or {}
    schema = resp_info.get("schema_details") if isinstance(resp_info, dict) else None
    if schema and isinstance(resp_body, (dict, list)):
        allow_null = False
        if CONFIG_PATH.exists():
            allow_null = bool(json.loads(CONFIG_PATH.read_text(encoding="utf-8")).get("validation", {}).get("allow_null", False))
        adapted = _adapt_schema(schema, allow_null)
        validator = jsonschema.Draft202012Validator(adapted, format_checker=FORMAT_CHECKER)
        errs = [
            f"{'.'.join(map(str, e.absolute_path)) or '(racine)'} : {e.message}"
            for e in validator.iter_errors(resp_body)
        ]
        schema_valid = len(errs) == 0
        schema_errors = errs[:10]

    return {
        "status_code": resp.status_code,
        "response_time_ms": round(resp.elapsed.total_seconds() * 1000, 2),
        "headers": dict(resp.headers),
        "body": resp_body,
        "schema_valid": schema_valid,
        "schema_errors": schema_errors,
    }
