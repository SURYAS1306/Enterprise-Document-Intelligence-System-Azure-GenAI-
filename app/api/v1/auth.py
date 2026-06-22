"""Authentication API routes."""

from fastapi import APIRouter, Depends, HTTPException, status

from app.models.schemas import TokenRequest, TokenResponse
from app.services.security.auth import AuthService, get_auth_service

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/token", response_model=TokenResponse)
async def login(
    request: TokenRequest,
    auth: AuthService = Depends(get_auth_service),
) -> TokenResponse:
    user = auth.authenticate_user(request.username, request.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )
    token, expires_in = auth.create_access_token(user)
    return TokenResponse(
        access_token=token,
        expires_in=expires_in,
        role=user.role,
    )
