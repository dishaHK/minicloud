from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth import get_current_key
from app.database import get_db
from app.models import ApiKey, Event, Instance
from app.schemas import (
    EventOut,
    InstanceCreate,
    InstanceList,
    InstanceOut,
    InstanceUpdate,
    Region,
)
from app.state_machine import apply, settle

router = APIRouter(prefix="/instances", tags=["instances"])


def log_event(db: Session, instance_id: str, action: str) -> None:
    db.add(Event(instance_id=instance_id, action=action))


def get_owned(db: Session, instance_id: str, key: ApiKey, lock: bool = False) -> Instance:
    """Fetch an instance only if it belongs to this API key, otherwise 404."""
    stmt = select(Instance).where(
        Instance.id == instance_id, Instance.owner_key_id == key.id
    )
    if lock:
        stmt = stmt.with_for_update()  # row lock on Postgres, so two /start calls can't race
    inst = db.scalar(stmt)
    if inst is None:
        raise HTTPException(status_code=404, detail="Instance not found")
    return inst


@router.post("", response_model=InstanceOut, status_code=201)
def create_instance(
    body: InstanceCreate,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    key: ApiKey = Depends(get_current_key),
):
    inst = Instance(
        name=body.name, region=body.region, plan=body.plan, owner_key_id=key.id
    )
    db.add(inst)
    db.flush()
    log_event(db, inst.id, "create")
    db.commit()
    db.refresh(inst)
    background.add_task(settle, inst.id, "provisioning", "running")
    return inst


@router.get("", response_model=InstanceList)
def list_instances(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    region: Region | None = None,
    status: str | None = None,
    db: Session = Depends(get_db),
    key: ApiKey = Depends(get_current_key),
):
    filters = [Instance.owner_key_id == key.id]
    if region:
        filters.append(Instance.region == region)
    if status:
        filters.append(Instance.status == status)

    total = db.scalar(select(func.count()).select_from(Instance).where(*filters))
    rows = db.scalars(
        select(Instance)
        .where(*filters)
        .order_by(Instance.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return {"data": rows, "page": page, "page_size": page_size, "total": total}


@router.get("/{instance_id}", response_model=InstanceOut)
def get_instance(
    instance_id: str,
    db: Session = Depends(get_db),
    key: ApiKey = Depends(get_current_key),
):
    return get_owned(db, instance_id, key)


@router.patch("/{instance_id}", response_model=InstanceOut)
def update_instance(
    instance_id: str,
    body: InstanceUpdate,
    db: Session = Depends(get_db),
    key: ApiKey = Depends(get_current_key),
):
    inst = get_owned(db, instance_id, key)
    changes = {k: v for k, v in body.model_dump().items() if v is not None}
    if not changes:
        raise HTTPException(status_code=422, detail="Provide name and/or plan to update")
    for field, value in changes.items():
        setattr(inst, field, value)
    log_event(db, inst.id, "update")
    db.commit()
    db.refresh(inst)
    return inst


@router.delete("/{instance_id}", status_code=204)
def delete_instance(
    instance_id: str,
    db: Session = Depends(get_db),
    key: ApiKey = Depends(get_current_key),
):
    inst = get_owned(db, instance_id, key)
    db.delete(inst)
    db.commit()


def run_action(action, instance_id, background, db, key):
    inst = get_owned(db, instance_id, key, lock=True)
    nxt = apply(action, inst.status)  # raises 409 if not allowed
    inst.status = nxt
    log_event(db, inst.id, action)
    db.commit()
    db.refresh(inst)
    final = "running" if action == "start" else "stopped"
    background.add_task(settle, inst.id, nxt, final)
    return inst


@router.post("/{instance_id}/start", response_model=InstanceOut, status_code=202)
def start_instance(
    instance_id: str,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    key: ApiKey = Depends(get_current_key),
):
    return run_action("start", instance_id, background, db, key)


@router.post("/{instance_id}/stop", response_model=InstanceOut, status_code=202)
def stop_instance(
    instance_id: str,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    key: ApiKey = Depends(get_current_key),
):
    return run_action("stop", instance_id, background, db, key)


@router.get("/{instance_id}/events", response_model=list[EventOut])
def list_events(
    instance_id: str,
    db: Session = Depends(get_db),
    key: ApiKey = Depends(get_current_key),
):
    inst = get_owned(db, instance_id, key)
    return db.scalars(
        select(Event).where(Event.instance_id == inst.id).order_by(Event.timestamp)
    ).all()