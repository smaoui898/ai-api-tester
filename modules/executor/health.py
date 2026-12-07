"""
Vérification de disponibilité (Health Check) de l'API cible avant exécution des tests.
"""
from typing import List, Optional, Tuple
import requests


def check_api_health(
    base_url: str,
    health_endpoint: Optional[str] = None,
    openapi_url: Optional[str] = None,
    timeout: int = 5,
) -> Tuple[bool, str, str]:
    """
    Retourne (is_ok, url_testee, message).
    - health_endpoint configuré : il fait foi (un 5xx = API non prête).
    - sinon : premier candidat qui répond avec un code < 500 (le contrat, /actuator/health, /health, la racine).
    """
    base = base_url.rstrip("/")

    if health_endpoint:
        url = health_endpoint if health_endpoint.startswith("http") else f"{base}/{health_endpoint.lstrip('/')}"
        try:
            resp = requests.get(url, timeout=timeout)
        except requests.RequestException as exc:
            return False, url, f"API inaccessible : {url} -> {exc}"
        ok = resp.status_code < 500
        return ok, url, f"HTTP {resp.status_code}" if ok else f"API non prête : HTTP {resp.status_code} sur {url}"

    candidates: List[str] = []
    if openapi_url and openapi_url.startswith("http"):
        candidates.append(openapi_url)
    candidates.extend([f"{base}/actuator/health", f"{base}/health", base])
    urls = list(dict.fromkeys(candidates))  # sans doublon, ordre conservé

    last_error = ""
    for url in urls:
        try:
            resp = requests.get(url, timeout=timeout)
            if resp.status_code < 500:
                return True, url, f"API accessible (HTTP {resp.status_code})"
            last_error = f"HTTP {resp.status_code} sur {url}"
        except requests.RequestException as exc:
            last_error = f"{url} -> {exc}"
    return False, urls[0], f"API inaccessible : {last_error}"
