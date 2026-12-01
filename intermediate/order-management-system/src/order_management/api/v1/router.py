from fastapi import APIRouter

from . import auth, orders, users

router = APIRouter()
router.include_router(auth.router)
router.include_router(users.router)
router.include_router(orders.router)
