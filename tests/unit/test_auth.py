"""Unit tests for authentication and RBAC."""

import pytest

from app.core.exceptions import AuthenticationError, AuthorizationError
from app.services.security.auth import AuthService, Permission, ROLE_PERMISSIONS
from app.models.domain import UserRole


class TestAuthService:
    def test_authenticate_valid_admin(self, auth_service: AuthService):
        user = auth_service.authenticate_user("admin", "admin123")
        assert user is not None
        assert user.role == UserRole.ADMIN

    def test_authenticate_invalid_password(self, auth_service: AuthService):
        user = auth_service.authenticate_user("admin", "wrong")
        assert user is None

    def test_authenticate_unknown_user(self, auth_service: AuthService):
        user = auth_service.authenticate_user("unknown", "pass")
        assert user is None

    def test_create_access_token(self, auth_service: AuthService):
        from app.services.security.auth import _USERS

        token, expires = auth_service.create_access_token(_USERS["admin"])
        assert isinstance(token, str)
        assert expires == 3600

    def test_decode_valid_token(self, auth_service: AuthService, admin_token: str):
        payload = auth_service.decode_token(admin_token)
        assert payload.sub == "admin"
        assert payload.role == UserRole.ADMIN

    def test_decode_invalid_token(self, auth_service: AuthService):
        with pytest.raises(AuthenticationError):
            auth_service.decode_token("invalid.token.here")

    def test_admin_has_upload_permission(self, auth_service: AuthService):
        assert auth_service.has_permission(UserRole.ADMIN, Permission.UPLOAD)

    def test_admin_has_delete_permission(self, auth_service: AuthService):
        assert auth_service.has_permission(UserRole.ADMIN, Permission.DELETE)

    def test_analyst_has_query_permission(self, auth_service: AuthService):
        assert auth_service.has_permission(UserRole.ANALYST, Permission.QUERY)

    def test_analyst_lacks_delete_permission(self, auth_service: AuthService):
        assert not auth_service.has_permission(UserRole.ANALYST, Permission.DELETE)

    def test_viewer_has_read_permission(self, auth_service: AuthService):
        assert auth_service.has_permission(UserRole.VIEWER, Permission.READ)

    def test_viewer_lacks_upload_permission(self, auth_service: AuthService):
        assert not auth_service.has_permission(UserRole.VIEWER, Permission.UPLOAD)

    def test_role_permissions_admin(self):
        perms = ROLE_PERMISSIONS[UserRole.ADMIN]
        assert Permission.UPLOAD in perms
        assert Permission.MANAGE_USERS in perms

    def test_role_permissions_viewer(self):
        perms = ROLE_PERMISSIONS[UserRole.VIEWER]
        assert Permission.READ in perms
        assert Permission.DELETE not in perms
