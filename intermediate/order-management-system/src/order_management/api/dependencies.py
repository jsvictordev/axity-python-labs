"""Resolve request inputs and construct services with operation-scoped sessions."""

from collections.abc import Iterator
from typing import Annotated, cast

from fastapi import Depends, Request
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from ..api_settings import APISettings
from ..auth_service import AuthService
from ..database import SessionFactory, read_session
from ..exceptions import AuthenticationError, InactiveUserError, UserNotFoundError
from ..models import User
from ..security.jwt import token_subject
from ..services import OrderService, UserService

# Relative URL supports a configured prefix and ASGI deployments under a root path.
bearer = OAuth2PasswordBearer(tokenUrl="auth/login", auto_error=False)


def get_settings(request: Request) -> APISettings:
    return cast(APISettings, request.app.state.settings)


def get_session_factory(request: Request) -> SessionFactory:
    return cast(SessionFactory, request.app.state.session_factory)


SettingsDependency = Annotated[APISettings, Depends(get_settings)]
FactoryDependency = Annotated[SessionFactory, Depends(get_session_factory)]


def get_db_session(factory: FactoryDependency) -> Iterator[Session]:
    with read_session(factory) as session:
        yield session


def get_user_service(factory: FactoryDependency) -> UserService:
    return UserService(factory)


def get_order_service(factory: FactoryDependency) -> OrderService:
    return OrderService(factory)


Users = Annotated[UserService, Depends(get_user_service)]
Orders = Annotated[OrderService, Depends(get_order_service)]


def get_auth_service(
    request: Request, users: Users, settings: SettingsDependency
) -> AuthService:
    return AuthService(users, settings, cast(str, request.app.state.dummy_hash))


def get_current_user(
    token: Annotated[str | None, Depends(bearer)],
    settings: SettingsDependency,
    users: Users,
) -> User:
    if not token:
        raise AuthenticationError("Bearer authentication is required.")
    identifier = token_subject(token, settings)
    try:
        return users.get(identifier)
    except UserNotFoundError as error:
        raise AuthenticationError("Invalid access token.") from error


def get_active_user(user: Annotated[User, Depends(get_current_user)]) -> User:
    if not user.is_active:
        raise InactiveUserError("User account is inactive.")
    return user


Auth = Annotated[AuthService, Depends(get_auth_service)]
ActiveUser = Annotated[User, Depends(get_active_user)]
DBSession = Annotated[Session, Depends(get_db_session, scope="function")]
