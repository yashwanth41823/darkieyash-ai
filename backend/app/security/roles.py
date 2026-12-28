from typing import Annotated

from fastapi import Depends, HTTPException

from backend.app.models import User
from backend.app.security.dependencies import get_current_user

ROLE_IDS = {
    "super_admin": 1,
    "organization_admin": 2,
    "department_manager": 3,
    "employee": 4,
}


def require_role(*allowed: str):
    """Builds a dependency that lets only the listed roles through."""

    def check_role(user: Annotated[User, Depends(get_current_user)]) -> User:
        # The role is read from the database, never from the request or token.
        if user.role.name not in allowed:
            raise HTTPException(status_code=403, detail="Not allowed")
        return user

    return check_role