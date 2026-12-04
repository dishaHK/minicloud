from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth import generate_key, hash_key
from app.database import get_db
from app.models import ApiKey
from app.schemas import ApiKeyCreate, ApiKeyCreated

router = APIRouter(prefix="/keys", tags=["keys"])


@router.post("", response_model=ApiKeyCreated, status_code=201)
def create_key(body: ApiKeyCreate, db: Session = Depends(get_db)):
    raw = generate_key()
    key = ApiKey(name=body.name, key_hash=hash_key(raw))
    db.add(key)
    db.commit()
    db.refresh(key)
    # the raw key is returned only now; only its hash is stored
    return ApiKeyCreated(id=key.id, name=key.name, api_key=raw)