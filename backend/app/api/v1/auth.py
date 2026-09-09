from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer

from app.schemas.auth import LoginRequest, LoginResponse, UserResponse
from app.services.auth import (
    authenticate,
    create_access_token,
    get_current_user,
    oauth2_scheme,
    revoke_token,
    user_response,
)
from app.services.audit import audit_repository


router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=LoginResponse)
async def login(request: LoginRequest) -> LoginResponse:
    user = authenticate(request.username, request.password)
    if not user:
        audit_repository.record_event("AUTH", "USER_LOGIN_FAILED", "auth", "FAILED", f"Failed login attempt for username: {request.username}")
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid username or password.", headers={"WWW-Authenticate": "Bearer"})
    try:
        token, expires_in = create_access_token(user)
    except RuntimeError:
        raise HTTPException(status_code=503, detail="Authentication is not configured.") from None

    audit_repository.record_event("AUTH", "USER_LOGIN_SUCCESS", "auth", "SUCCESS", f"User {user.username} logged in successfully.", actor_id=user.user_id, actor_role=user.role)
    return LoginResponse(access_token=token, token_type="bearer", expires_in=expires_in, user=user_response(user))


@router.post("/logout")
async def logout(
    token: str = Depends(oauth2_scheme),
    user=Depends(get_current_user),
) -> dict[str, str]:
    revoke_token(token)
    audit_repository.record_event("AUTH", "USER_LOGOUT", "auth", "SUCCESS", f"User {user.username} logged out.", actor_id=user.user_id, actor_role=user.role)
    return {"detail": "Successfully logged out."}


@router.get("/me", response_model=UserResponse)
async def current_user(user=Depends(get_current_user)) -> UserResponse:
    return user_response(user)