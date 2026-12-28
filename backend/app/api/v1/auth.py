import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.security.dependencies import get_current_user

from backend.app.database.session import get_db
from backend.app.database.tenant import set_tenant
from backend.app.models import Organization, User
from backend.app.schemas.auth import (
    CurrentUserResponse,
    LoginRequest,
    RegisterRequest,
    RegisterResponse,
    TokenResponse,
)
from backend.app.security.passwords import hash_password, verify_password
from backend.app.security.tokens import ACCESS_TOKEN_SECONDS, create_access_token

ORGANIZATION_ADMIN_ROLE_ID = 2
# Checked when no user matches, so both failures take a similar time.
DUMMY_HASH = hash_password("dummy-password-for-timing")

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

@router.post("/login", response_model=TokenResponse)
def login(data: LoginRequest, db: Annotated[Session, Depends(get_db)]):
    account = db.execute(
        text("SELECT * FROM find_user_for_login(:email)"),
        {"email": data.email.lower()},
    ).one_or_none()

    password_ok = verify_password(
        data.password.get_secret_value(),
        account.password_hash if account else DUMMY_HASH,
    )

    if account is None or not password_ok or not account.is_active:
        raise HTTPException(status_code=401, detail="Incorrect email or password")

    return TokenResponse(
        access_token=create_access_token(account.user_id, account.organization_id),
        expires_in=ACCESS_TOKEN_SECONDS,
    )
@router.get("/me", response_model=CurrentUserResponse)
def read_current_user(user: Annotated[User, Depends(get_current_user)]):
    return CurrentUserResponse(
        user_id=user.id,
        organization_id=user.organization_id,
        email=user.email,
        role=user.role.name,
    )