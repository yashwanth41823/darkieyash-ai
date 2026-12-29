import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.database.session import get_db
from backend.app.models import AuditLog, Department, User
from backend.app.schemas.organization import (
    AuditLogResponse,
    DepartmentCreate,
    DepartmentResponse,
    UserCreate,
    UserResponse,
)
from backend.app.security.audit import record
from backend.app.security.dependencies import get_current_user
from backend.app.security.passwords import hash_password
from backend.app.security.roles import ROLE_IDS, require_role

router = APIRouter(tags=["organization"])

require_admin = require_role("organization_admin")


@router.post("/departments", response_model=DepartmentResponse, status_code=201)
def create_department(
    data: DepartmentCreate,
    admin: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
):
    response = DepartmentResponse(id=uuid.uuid4(), name=data.name)
    db.add(
        Department(
            id=response.id,
            organization_id=admin.organization_id,
            name=data.name,
        )
    )

    try:
        record(db, admin.organization_id, admin.id, "department_created", response.id)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Department already exists")

    return response


@router.get("/departments", response_model=list[DepartmentResponse])
def list_departments(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    query = (
        select(Department)
        .where(Department.organization_id == user.organization_id)
        .order_by(Department.name)
    )
    return [DepartmentResponse(id=d.id, name=d.name) for d in db.scalars(query)]


@router.post("/users", response_model=UserResponse, status_code=201)
def create_user(
    data: UserCreate,
    admin: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
):
    if data.department_id is not None:
        # RLS hides other organizations' departments, so this finds only our own.
        if db.get(Department, data.department_id) is None:
            raise HTTPException(status_code=404, detail="Department not found")

    response = UserResponse(
        id=uuid.uuid4(),
        email=data.email.lower(),
        role=data.role,
        department_id=data.department_id,
    )
    db.add(
        User(
            id=response.id,
            organization_id=admin.organization_id,
            department_id=data.department_id,
            role_id=ROLE_IDS[data.role],
            email=response.email,
            password_hash=hash_password(data.password.get_secret_value()),
        )
    )

    try:
        record(db, admin.organization_id, admin.id, "user_created", response.id)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Email is unavailable")

    return response


@router.get("/audit-logs", response_model=list[AuditLogResponse])
def list_audit_logs(
    admin: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
):
    query = (
        select(AuditLog)
        .where(AuditLog.organization_id == admin.organization_id)
        .order_by(AuditLog.created_at.desc())
        .limit(100)
    )
    return db.scalars(query).all()