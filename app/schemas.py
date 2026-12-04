from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

Region = Literal["ap-south", "us-east", "eu-west"]
Plan = Literal["nano-1gb", "standard-2gb", "standard-4gb"]

NAME_RULES = {"min_length": 3, "max_length": 32, "pattern": r"^[a-z0-9-]+$"}


# ---------- API keys ----------
class ApiKeyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=64)


class ApiKeyCreated(BaseModel):
    id: str
    name: str
    api_key: str  # the raw key, shown only once


# ---------- Instances ----------
class InstanceCreate(BaseModel):
    name: str = Field(**NAME_RULES)
    region: Region
    plan: Plan


class InstanceUpdate(BaseModel):
    name: Optional[str] = Field(default=None, **NAME_RULES)
    plan: Optional[Plan] = None


class InstanceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    region: str
    plan: str
    status: str
    created_at: datetime
    updated_at: datetime


class InstanceList(BaseModel):
    data: list[InstanceOut]
    page: int
    page_size: int
    total: int


# ---------- Errors ----------
class ErrorOut(BaseModel):
    error: str
    detail: str


# ---------- Events ----------
class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    action: str
    timestamp: datetime