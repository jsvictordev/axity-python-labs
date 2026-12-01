"""Signed, expiring access tokens scoped to the OMS API."""

from datetime import timedelta
from uuid import UUID

import jwt

from ..api_settings import APISettings
from ..database import utc_now
from ..exceptions import AuthenticationError


def issue_token(subject: UUID, settings: APISettings) -> str:
    now = utc_now()
    return jwt.encode(
        {
            "sub": str(subject),
            "iat": now,
            "exp": now + timedelta(minutes=settings.jwt_access_token_expire_minutes),
            "iss": settings.jwt_issuer,
            "aud": settings.jwt_audience,
        },
        settings.signing_key(),
        algorithm=settings.jwt_algorithm,
    )


def token_subject(token: str, settings: APISettings) -> UUID:
    try:
        claims = jwt.decode(
            token,
            settings.signing_key(),
            algorithms=[settings.jwt_algorithm],
            issuer=settings.jwt_issuer,
            audience=settings.jwt_audience,
            options={"require": ["sub", "iat", "exp", "iss", "aud"]},
        )
        return UUID(claims["sub"])
    except (jwt.InvalidTokenError, ValueError) as error:
        raise AuthenticationError("Invalid access token.") from error
