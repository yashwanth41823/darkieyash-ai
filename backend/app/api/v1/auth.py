import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.database.session import get_db
from backend.app.database.tenant import set_tenant
from backend.app.models import Organization, User
from backend.app.schemas.auth import RegisterRequest, RegisterResponse
from backend.app.security.passwords import hash_password

ORGANIZATION_ADMIN_ROLE_ID = 2

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=RegisterResponse, status_code=201)
def register(data: RegisterRequest, db: Annotated[Session, Depends(get_db)]):
    organization = Organization(id=uuid.uuid4(), name=data.organization_name)
    user = User(
        id=uuid.uuid4(),
        organization=organization,
        role_id=ORGANIZATION_ADMIN_ROLE_ID,
        email=data.email.lower(),
        password_hash=hash_password(data.password.get_secret_value()),
    )
    response = RegisterResponse(
        user_id=user.id,
        organization_id=organization.id,
        email=user.email,
        role="organization_admin",
    )

    set_tenant(db, organization.id)
    db.add(user)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Registration failed: organization name or email is unavailable",
        )

    return response