"""
Point d'entrée FastAPI pour API Test Intelligence.
Expose les modules existants (analyzer, ai_engine, generator, executor, validator) + quality.
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .database import Base, engine
from .routers import executions, reports, scenarios, settings, specs, suites

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="API Test Intelligence",
    version="1.0.0",
    description="Plateforme intelligente de génération et d'exécution de tests API depuis OpenAPI/Swagger.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(specs.router, prefix="/api/v1")
app.include_router(scenarios.router, prefix="/api/v1")
app.include_router(suites.router, prefix="/api/v1")
app.include_router(executions.router, prefix="/api/v1")
app.include_router(reports.router, prefix="/api/v1")
app.include_router(settings.router, prefix="/api/v1")
