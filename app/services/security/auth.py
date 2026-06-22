"""Security: JWT authentication, RBAC, and Azure AD integration."""

from datetime import UTC, datetime, timedelta
from enum import Flag, auto
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import bcrypt
from jose import JWTError, jwt
from pydantic import BaseModel

from app.core.config import Settings, get_settings
from app.core.exceptions import AuthenticationError, AuthorizationError
from app.models.domain import UserRole

security_scheme = HTTPBearer(auto_error=False)


def _hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def _verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode(), hashed.encode())


class Permission(Flag):
    UPLOAD = auto()
    DELETE = auto()
    MANAGE_USERS = auto()
    QUERY = auto()
    GENERATE_REPORTS = auto()
    READ = auto()


ROLE_PERMISSIONS: dict[UserRole, Permission] = {
    UserRole.ADMIN: (
        Permission.UPLOAD
        | Permission.DELETE
        | Permission.MANAGE_USERS
        | Permission.QUERY
        | Permission.GENERATE_REPORTS
        | Permission.READ
    ),
    UserRole.ANALYST: Permission.QUERY | Permission.GENERATE_REPORTS | Permission.READ,
    UserRole.VIEWER: Permission.READ | Permission.QUERY,
}


class TokenPayload(BaseModel):
    sub: str
    role: UserRole
    exp: datetime


class UserInDB(BaseModel):
    user_id: str
    username: str
    email: str
    hashed_password: str
    role: UserRole
    is_active: bool = True


# Demo user store — replace with Cosmos DB / Azure AD in production
_USERS: dict[str, UserInDB] = {
    "admin": UserInDB(
        user_id="usr-admin-001",
        username="admin",
        email="admin@enterprise.com",
        hashed_password=_hash_password("admin123"),
        role=UserRole.ADMIN,
    ),
    "analyst": UserInDB(
        user_id="usr-analyst-001",
        username="analyst",
        email="analyst@enterprise.com",
        hashed_password=_hash_password("analyst123"),
        role=UserRole.ANALYST,
    ),
    "viewer": UserInDB(
        user_id="usr-viewer-001",
        username="viewer",
        email="viewer@enterprise.com",
        hashed_password=_hash_password("viewer123"),
        role=UserRole.VIEWER,
    ),
}


class AuthService:
    """Handles authentication and authorization."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def verify_password(self, plain: str, hashed: str) -> bool:
        return _verify_password(plain, hashed)

    def authenticate_user(self, username: str, password: str) -> UserInDB | None:
        user = _USERS.get(username)
        if not user or not user.is_active:
            return None
        if not self.verify_password(password, user.hashed_password):
            return None
        return user

    def create_access_token(self, user: UserInDB) -> tuple[str, int]:
        expires_minutes = self.settings.jwt_expiration_minutes
        expire = datetime.now(UTC) + timedelta(minutes=expires_minutes)
        payload = {
            "sub": user.username,
            "role": user.role.value,
            "exp": expire,
        }
        token = jwt.encode(
            payload,
            self.settings.secret_key.get_secret_value(),
            algorithm=self.settings.jwt_algorithm,
        )
        return token, expires_minutes * 60

    def decode_token(self, token: str) -> TokenPayload:
        try:
            payload = jwt.decode(
                token,
                self.settings.secret_key.get_secret_value(),
                algorithms=[self.settings.jwt_algorithm],
            )
            return TokenPayload(
                sub=payload["sub"],
                role=UserRole(payload["role"]),
                exp=datetime.fromtimestamp(payload["exp"], tz=UTC),
            )
        except JWTError as exc:
            raise AuthenticationError("Invalid or expired token") from exc

    def has_permission(self, role: UserRole, permission: Permission) -> bool:
        return permission in ROLE_PERMISSIONS.get(role, Permission(0))


def get_auth_service(settings: Settings = Depends(get_settings)) -> AuthService:
    return AuthService(settings)


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(security_scheme)],
    auth: AuthService = Depends(get_auth_service),
) -> TokenPayload:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return auth.decode_token(credentials.credentials)


def require_permission(permission: Permission):
    """Dependency factory for RBAC permission checks."""

    async def checker(user: TokenPayload = Depends(get_current_user)) -> TokenPayload:
        auth = AuthService(get_settings())
        if not auth.has_permission(user.role, permission):
            raise AuthorizationError(
                f"Role '{user.role.value}' lacks required permission: {permission.name}"
            )
        return user

    return checker
