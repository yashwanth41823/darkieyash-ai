import uuid
from typing import Annotated, Literal

from pydantic import BaseModel, EmailStr, Field, SecretStr, StringConstraints

Name = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=2, max_length=200)
]


class DepartmentCreate(BaseModel):
    name: Name


class DepartmentResponse(BaseModel):
    id: uuid.UUID
    name: str


class UserCreate(BaseModel):
    email: EmailStr
    password: SecretStr = Field(min_length=12, max_length=128)
    role: Literal["department_manager", "employee"]
    department_id: uuid.UUID | None = None


class UserResponse(BaseModel):
    id: uuid.UUID
    email: str
    role: str
    department_id: uuid.UUID | None