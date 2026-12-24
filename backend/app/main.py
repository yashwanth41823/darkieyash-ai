from fastapi import FastAPI

from backend.app.core.config import settings

is_production = settings.app_env == "production"

app = FastAPI(
    title=f"{settings.app_name} API",
    description="Secure Enterprise AI Knowledge Platform",
    version="0.1.0",
    docs_url=None if is_production else "/docs",
    redoc_url=None if is_production else "/redoc",
    openapi_url=None if is_production else "/openapi.json",
)


@app.get("/health")
def health_check():
    return {"status": "healthy", "application": settings.app_name}