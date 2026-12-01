"""Liveness and dependency readiness checks."""

from fastapi import APIRouter
from sqlalchemy import select

from ..models import User
from ..schemas.contracts import HealthResponse
from .dependencies import DBSession

router = APIRouter(tags=["health"])


@router.get("/health")
@router.get("/health/live")
def live() -> HealthResponse:
    return HealthResponse()


@router.get("/health/ready")
def ready(session: DBSession) -> HealthResponse:
    session.execute(select(User.password_hash).limit(0))
    return HealthResponse()
