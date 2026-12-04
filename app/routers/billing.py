from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.auth import get_current_key
from app.billing import HOURLY_RATE, HOURS_PER_MONTH, running_seconds
from app.database import get_db
from app.models import ApiKey, Instance

router = APIRouter(prefix="/billing", tags=["billing"])


class UsageItem(BaseModel):
    id: str
    name: str
    plan: str
    status: str
    hourly_rate: float
    hours_running: float
    cost_so_far: float


class UsageOut(BaseModel):
    instances: list[UsageItem]
    total_cost: float
    monthly_estimate: float


@router.get("/usage", response_model=UsageOut)
def usage(db: Session = Depends(get_db), key: ApiKey = Depends(get_current_key)):
    rows = db.scalars(
        select(Instance)
        .where(Instance.owner_key_id == key.id)
        .options(selectinload(Instance.events))
        .order_by(Instance.created_at)
    ).all()

    items = []
    total = 0.0
    monthly = 0.0
    for inst in rows:
        rate = HOURLY_RATE[inst.plan]
        hours = running_seconds(inst.events) / 3600
        cost = hours * rate
        total += cost
        if inst.status != "stopped":
            monthly += rate * HOURS_PER_MONTH
        items.append(
            UsageItem(
                id=inst.id,
                name=inst.name,
                plan=inst.plan,
                status=inst.status,
                hourly_rate=rate,
                hours_running=round(hours, 4),
                cost_so_far=round(cost, 4),
            )
        )
    return UsageOut(
        instances=items,
        total_cost=round(total, 4),
        monthly_estimate=round(monthly, 2),
    )