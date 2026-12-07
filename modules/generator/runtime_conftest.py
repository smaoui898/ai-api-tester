"""
Fixtures et helpers partagés générés automatiquement par le Module 3 (Test Generator).
Architecture : Auth Manager | Data Manager | Request Engine | Response Validator.
Ne pas modifier dans generated_tests/ : modifier modules/generator/runtime_conftest.py.
"""
import base64
import json
import mimetypes
import os
import re
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import quote
import jsonschema
import pytest
import requests

# PNG 1x1 valide en mémoire pour les tests d'upload multipart ({{file}})
TINY_PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
    b"\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
    b"\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01"
    b"\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
)

BINARY_CONTENT_PREFIXES = (
    "application/octet-stream",
    "application/pdf",
    "application/zip",
    "application/vnd.",
    "image/",
    "audio/",
    "video/",
    "text/csv",
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
# Le Module 4 peut cibler une autre configuration / autoriser les suppressions via l'environnement
CONFIG_PATH = Path(os.environ.get("API_TESTER_CONFIG") or PROJECT_ROOT / "config" / "config.json")
CATEGORIES = ("positive", "negative", "boundary", "security")


def pytest_configure(config):
    for name in CATEGORIES + ("destructive",):
        config.addinivalue_line("markers", f"{name}: tests {name}")


def pytest_collection_modifyitems(items):
    """Les tests DELETE passent en dernier pour ne pas détruire les données des autres."""
    items.sort(key=lambda item: item.get_closest_marker("destructive") is not None)


@pytest.fixture(scope="session")
def api_config() -> Dict[str, Any]:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def base_url(api_config: Dict[str, Any]) -> str:
    return api_config["api"]["base_url"].rstrip("/")


@pytest.fixture(scope="session")
def request_timeout(api_config: Dict[str, Any]) -> int:
    return int(api_config.get("api", {}).get("timeout_seconds", 15))


# ============================================================================
# 1. AUTH MANAGER (None, Bearer/JWT, Basic, API Key, OAuth2)
# ============================================================================

def _extract_by_path(data: Any, dotted_path: str) -> Optional[Any]:
    """Extrait une valeur via un chemin pointé (ex: 'societes.0.id' ou 'data.token')."""
    current = data
    for part in dotted_path.split("."):
        if isinstance(current, dict) and part in current:
            current = current[part]
        elif isinstance(current, list) and part.isdigit() and int(part) < len(current):
            current = current[int(part)]
        else:
            return None
    return current


@pytest.fixture(scope="session")
def auth_session(
    api_config: Dict[str, Any], base_url: str, request_timeout: int
) -> Dict[str, Any]:
    """Initialise la session d'authentification selon le type configuré."""
    auth_cfg = api_config.get("auth", {})
    auth_type = str(auth_cfg.get("type", "bearer")).lower()
    credentials = auth_cfg.get("credentials") or {
        k: auth_cfg[k] for k in ("email", "username", "password") if k in auth_cfg
    }
    header_name = auth_cfg.get("header_name", "Authorization")
    token_prefix = auth_cfg.get("token_prefix", "Bearer")

    base_session: Dict[str, Any] = {
        "enabled": bool(auth_cfg.get("enabled", True)) and auth_type != "none",
        "type": auth_type,
        "token": "",
        "login_data": {},
        "credentials": credentials,
        "header_name": header_name,
        "token_prefix": token_prefix,
        "query_param": auth_cfg.get("query_param", ""),
    }

    if not base_session["enabled"]:
        return base_session

    # Cas 1 : API Key statique (header ou query param)
    if auth_type == "api_key":
        base_session["token"] = str(auth_cfg.get("api_key", ""))
        base_session["token_prefix"] = auth_cfg.get("token_prefix", "")
        return base_session

    # Cas 2 : Basic Auth
    if auth_type == "basic":
        user = str(credentials.get("username") or credentials.get("email") or "")
        pwd = str(credentials.get("password") or "")
        encoded = base64.b64encode(f"{user}:{pwd}".encode("utf-8")).decode("ascii")
        base_session["token"] = encoded
        base_session["token_prefix"] = "Basic"
        return base_session

    # Cas 3 : OAuth2 (client_credentials / password en form-urlencoded)
    if auth_type == "oauth2":
        token_url = auth_cfg.get("token_url") or f"{base_url}{auth_cfg.get('login_endpoint', '/oauth/token')}"
        if not token_url.startswith("http"):
            token_url = f"{base_url}{token_url}"
        oauth_payload = {
            "grant_type": auth_cfg.get("grant_type", "client_credentials"),
            **credentials,
        }
        try:
            resp = requests.post(token_url, data=oauth_payload, timeout=request_timeout)
        except requests.RequestException as exc:
            pytest.fail(f"Erreur réseau OAuth2 sur {token_url} : {exc}")
        if resp.status_code not in (200, 201):
            pytest.fail(f"Échec OAuth2 sur {token_url} (HTTP {resp.status_code}): {resp.text[:300]}")
        data = resp.json()
        token_key = auth_cfg.get("token_key", "access_token")
        base_session["token"] = str(_extract_by_path(data, token_key) or "")
        base_session["login_data"] = data
        return base_session

    # Cas 4 : Bearer / JWT (login JSON par défaut)
    login_ep = auth_cfg.get("login_endpoint", "/api/auth/login")
    token_key = auth_cfg.get("token_key", "token")
    try:
        resp = requests.post(f"{base_url}{login_ep}", json=credentials, timeout=request_timeout)
    except requests.RequestException as exc:
        pytest.fail(f"Erreur réseau lors du login sur {login_ep} : {exc}")
    if resp.status_code not in (200, 201):
        pytest.fail(
            f"Échec de l'authentification initiale sur {login_ep} "
            f"(HTTP {resp.status_code}): {resp.text[:300]}"
        )
    data = resp.json()
    base_session["token"] = str(_extract_by_path(data, token_key) or "")
    base_session["login_data"] = data
    if not base_session["token"]:
        pytest.fail(f"Login réussi mais aucun token sous la clé '{token_key}' : vérifiez auth.token_key")
    return base_session


@pytest.fixture(scope="session")
def auth_token(auth_session: Dict[str, Any]) -> str:
    return auth_session["token"]


def _apply_auth(
    auth_session: Dict[str, Any], headers: Dict[str, Any], query: Dict[str, Any]
) -> None:
    """Injecte l'authentification dans les headers ou query params."""
    if not auth_session.get("enabled") or not auth_session.get("token"):
        return
    if auth_session.get("type") == "api_key" and auth_session.get("query_param"):
        query[auth_session["query_param"]] = auth_session["token"]
        return
    prefix = str(auth_session.get("token_prefix", "")).strip()
    token_val = f"{prefix} {auth_session['token']}" if prefix else auth_session["token"]
    headers[auth_session.get("header_name", "Authorization")] = token_val


# ============================================================================
# 2. DATA MANAGER (Placeholders, Pagination, Fichiers Multipart)
# ============================================================================

def _extract_items_from_response(payload: Any) -> List[Any]:
    """Supporte listes brutes, pagination (content/data/items/results/records/rows) et HAL (_embedded)."""
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in ("content", "data", "items", "results", "records", "rows", "list", "values"):
            val = payload.get(key)
            if isinstance(val, list):
                return val
            if isinstance(val, dict):
                nested = _extract_items_from_response(val)
                if nested:
                    return nested
        embedded = payload.get("_embedded")
        if isinstance(embedded, dict):
            for val in embedded.values():
                if isinstance(val, list):
                    return val
    return []


def _find_ids(
    collection: str, key: str, base_url: str, auth_session: Dict[str, Any],
    api_config: Dict[str, Any], request_timeout: int, depth: int = 0,
) -> List[str]:
    """Liste les valeurs `key` d'une collection, y compris imbriquée (/societes/{societeId}/sites)."""
    parent = re.search(r"\{(\w+)\}", collection)
    if parent:
        if depth >= 3:
            return []
        name = parent.group(1)
        parents = _find_ids(
            _collection_for(name, collection, api_config), "id",
            base_url, auth_session, api_config, request_timeout, depth + 1,
        )
        urls = [collection.replace(parent.group(0), p) for p in parents[:5]]
    else:
        urls = [collection]

    for url in urls:
        headers: Dict[str, Any] = {}
        query: Dict[str, Any] = {}
        _apply_auth(auth_session, headers, query)
        try:
            resp = requests.get(f"{base_url}{url}", headers=headers, params=query, timeout=request_timeout)
            items = _extract_items_from_response(resp.json()) if resp.status_code == 200 else []
        except (requests.RequestException, ValueError):
            items = []
        values = [str(i[key]) for i in items if isinstance(i, dict) and i.get(key) is not None]
        if values:
            return values
    return []


def _collection_for(field_name: str, endpoint_path: str, api_config: Dict[str, Any]) -> str:
    """Choisit la collection à interroger : config `lookups` d'abord, sinon déduction."""
    lookups = api_config.get("lookups", {})
    if field_name == "id":
        return lookups.get(endpoint_path) or endpoint_path.split("{")[0].rstrip("/")
    if field_name in lookups:
        return lookups[field_name]
    if field_name.endswith("Id"):
        prefix = "/api" if endpoint_path.startswith("/api/") else ""
        return f"{prefix}/{field_name[:-2].lower()}s"
    return endpoint_path.split("{")[0].rstrip("/")


def _lookup_existing_id(
    field_name: str,
    endpoint_path: str,
    base_url: str,
    auth_session: Dict[str, Any],
    api_config: Dict[str, Any],
    request_timeout: int,
) -> str:
    """Résout {{existing:fieldName}} via test_data, auth.extract ou appel GET."""
    test_data = api_config.get("test_data", {})
    for key in (f"{endpoint_path}:{field_name}", field_name):
        # "id" seul serait ambigu : il désigne une ressource différente selon l'endpoint
        if key != "id" and key in test_data:
            return str(test_data[key])

    extract_rules = api_config.get("auth", {}).get("extract", {})
    if field_name in extract_rules:
        val = _extract_by_path(auth_session.get("login_data", {}), extract_rules[field_name])
        if val is not None:
            return str(val)

    # Pour "id" et "xxxId", on lit l'`id` de la bonne ressource, jamais celui d'une autre
    key = "id" if field_name == "id" or field_name.endswith("Id") else field_name
    values = _find_ids(
        _collection_for(field_name, endpoint_path, api_config), key,
        base_url, auth_session, api_config, request_timeout,
    )
    if not values:
        pytest.skip(f"Aucune donnée existante pour {{{{existing:{field_name}}}}} sur {endpoint_path}")
    return values[0]


def resolve_placeholders(
    value: Any,
    endpoint_path: str,
    base_url: str,
    auth_session: Dict[str, Any],
    api_config: Dict[str, Any],
    run_uid: str,
    request_timeout: int,
) -> Any:
    """Remplace récursivement {{unique}}, {{auth:...}} et {{existing:...}}."""
    if isinstance(value, str):
        result = value.replace("{{unique}}", run_uid)

        creds = auth_session.get("credentials", {})
        if "{{auth:" in result:
            result = re.sub(
                r"\{\{auth:([^}]+)\}\}",
                lambda m: str(creds[m.group(1)]) if m.group(1) in creds
                else pytest.fail(f"auth.credentials ne contient pas '{m.group(1)}'"),
                result,
            )

        if "{{existing:" in result:
            result = re.sub(
                r"\{\{existing:([^}]+)\}\}",
                lambda m: _lookup_existing_id(
                    m.group(1), endpoint_path, base_url, auth_session, api_config, request_timeout
                ),
                result,
            )
        return result

    if isinstance(value, list):
        return [
            resolve_placeholders(v, endpoint_path, base_url, auth_session, api_config, run_uid, request_timeout)
            for v in value
        ]

    if isinstance(value, dict):
        return {
            k: resolve_placeholders(v, endpoint_path, base_url, auth_session, api_config, run_uid, request_timeout)
            for k, v in value.items()
        }

    return value


def _build_multipart_payload(body: Dict[str, Any], test_files: Dict[str, str]) -> Dict[str, Any]:
    """Prépare files= et data= ; `test_files` (config) fournit de vrais PDF/XLSX par champ."""
    files: Dict[str, Any] = {}
    form_data: Dict[str, Any] = {}
    for k, v in body.items():
        if isinstance(v, str) and v.startswith("{{file"):
            filename, mime, content = f"{k}.png", "image/png", TINY_PNG_BYTES
            if k in test_files:
                path = PROJECT_ROOT / test_files[k]
                if not path.is_file():
                    pytest.fail(f"Fichier de test introuvable : {path}")
                filename, content = path.name, path.read_bytes()
                mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
            elif v.startswith("{{file:") and v.endswith("}}"):
                parts = v[7:-2].split(":", 1)
                filename = parts[0] or filename
                if len(parts) > 1 and parts[1]:
                    mime = parts[1]
            files[k] = (filename, content, mime)
        elif isinstance(v, (dict, list)):
            form_data[k] = json.dumps(v, ensure_ascii=False)
        elif v is not None:
            form_data[k] = str(v)
    if not files:
        # Sans fichier, requests n'enverrait pas du multipart (415 au lieu de 400)
        files["_empty"] = (None, "")
    return {"files": files, "data": form_data}


# ============================================================================
# 3. REQUEST ENGINE (GET, POST, PUT, PATCH, DELETE + gestion erreurs réseau)
# ============================================================================

@pytest.fixture
def execute_scenario(
    base_url: str, auth_session: Dict[str, Any], api_config: Dict[str, Any], request_timeout: int,
    record_property,
):
    """Exécute un scénario structuré et retourne la réponse HTTP requests.Response."""

    def _run(
        method: str,
        path_template: str,
        path_params: Dict[str, Any],
        query_params: Dict[str, Any],
        headers: Dict[str, Any],
        body: Any,
        requires_auth: bool,
        content_type: Optional[str] = "application/json",
    ) -> requests.Response:
        run_uid = f"{int(time.time())}_{uuid.uuid4().hex[:6]}"
        env_flag = os.environ.get("API_TESTER_ALLOW_DESTRUCTIVE")
        allow_delete = (env_flag == "1") if env_flag is not None else bool(
            api_config.get("execution", {}).get("allow_destructive", False)
        )
        if method == "DELETE" and requires_auth and "{{existing:" in json.dumps(path_params) and not allow_delete:
            pytest.skip("Suppression d'une donnée réelle désactivée (execution.allow_destructive)")

        r_path = resolve_placeholders(path_params, path_template, base_url, auth_session, api_config, run_uid, request_timeout)
        r_query = resolve_placeholders(query_params, path_template, base_url, auth_session, api_config, run_uid, request_timeout)
        r_headers = resolve_placeholders(dict(headers), path_template, base_url, auth_session, api_config, run_uid, request_timeout)
        r_body = resolve_placeholders(body, path_template, base_url, auth_session, api_config, run_uid, request_timeout)

        url_path = path_template
        for k, v in r_path.items():
            url_path = url_path.replace(f"{{{k}}}", quote(str(v), safe=""))
        url = f"{base_url}{url_path}"

        if requires_auth:
            _apply_auth(auth_session, r_headers, r_query)

        kwargs: Dict[str, Any] = {"headers": r_headers, "params": r_query, "timeout": request_timeout}

        if r_body is not None:
            if content_type == "multipart/form-data" and isinstance(r_body, dict):
                kwargs.update(_build_multipart_payload(r_body, api_config.get("test_files", {})))
            else:
                kwargs["json"] = r_body

        record_property("method", method)
        record_property("endpoint", path_template)
        record_property("url", url)
        try:
            response = requests.request(method=method, url=url, **kwargs)
            # Données reprises par les Modules 4 et 5 (rapport JUnit / JSON)
            record_property("status_code", response.status_code)
            record_property("duration_ms", round(response.elapsed.total_seconds() * 1000))
            content_type_resp = response.headers.get("Content-Type", "")
            record_property("content_type", content_type_resp)
            if "json" in content_type_resp.lower():
                # Corps complet (le Module 5 le valide) ; coupé seulement s'il est énorme
                record_property("response_body", response.text[:200_000])
                record_property("response_truncated", len(response.text) > 200_000)
            return response
        except requests.Timeout:
            pytest.fail(f"Timeout ({request_timeout}s) lors de {method} {url}")
        except requests.RequestException as exc:
            pytest.fail(f"Erreur réseau lors de {method} {url} : {exc}")

    return _run


# ============================================================================
# 4. RESPONSE VALIDATOR (Statut HTTP, Binaire/Téléchargement, JSON Schema)
# ============================================================================

FORMAT_CHECKER = jsonschema.FormatChecker()


@FORMAT_CHECKER.checks("date-time", raises=ValueError)
def _is_datetime(value: Any) -> bool:
    """Accepte aussi les dates sans fuseau (LocalDateTime de Spring)."""
    if not isinstance(value, str):
        return True
    if "T" not in value:
        return False
    value = re.sub(r"(\.\d{6})\d+", r"\1", value.replace("Z", "+00:00"))
    datetime.fromisoformat(value)
    return True


def _adapt_schema(schema: Any, allow_null: bool) -> Any:
    """Traduit `nullable` (OpenAPI 3.0) ; allow_null tolère null sur les champs non requis."""
    if isinstance(schema, list):
        return [_adapt_schema(s, allow_null) for s in schema]
    if not isinstance(schema, dict):
        return schema
    result = {k: _adapt_schema(v, allow_null) for k, v in schema.items() if k != "properties"}
    if "properties" in schema:
        required = schema.get("required", [])
        result["properties"] = {}
        for name, sub in schema["properties"].items():
            sub = _adapt_schema(sub, allow_null)
            if allow_null and name not in required:
                sub = {"anyOf": [sub, {"type": "null"}]}
            result["properties"][name] = sub
    if result.get("nullable") is True and isinstance(result.get("type"), str):
        result["type"] = [result["type"], "null"]
    return result


@pytest.fixture
def validate_response(api_config: Dict[str, Any], record_property):
    """Valide le code HTTP, les téléchargements binaires et le schéma JSON OpenAPI."""
    allow_null = api_config.get("validation", {}).get("allow_null", False)

    def _validate(
        response: requests.Response,
        expected_status: int,
        expected_schema: Optional[Dict[str, Any]] = None,
    ) -> None:
        record_property("expected_status", expected_status)
        assert response.status_code == expected_status, (
            f"Attendu HTTP {expected_status}, reçu HTTP {response.status_code} : {response.text[:300]}"
        )

        if not (200 <= response.status_code < 300):
            return

        ct = (response.headers.get("Content-Type") or "").lower()
        cd = (response.headers.get("Content-Disposition") or "").lower()
        if "attachment" in cd or any(ct.startswith(p) for p in BINARY_CONTENT_PREFIXES):
            assert len(response.content) > 0, "Réponse binaire/téléchargement vide"
            return

        if not expected_schema:
            return
        try:
            payload = response.json()
        except ValueError:
            pytest.fail(f"JSON attendu, reçu '{ct}' : {response.text[:200]!r}")

        schema = _adapt_schema(expected_schema, allow_null)
        validator = jsonschema.Draft202012Validator(schema, format_checker=FORMAT_CHECKER)
        errors = [
            f"{'.'.join(map(str, e.absolute_path)) or '(racine)'} : {e.message}"
            for e in validator.iter_errors(payload)
        ]
        if errors:
            pytest.fail("Réponse non conforme au schéma OpenAPI :\n  " + "\n  ".join(errors[:10]))

    return _validate
