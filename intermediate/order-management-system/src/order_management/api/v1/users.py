"""Read and edit the authenticated user's profile."""

from fastapi import APIRouter

from ...schemas.contracts import UserResponse, UserUpdate
from ..dependencies import ActiveUser, Users

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me")
def profile(user: ActiveUser) -> UserResponse:
    return UserResponse.model_validate(user)


@router.patch("/me")
def update_profile(data: UserUpdate, user: ActiveUser, users: Users) -> UserResponse:
    return UserResponse.model_validate(
        users.update(
            user.id,
            email=data.email,
            first_name=data.first_name,
            last_name=data.last_name,
        )
    )
