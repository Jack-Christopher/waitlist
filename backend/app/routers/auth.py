from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.config import Settings
from app.deps import get_current_host, get_db, get_settings_dep
from app.models import HostUser
from app.schemas import HostMeOut, LoginIn, TokenOut
from app.security import create_access_token
from app.services.auth import authenticate_host
from app.services.login_throttle import LoginThrottledError, assert_login_allowed, record_failed_login

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.post("/login", response_model=TokenOut)
def login(
    body: LoginIn,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
) -> TokenOut:
    join_ip = request.client.host if request.client else None
    try:
        assert_login_allowed(
            db,
            join_ip,
            settings.login_max_attempts,
            settings.login_window_minutes,
        )
    except LoginThrottledError as exc:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="too_many_login_attempts") from exc

    host = authenticate_host(db, body.email, body.password)
    if host is None:
        record_failed_login(db, join_ip, body.email)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid_credentials")
    token = create_access_token(settings, host.id, host.restaurant_id)
    return TokenOut(access_token=token)


@router.get("/me", response_model=HostMeOut)
def me(host: HostUser = Depends(get_current_host)) -> HostMeOut:
    return HostMeOut(
        id=host.id,
        email=host.email,
        restaurant_id=host.restaurant_id,
        restaurant_slug=host.restaurant.slug,
        restaurant_name=host.restaurant.name,
    )
