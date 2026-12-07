"""
Module d'analyse et de parsing de spécifications OpenAPI (JSON ou YAML).
Extrait les endpoints, paramètres, schémas de requêtes, contraintes et réponses.
"""
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Union
import requests
import yaml

from .models import (
    APISpecification,
    EndpointInfo,
    ParameterInfo,
    RequestBodyInfo,
    ResponseInfo,
)


class OpenAPIParser:
    """Analyseur de contrat OpenAPI 3.x."""

    def __init__(self, source: Union[str, Path, Dict[str, Any]]):
        """
        Initialise le parser avec une URL, un chemin de fichier ou un dictionnaire brut.
        """
        self.source = source
        self.raw_spec: Dict[str, Any] = {}
        self.spec: Optional[APISpecification] = None

    def load(self) -> Dict[str, Any]:
        """Charge la spécification depuis une URL ou un fichier local."""
        if isinstance(self.source, dict):
            self.raw_spec = self.source
            return self._check_spec()

        source_str = str(self.source).strip()

        # Cas 1 : URL HTTP / HTTPS
        if source_str.startswith("http://") or source_str.startswith("https://"):
            response = requests.get(source_str, timeout=10)
            response.raise_for_status()
            try:
                self.raw_spec = response.json()
            except ValueError:
                self.raw_spec = yaml.safe_load(response.text)
            return self._check_spec()

        # Cas 2 : Fichier local
        path = Path(source_str)
        if not path.exists():
            raise FileNotFoundError(f"Spécification OpenAPI introuvable : {path}")

        content = path.read_text(encoding="utf-8")
        if path.suffix.lower() in [".yaml", ".yml"]:
            self.raw_spec = yaml.safe_load(content)
        else:
            self.raw_spec = json.loads(content)

        return self._check_spec()

    def _check_spec(self) -> Dict[str, Any]:
        """Vérifie qu'il s'agit bien d'une spécification OpenAPI 3.x."""
        spec = self.raw_spec
        if (
            not isinstance(spec, dict)
            or not str(spec.get("openapi", "")).startswith("3.")
            or not isinstance(spec.get("paths"), dict)
        ):
            raise ValueError("Document invalide : spécification OpenAPI 3.x attendue.")
        return spec

    def resolve_ref(self, ref: str, root: Dict[str, Any], visited: Optional[set] = None) -> Dict[str, Any]:
        """
        Résout récursivement un pointeur JSON interne ($ref),
        par exemple : #/components/schemas/LoginRequestDto.
        """
        if visited is None:
            visited = set()

        if ref in visited:
            return {"type": "object", "description": f"Circular reference to {ref}"}
        visited.add(ref)

        if not ref.startswith("#/"):
            return {"type": "string", "description": f"External ref unsupported: {ref}"}

        # Décodage JSON Pointer (~1 -> /, ~0 -> ~)
        parts = [p.replace("~1", "/").replace("~0", "~") for p in ref[2:].split("/")]
        current: Any = root
        for part in parts:
            if isinstance(current, dict) and part in current:
                current = current[part]
            else:
                return {}

        if isinstance(current, dict) and "$ref" in current:
            return self.resolve_ref(current["$ref"], root, visited)

        return current if isinstance(current, dict) else {}

    def _resolve_schema(
        self, schema: Dict[str, Any], root: Dict[str, Any], seen: frozenset = frozenset()
    ) -> Dict[str, Any]:
        """
        Résout un schéma en profondeur, sans modifier la spécification d'origine.
        `seen` contient les $ref de la branche courante (détection des cycles).
        """
        if not isinstance(schema, dict):
            return {}

        if "$ref" in schema:
            ref = schema["$ref"]
            if ref in seen:
                return {"type": "object", "description": f"Circular reference to {ref}"}
            seen = seen | {ref}
            siblings = {k: v for k, v in schema.items() if k != "$ref"}
            schema = {**self.resolve_ref(ref, root), **siblings}

        result = dict(schema)  # copie : raw_spec reste intact

        if isinstance(result.get("properties"), dict):
            result["properties"] = {
                name: self._resolve_schema(val, root, seen) if isinstance(val, dict) else val
                for name, val in result["properties"].items()
            }

        for key in ("items", "additionalProperties", "not"):
            if isinstance(result.get(key), dict):
                result[key] = self._resolve_schema(result[key], root, seen)

        for key in ("allOf", "oneOf", "anyOf"):
            if isinstance(result.get(key), list):
                result[key] = [self._resolve_schema(s, root, seen) for s in result[key]]

        # allOf (héritage) : on fusionne les propriétés et les champs requis
        if "allOf" in result:
            props = dict(result.get("properties", {}))
            required = list(result.get("required", []))
            for part in result.pop("allOf"):
                props.update(part.get("properties", {}))
                required += [r for r in part.get("required", []) if r not in required]
                for k, v in part.items():
                    if k not in ("properties", "required"):
                        result.setdefault(k, v)
            result["properties"] = props
            if required:
                result["required"] = required

        return result

    def parse(self) -> APISpecification:
        """Parse la spécification brute et retourne une instance de APISpecification."""
        if not self.raw_spec:
            self.load()

        info = self.raw_spec.get("info", {})
        title = info.get("title", "API REST")
        version = info.get("version", "1.0.0")

        # Base URL depuis les servers OpenAPI
        servers = self.raw_spec.get("servers", [])
        base_url = servers[0].get("url") if servers else None

        components = self.raw_spec.get("components", {})
        components_schemas = components.get("schemas", {})
        security_schemes = components.get("securitySchemes", {})
        global_security = self.raw_spec.get("security", [])

        endpoints: List[EndpointInfo] = []
        paths: Dict[str, Any] = self.raw_spec.get("paths", {})

        for path_str, path_item in paths.items():
            if not isinstance(path_item, dict):
                continue

            common_params = path_item.get("parameters", [])

            for method in ["get", "post", "put", "delete", "patch"]:
                if method not in path_item:
                    continue

                op = path_item[method]
                if not isinstance(op, dict):
                    continue

                endpoint_id = op.get("operationId", f"{method.upper()} {path_str}")
                summary = op.get("summary")
                description = op.get("description")
                tags = op.get("tags", [])

                # Sécurité
                op_security = op.get("security", global_security)
                # [] = public ; {} dans la liste = authentification facultative
                is_auth = bool(op_security) and all(op_security)

                # Paramètres (Path, Query, Header)
                parameters: List[ParameterInfo] = []
                all_params = common_params + op.get("parameters", [])

                # Un paramètre d'opération remplace le paramètre commun de même (nom, emplacement)
                merged: Dict[tuple, Dict[str, Any]] = {}
                for p in all_params:
                    if "$ref" in p:
                        p = self.resolve_ref(p["$ref"], self.raw_spec)
                    merged[(p.get("name"), p.get("in"))] = p

                for p in merged.values():

                    p_name = p.get("name", "")
                    p_in = p.get("in", "query")
                    p_req = p.get("required", False)
                    p_schema = self._resolve_schema(p.get("schema", {}), self.raw_spec)

                    parameters.append(
                        ParameterInfo(
                            name=p_name,
                            location=p_in,
                            required=p_req,
                            param_type=p_schema.get("type", "string"),
                            format=p_schema.get("format"),
                            description=p.get("description"),
                            default=p_schema.get("default"),
                            example=p.get("example") or p_schema.get("example"),
                            schema_details=p_schema,
                        )
                    )

                # Request Body
                request_body_info = None
                rb = op.get("requestBody")
                if rb:
                    if "$ref" in rb:
                        rb = self.resolve_ref(rb["$ref"], self.raw_spec)

                    rb_req = rb.get("required", False)
                    content = rb.get("content", {})
                    content_type = "application/json" if "application/json" in content else next(iter(content), "application/json")
                    media = content.get(content_type, {})
                    schema = self._resolve_schema(media.get("schema", {}), self.raw_spec)

                    required_fields = schema.get("required", [])
                    properties = schema.get("properties", {})

                    request_body_info = RequestBodyInfo(
                        required=rb_req,
                        content_type=content_type,
                        schema_details=schema,
                        required_fields=required_fields,
                        properties=properties,
                        example=media.get("example") or schema.get("example"),
                    )

                # Responses
                responses: Dict[str, ResponseInfo] = {}
                expected_statuses: List[int] = []

                for status_code_str, resp_item in op.get("responses", {}).items():
                    if "$ref" in resp_item:
                        resp_item = self.resolve_ref(resp_item["$ref"], self.raw_spec)

                    desc = resp_item.get("description")
                    resp_content = resp_item.get("content", {})
                    resp_ct = next(iter(resp_content), None)
                    resp_schema = {}

                    if resp_ct and resp_ct in resp_content:
                        resp_schema = self._resolve_schema(
                            resp_content[resp_ct].get("schema", {}), self.raw_spec
                        )

                    responses[str(status_code_str)] = ResponseInfo(
                        status_code=str(status_code_str),
                        description=desc,
                        content_type=resp_ct,
                        schema_details=resp_schema,
                    )

                    try:
                        expected_statuses.append(int(status_code_str))
                    except ValueError:
                        pass

                endpoints.append(
                    EndpointInfo(
                        endpoint_id=endpoint_id,
                        path=path_str,
                        method=method.upper(),
                        summary=summary,
                        description=description,
                        tags=tags,
                        security=op_security,
                        is_authenticated=is_auth,
                        parameters=parameters,
                        request_body=request_body_info,
                        responses=responses,
                        expected_statuses=expected_statuses,
                    )
                )

        self.spec = APISpecification(
            title=title,
            version=version,
            base_url=base_url,
            endpoints=endpoints,
            components_schemas=components_schemas,
            security_schemes=security_schemes,
        )

        return self.spec
