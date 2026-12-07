"""
Routes de configuration des fournisseurs IA (clés masquées) et de l'authentification cible.
"""
import json
import os
from typing import Any, Dict, List, Optional
from fastapi import APIRouter
from pydantic import BaseModel
import requests

from modules.ai_engine.llm_client import load_dotenv_file
from ..security import CONFIG_PATH, update_env_keys

router = APIRouter(tags=["Settings"])


class SettingsUpdateRequest(BaseModel):
    provider_order: Optional[List[str]] = None
    ollama_base_url: Optional[str] = None
    ollama_model: Optional[str] = None
    api_keys: Dict[str, str] = {}
    auth: Optional[Dict[str, Any]] = None


class TestProviderRequest(BaseModel):
    provider: str


def _has_key(env_names: List[str]) -> bool:
    for ev in env_names:
        val = os.environ.get(ev, "").strip()
        if val and not val.endswith("..."):
            return True
    return False


@router.get("/settings")
def get_settings():
    load_dotenv_file()
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8")) if CONFIG_PATH.exists() else {}
    llm = cfg.get("llm", {})
    providers = llm.get("providers", {})
    ollama_cfg = providers.get("ollama", {})

    # Ne jamais renvoyer de mot de passe ou de clé API en clair
    auth_safe = dict(cfg.get("auth", {}))
    if "credentials" in auth_safe and isinstance(auth_safe["credentials"], dict):
        creds = dict(auth_safe["credentials"])
        if "password" in creds:
            creds["password"] = "********"
        auth_safe["credentials"] = creds
    if "api_key" in auth_safe:
        auth_safe["api_key"] = "********"

    return {
        "provider_order": llm.get("provider_order", ["gemini", "openrouter", "ollama"]),
        "ollama_base_url": ollama_cfg.get("base_url", "http://localhost:11434"),
        "ollama_model": (ollama_cfg.get("models") or ["qwen2.5-coder:7b"])[0],
        "configured_keys": {
            "gemini": _has_key(providers.get("gemini", {}).get("api_key_envs", ["GEMINI_API_KEY"])),
            "openrouter": _has_key(providers.get("openrouter", {}).get("api_key_envs", ["OPENROUTER_API_KEY"])),
        },
        "auth": auth_safe,
    }


@router.put("/settings")
def update_settings(payload: SettingsUpdateRequest):
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8")) if CONFIG_PATH.exists() else {}
    llm = cfg.setdefault("llm", {})
    providers = llm.setdefault("providers", {})

    if payload.provider_order:
        llm["provider_order"] = payload.provider_order
    if payload.ollama_base_url or payload.ollama_model:
        ol = providers.setdefault("ollama", {})
        if payload.ollama_base_url:
            ol["base_url"] = payload.ollama_base_url
        if payload.ollama_model:
            models = [m for m in ol.get("models", []) if m != payload.ollama_model]
            ol["models"] = [payload.ollama_model] + models

    env_updates: Dict[str, str] = {}
    if payload.api_keys.get("gemini"):
        env_updates["GEMINI_API_KEY"] = payload.api_keys["gemini"].strip()
        gem_envs = providers.setdefault("gemini", {}).setdefault("api_key_envs", [])
        if "GEMINI_API_KEY" not in gem_envs:
            gem_envs.insert(0, "GEMINI_API_KEY")
    if payload.api_keys.get("openrouter"):
        env_updates["OPENROUTER_API_KEY"] = payload.api_keys["openrouter"].strip()
        or_envs = providers.setdefault("openrouter", {}).setdefault("api_key_envs", [])
        if "OPENROUTER_API_KEY" not in or_envs:
            or_envs.insert(0, "OPENROUTER_API_KEY")
    if env_updates:
        update_env_keys(env_updates)

    if payload.auth is not None:
        existing_auth = cfg.get("auth", {})
        new_auth = dict(existing_auth)
        for k in ("enabled", "type", "login_endpoint", "token_key", "header_name", "token_prefix"):
            if k in payload.auth:
                new_auth[k] = payload.auth[k]
        cfg["auth"] = new_auth

    CONFIG_PATH.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
    return {"saved": True}


@router.post("/settings/test-provider")
def test_provider(payload: TestProviderRequest):
    load_dotenv_file()
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8")) if CONFIG_PATH.exists() else {}
    providers = cfg.get("llm", {}).get("providers", {})
    prov = payload.provider.lower()

    if prov == "ollama":
        base_url = providers.get("ollama", {}).get("base_url", "http://localhost:11434").rstrip("/")
        try:
            r = requests.get(f"{base_url}/api/tags", timeout=5)
            return {"ok": r.status_code == 200, "detail": f"HTTP {r.status_code}"}
        except requests.RequestException as exc:
            return {"ok": False, "detail": str(exc)}

    if prov == "openrouter":
        envs = providers.get("openrouter", {}).get("api_key_envs", ["OPENROUTER_API_KEY"])
        key = next((os.environ.get(e, "").strip() for e in envs if os.environ.get(e, "").strip() and not os.environ.get(e, "").strip().endswith("...")), "")
        if not key:
            return {"ok": False, "detail": "Aucune clé OpenRouter configurée"}
        try:
            r = requests.get("https://openrouter.ai/api/v1/models", headers={"Authorization": f"Bearer {key}"}, timeout=8)
            return {"ok": r.status_code == 200, "detail": f"HTTP {r.status_code}"}
        except requests.RequestException as exc:
            return {"ok": False, "detail": str(exc)}

    if prov == "gemini":
        envs = providers.get("gemini", {}).get("api_key_envs", ["GEMINI_API_KEY"])
        key = next((os.environ.get(e, "").strip() for e in envs if os.environ.get(e, "").strip() and not os.environ.get(e, "").strip().endswith("...")), "")
        if not key:
            return {"ok": False, "detail": "Aucune clé Gemini configurée"}
        try:
            r = requests.post(
                "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent",
                params={"key": key},
                json={"contents": [{"role": "user", "parts": [{"text": "ping"}]}]},
                timeout=8,
            )
            return {"ok": r.status_code == 200, "detail": f"HTTP {r.status_code}"}
        except requests.RequestException as exc:
            return {"ok": False, "detail": str(exc)}

    return {"ok": False, "detail": f"Fournisseur inconnu : {prov}"}
