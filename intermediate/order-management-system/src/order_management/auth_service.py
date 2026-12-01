"""Register accounts and authenticate credentials."""

from .api_settings import APISettings
from .exceptions import AuthenticationError, UserNotFoundError, ValidationError
from .models import User
from .security.jwt import issue_token
from .security.passwords import hash_password, verify_password
from .services import UserService


class AuthService:
    def __init__(self, users: UserService, settings: APISettings, dummy_hash: str):
        self.users = users
        self.settings = settings
        self.dummy_hash = dummy_hash

    def register(
        self, email: str, first_name: str, last_name: str, password: str
    ) -> User:
        if not 12 <= len(password) <= 128:
            raise ValidationError("Password must contain 12 to 128 characters.")
        return self.users.create(
            email, first_name, last_name, password_hash=hash_password(password)
        )

    def login(self, email: str, password: str) -> str:
        try:
            user = self.users.get_by_email(email)
        except (UserNotFoundError, ValidationError):
            user = None
        credential = user.password_hash if user is not None else None
        valid = verify_password(password, credential or self.dummy_hash)
        if not valid or not credential or user is None or not user.is_active:
            raise AuthenticationError("Invalid email or password.")
        return issue_token(user.id, self.settings)
