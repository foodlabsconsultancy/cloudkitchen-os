from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.schemas import IntegrationsIn, TenantOut
from app.db.models import Tenant
from app.db.session import get_db
from app.deps import CurrentUser, get_current_user, require_roles

router = APIRouter()


def _out(t: Tenant) -> TenantOut:
    return TenantOut(
        id=t.id,
        name=t.name,
        slug=t.slug,
        swiggy_webhook_configured=bool(t.swiggy_webhook_secret),
        zomato_webhook_configured=bool(t.zomato_webhook_secret),
    )


@router.get("/me", response_model=TenantOut)
def my_tenant(user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    return _out(db.get(Tenant, user.tenant_id))


@router.put("/me/integrations", response_model=TenantOut)
def set_integrations(
    body: IntegrationsIn,
    user: CurrentUser = Depends(require_roles("owner")),
    db: Session = Depends(get_db),
):
    """Store the webhook secrets Swiggy and Zomato use to sign their order calls."""
    tenant = db.get(Tenant, user.tenant_id)
    if body.swiggy_webhook_secret is not None:
        tenant.swiggy_webhook_secret = body.swiggy_webhook_secret
    if body.zomato_webhook_secret is not None:
        tenant.zomato_webhook_secret = body.zomato_webhook_secret
    db.commit()
    return _out(tenant)
