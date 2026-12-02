"""
Modèles de données Pydantic pour la représentation structurée d'une spécification OpenAPI.
"""
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class ParameterInfo(BaseModel):
    name: str
    location: str  # 'path', 'query', 'header', 'cookie'
    required: bool = False
    param_type: str = "string"
    format: Optional[str] = None
    description: Optional[str] = None
    default: Optional[Any] = None
    example: Optional[Any] = None
    schema_details: Dict[str, Any] = Field(default_factory=dict)


class RequestBodyInfo(BaseModel):
    required: bool = False
    content_type: str = "application/json"
    schema_details: Dict[str, Any] = Field(default_factory=dict)
    required_fields: List[str] = Field(default_factory=list)
    properties: Dict[str, Any] = Field(default_factory=dict)
    example: Optional[Any] = None


class ResponseInfo(BaseModel):
    status_code: str
    description: Optional[str] = None
    content_type: Optional[str] = None
    schema_details: Dict[str, Any] = Field(default_factory=dict)


class EndpointInfo(BaseModel):
    endpoint_id: str
    path: str
    method: str  # GET, POST, PUT, DELETE, PATCH
    summary: Optional[str] = None
    description: Optional[str] = None
    tags: List[str] = Field(default_factory=list)
    security: List[Dict[str, List[str]]] = Field(default_factory=list)
    is_authenticated: bool = False
    parameters: List[ParameterInfo] = Field(default_factory=list)
    request_body: Optional[RequestBodyInfo] = None
    responses: Dict[str, ResponseInfo] = Field(default_factory=dict)
    expected_statuses: List[int] = Field(default_factory=list)


class APISpecification(BaseModel):
    title: str = "API"
    version: str = "1.0.0"
    base_url: Optional[str] = None
    endpoints: List[EndpointInfo] = Field(default_factory=list)
    components_schemas: Dict[str, Any] = Field(default_factory=dict)
    security_schemes: Dict[str, Any] = Field(default_factory=dict)
