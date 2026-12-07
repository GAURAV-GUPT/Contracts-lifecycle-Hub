from collections.abc import Iterator

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from .config import Settings
from .models import Contract, Role, User
from .security import decode_access_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/token", auto_error=False)

PRIVILEGED_ROLES = {Role.LEGAL, Role.FINANCE, Role.EXECUTIVE, Role.ADMIN}


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_db(request: Request) -> Iterator[Session]:
    session = request.app.state.SessionLocal()
    try:
        yield session
    finally:
        session.close()


def get_current_user(
    token: str | None = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> User:
    unauthorized = HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated",
                                 headers={"WWW-Authenticate": "Bearer"})
    if not token:
        raise unauthorized
    user_id = decode_access_token(token, settings.jwt_secret, settings.jwt_algorithm)
    user = db.get(User, user_id) if user_id else None
    if not user or not user.is_active:
        raise unauthorized
    return user


def require_roles(*roles: Role):
    def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles and user.role != Role.ADMIN:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Insufficient role")
        return user

    return checker


def can_view(user: User, contract: Contract) -> bool:
    return user.role in PRIVILEGED_ROLES or contract.owner_id == user.id


def get_visible_contract(contract_id: int, db: Session = Depends(get_db),
                         user: User = Depends(get_current_user)) -> Contract:
    contract = db.get(Contract, contract_id)
    # 404 (not 403) for invisible contracts so IDs can't be probed.
    if not contract or not can_view(user, contract):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Contract not found")
    return contract
