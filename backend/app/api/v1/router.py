from fastapi import APIRouter

from backend.app.api.v1 import auth, document_delete, documents, health, organization

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(organization.router)
api_router.include_router(documents.router)
api_router.include_router(document_delete.router)