import time

from fastapi import HTTPException

from app.config import settings
from app.database import SessionLocal
from app.models import Event, Instance

# action -> {current status: next status}
TRANSITIONS = {
    "start": {"stopped": "booting"},
    "stop": {"running": "stopping"},
}


def apply(action: str, status: str) -> str:
    nxt = TRANSITIONS[action].get(status)
    if nxt is None:
        raise HTTPException(
            status_code=409, detail=f"Cannot {action} an instance that is {status}"
        )
    return nxt


def settle(instance_id: str, expected: str, final: str) -> None:
    """Background task: after a delay, move provisioning->running, booting->running, stopping->stopped."""
    time.sleep(settings.transition_delay)
    db = SessionLocal()
    try:
        inst = db.get(Instance, instance_id)
        if inst is not None and inst.status == expected:
            inst.status = final
            db.add(Event(instance_id=inst.id, action=f"status:{final}"))
            db.commit()
    finally:
        db.close()