"""
Utilitaires de sécurité : protection SSRF configurable, validation de fichiers et gestion .env.
"""
import ipaddress
import os
import socket
from pathlib import Path
from typing import Dict
from urllib.parse import urlparse

ROOT_DIR = Path(__file__).resolve().parents[1]
ENV_PATH = ROOT_DIR / ".env"
CONFIG_PATH = ROOT_DIR / "config" / "config.json"
MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 Mo


def validate_target_url(url: str) -> None:
    """Valide le schéma HTTP(S) et bloque les métadonnées cloud / adresses privées si configuré."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("URL invalide : seul http:// ou https:// est autorisé.")

    host = parsed.hostname.lower()
    # Toujours bloquer l'IP de métadonnées cloud (169.254.169.254)
    if host == "169.254.169.254":
        raise ValueError("Accès refusé vers l'adresse de métadonnées.")

    allow_local = os.environ.get("ALLOW_LOCAL_TARGETS", "true").lower() == "true"
    if allow_local:
        return

    try:
        ip = ipaddress.ip_address(socket.gethostbyname(host))
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            raise ValueError(f"SSRF bloqué : adresse privée/locale interdite ({host}).")
    except socket.gaierror as exc:
        raise ValueError(f"Hôte introuvable : {host}") from exc


def update_env_keys(updates: Dict[str, str]) -> None:
    """Met à jour des variables dans .env sans exposer les autres clés existantes."""
    lines = ENV_PATH.read_text(encoding="utf-8").splitlines() if ENV_PATH.exists() else []
    existing: Dict[str, str] = {}
    order = []
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            order.append(("raw", line))
            continue
        k, v = stripped.split("=", 1)
        k = k.strip()
        existing[k] = v.strip()
        order.append(("kv", k))

    for k, v in updates.items():
        if not v:
            continue
        os.environ[k] = v
        if k not in existing:
            order.append(("kv", k))
        existing[k] = v

    out_lines = [
        item[1] if item[0] == "raw" else f"{item[1]}={existing[item[1]]}"
        for item in order
    ]
    ENV_PATH.write_text("\n".join(out_lines) + "\n", encoding="utf-8")
