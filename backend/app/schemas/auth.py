import uuid
from typing import Annotated

from pydantic import BaseModel, EmailStr, Field, SecretStr, StringConstraints


class RegisterRequest(BaseModel):
    organization_name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=2, max_length=200)
    ]
    email: EmailStr
    password: SecretStr = Field(min_length=12, max_length=128)


class RegisterResponse(BaseModel):
    user_id: uuid.UUID
    organization_id: uuid.UUID
    email: str
    role: str

class LoginRequest(BaseModel):
    email: EmailStr
    password: SecretStr = Field(min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int

class CurrentUserResponse(BaseModel):
    user_id: uuid.UUID
    organization_id: uuid.UUID
    email: str
    role: str
    
class RefreshRequest(BaseModel):
    refresh_token: SecretStr = Field(min_length=1, max_length=200)