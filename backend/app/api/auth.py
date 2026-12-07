from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.schemas import LoginIn, MeOut, SignupIn, TokenOut
from app.core.security import create_access_token, hash_password, verify_password
from app.db.models import Tenant, User
from app.db.session import get_db
from app.deps import CurrentUser, get_current_user

router = APIRouter()


@router.post("/signup", response_model=TokenOut, status_code=status.HTTP_201_CREATED)
def signup(body: SignupIn, db: Session = Depends(get_db)) -> TokenOut:
    """Create a restaurant (tenant) and its owner account."""
    tenant = Tenant(name=body.restaurant_name, slug=body.slug)
    try:
        db.add(tenant)
        db.flush()
        user = User(
            tenant_id=tenant.id,
            email=body.email.lower(),
            password_hash=hash_password(body.password),
            role="owner",
        )
        db.add(user)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Slug or email already in use") from None
    return TokenOut(access_token=create_access_token(user.id, tenant.id, user.role))


@router.post("/login", response_model=TokenOut)
def login(body: LoginIn, db: Session = Depends(get_db)) -> TokenOut:
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong email or password")
    return TokenOut(access_token=create_access_token(user.id, user.tenant_id, user.role))


@router.get("/me", response_model=MeOut)
def me(user: CurrentUser = Depends(get_current_user)) -> MeOut:
    return MeOut(user_id=user.id, tenant_id=user.tenant_id, email=user.email, role=user.role)
