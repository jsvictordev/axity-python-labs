"""Account registration and bearer token issuance."""

from typing import Annotated

from fastapi import APIRouter, Form, Response

from ...schemas.contracts import TokenResponse, UserRegister, UserResponse
from ..dependencies import Auth

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", status_code=201)
def register(data: UserRegister, auth: Auth) -> UserResponse:
    return UserResponse.model_validate(
        auth.register(
            data.email,
            data.first_name,
            data.last_name,
            data.password.get_secret_value(),
        )
    )


@router.post("/login")
def login(
    auth: Auth,
    response: Response,
    username: Annotated[
        str, Form(min_length=1, max_length=254, description="Account email")
    ],
    password: Annotated[str, Form(min_length=1, max_length=128)],
) -> TokenResponse:
    token = auth.login(username, password)
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    return TokenResponse(access_token=token)
