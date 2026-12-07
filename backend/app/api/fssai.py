import hashlib
import secrets
from datetime import UTC, date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.schemas import BatchIn, BatchOut, LicenseIn, LicenseOut
from app.db.models import FssaiBatch, FssaiLicense
from app.db.session import get_db
from app.deps import CurrentUser, get_current_user, require_roles

router = APIRouter()


def _license(db: Session, user: CurrentUser) -> FssaiLicense | None:
    return db.scalar(select(FssaiLicense).where(FssaiLicense.tenant_id == user.tenant_id))


@router.get("/license", response_model=LicenseOut)
def get_license(user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    lic = _license(db, user)
    if lic is None:
        raise HTTPException(404, "No FSSAI licence saved yet")
    return lic


@router.put("/license", response_model=LicenseOut)
def set_license(
    body: LicenseIn,
    user: CurrentUser = Depends(require_roles("owner")),
    db: Session = Depends(get_db),
):
    lic = _license(db, user)
    if lic is None:
        lic = FssaiLicense(tenant_id=user.tenant_id, **body.model_dump())
        db.add(lic)
    else:
        for key, value in body.model_dump().items():
            setattr(lic, key, value)
    db.commit()
    return lic


@router.post("/batch", response_model=BatchOut, status_code=201)
def create_batch(
    body: BatchIn, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)
):
    now = datetime.now(UTC)
    code = f"BATCH-{secrets.token_hex(4).upper()}"
    log = (
        []
        if body.temperature_c is None
        else [{"time": now.isoformat(), "temp_c": body.temperature_c}]
    )
    batch = FssaiBatch(
        tenant_id=user.tenant_id,
        batch_code=code,
        dish=body.dish,
        manufactured_at=now,
        expires_at=now + timedelta(hours=body.shelf_life_hours),
        traceability_hash=hashlib.sha256(f"{user.tenant_id}:{code}:{now}".encode()).hexdigest()[
            :16
        ],
        temperature_log=log,
    )
    db.add(batch)
    db.commit()
    return batch


@router.get("/batches", response_model=list[BatchOut])
def list_batches(user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    q = select(FssaiBatch).where(FssaiBatch.tenant_id == user.tenant_id)
    return db.scalars(q.order_by(FssaiBatch.manufactured_at.desc()).limit(20)).all()


@router.get("/compliance-check")
def compliance(user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    """Checks only what the system actually records. Everything else is listed as not tracked."""
    lic = _license(db, user)
    since = datetime.now(UTC) - timedelta(hours=24)
    batches_24h = db.scalar(
        select(func.count())
        .select_from(FssaiBatch)
        .where(FssaiBatch.tenant_id == user.tenant_id, FssaiBatch.manufactured_at >= since)
    )
    days_left = (lic.valid_until - date.today()).days if lic else None
    return {
        "license_on_file": lic is not None,
        "license_valid": bool(lic and days_left >= 0),
        "license_days_left": days_left,
        "renewal_due_soon": bool(lic and 0 <= days_left <= 60),
        "batches_logged_last_24h": batches_24h,
        "not_tracked": ["hygiene_rating", "qr_display_at_counter", "dpdp_consent"],
    }
