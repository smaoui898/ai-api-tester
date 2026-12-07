"""
Client Multi-LLM avec bascule automatique (fallback) :
Claude (Anthropic) -> OpenAI -> Gemini -> Ollama.
"""
import json
import os
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import requests


def load_dotenv_file(env_path: Optional[Path] = None) -> None:
    """Charge les variables d'environnement depuis un fichier .env s'il existe."""
    path = env_path or (Path(__file__).resolve().parents[2] / ".env")
    if not path.exists():
        return

    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def extract_json_object(raw_text: str) -> Dict[str, Any]:
    """Extrait un objet JSON valide depuis la réponse brute d'un LLM."""
    text = raw_text.strip()

    # Retire les blocs markdown ```json ... ``` si présents
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if fence_match:
        text = fence_match.group(1)
    else:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            text = text[start : end + 1]

    parsed = json.loads(text)
    if not isinstance(parsed, dict):
        raise ValueError("La réponse JSON du LLM n'est pas un objet.")
    return parsed


class MultiLLMClient:
    """Orchestre les appels LLM avec chaîne de fallback automatique."""

    def __init__(self, llm_config: Dict[str, Any]):
        load_dotenv_file()
        self.config = llm_config
        self.provider_order: List[str] = llm_config.get(
            "provider_order", ["claude", "openai", "gemini", "ollama"]
        )
        self.temperature: float = float(llm_config.get("temperature", 0.2))
        self.timeout: int = int(llm_config.get("timeout_seconds", 45))
        self.providers_cfg: Dict[str, Any] = llm_config.get("providers", {})
        self.routing_cfg: Dict[str, Dict[str, List[str]]] = llm_config.get("routing", {})

    def _ordered_models(self, provider: str, task_profile: str) -> List[str]:
        """Retourne les modèles du fournisseur triés selon le profil de tâche, puis le fallback."""
        all_models = list(self.providers_cfg.get(provider, {}).get("models", []))
        preferred = list(self.routing_cfg.get(task_profile, {}).get(provider, []))
        seen = set()
        ordered: List[str] = []
        for m in preferred + all_models:
            if m not in seen:
                seen.add(m)
                ordered.append(m)
        return ordered

    def generate_json(
        self, system_prompt: str, user_prompt: str, task_profile: str = "standard"
    ) -> Tuple[Dict[str, Any], str, str]:
        """
        Tente chaque fournisseur dans l'ordre configuré jusqu'à obtenir un JSON valide.
        Priorise les modèles adaptés à `task_profile` (fast, standard, reasoning).
        Retourne (json_dict, provider_name, model_name).
        """
        errors: List[str] = []

        for provider in self.provider_order:
            p_cfg = self.providers_cfg.get(provider, {})
            models = self._ordered_models(provider, task_profile)
            if not models:
                continue

            # Récupère les clés API disponibles (supporte api_key_envs ou api_key_env)
            if provider != "ollama":
                env_vars = p_cfg.get("api_key_envs") or (
                    [p_cfg["api_key_env"]] if p_cfg.get("api_key_env") else []
                )
                keys = [
                    (ev, os.environ.get(ev, "").strip())
                    for ev in env_vars
                    if os.environ.get(ev, "").strip() and not os.environ.get(ev, "").strip().endswith("...")
                ]
                if not keys:
                    errors.append(f"{provider}: aucune clé valide dans {env_vars}")
                    continue
            else:
                keys = [("local", "")]

            for env_name, api_key in keys:
                for model in models:
                    for attempt in range(3):
                        try:
                            raw = self._dispatch(provider, model, api_key, p_cfg, system_prompt, user_prompt)
                            return extract_json_object(raw), provider, model
                        except requests.HTTPError as exc:
                            status = exc.response.status_code
                            # Limite de débit ou surcharge : on attend puis on réessaie
                            if status in (429, 503, 529) and attempt < 2:
                                time.sleep(5 * (attempt + 1))
                                continue
                            errors.append(f"{provider}({env_name})/{model}: HTTP {status} {exc.response.text[:300]}")
                        except Exception as exc:
                            errors.append(f"{provider}({env_name})/{model}: {exc}")
                        break

        raise RuntimeError(
            "Tous les fournisseurs LLM ont échoué :\n  - " + "\n  - ".join(errors)
        )

    def _dispatch(
        self,
        provider: str,
        model: str,
        api_key: str,
        p_cfg: Dict[str, Any],
        system_prompt: str,
        user_prompt: str,
    ) -> str:
        if provider == "claude":
            return self._call_claude(model, api_key, system_prompt, user_prompt)
        if provider == "openai":
            return self._call_openai(model, api_key, system_prompt, user_prompt)
        if provider == "gemini":
            return self._call_gemini(model, api_key, system_prompt, user_prompt)
        if provider == "openrouter":
            return self._call_openrouter(model, api_key, system_prompt, user_prompt)
        if provider == "ollama":
            base_url = p_cfg.get("base_url", "http://localhost:11434")
            return self._call_ollama(model, base_url, system_prompt, user_prompt)
        raise ValueError(f"Fournisseur LLM inconnu : {provider}")

    def _call_claude(self, model: str, api_key: str, system_prompt: str, user_prompt: str) -> str:
        resp = requests.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": model,
                "max_tokens": 8192,
                "temperature": self.temperature,
                "system": system_prompt,
                "messages": [{"role": "user", "content": user_prompt}],
            },
            timeout=self.timeout,
        )
        resp.raise_for_status()
        data = resp.json()
        # La réponse peut contenir plusieurs blocs : on ne garde que le texte
        return "".join(b.get("text", "") for b in data["content"] if b.get("type") == "text")

    def _call_openai(self, model: str, api_key: str, system_prompt: str, user_prompt: str) -> str:
        resp = requests.post(
            "https://api.openai.com/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": model,
                "temperature": self.temperature,
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            },
            timeout=self.timeout,
        )
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"]

    def _call_gemini(self, model: str, api_key: str, system_prompt: str, user_prompt: str) -> str:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        resp = requests.post(
            url,
            # Clé en en-tête : dans l'URL, elle apparaîtrait dans les messages d'erreur
            headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
            json={
                "systemInstruction": {"parts": [{"text": system_prompt}]},
                "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                "generationConfig": {
                    "temperature": self.temperature,
                    "responseMimeType": "application/json",
                },
            },
            timeout=self.timeout,
        )
        resp.raise_for_status()
        data = resp.json()
        return data["candidates"][0]["content"]["parts"][0]["text"]

    def _call_openrouter(self, model: str, api_key: str, system_prompt: str, user_prompt: str) -> str:
        resp = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": model,
                "temperature": self.temperature,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            },
            timeout=self.timeout,
        )
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"]

    def _call_ollama(self, model: str, base_url: str, system_prompt: str, user_prompt: str) -> str:
        url = f"{base_url.rstrip('/')}/api/chat"
        resp = requests.post(
            url,
            json={
                "model": model,
                "stream": False,
                "format": "json",
                "options": {"temperature": self.temperature},
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            },
            timeout=self.timeout,
        )
        resp.raise_for_status()
        data = resp.json()
        return data["message"]["content"]
