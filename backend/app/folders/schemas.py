from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class FolderResponse(BaseModel):
    id: UUID
    name: str
    parent_id: UUID | None
    created_by: UUID
    created_at: datetime

    model_config = {"from_attributes": True}


class FolderCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    parent_id: UUID | None = None


class FolderUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    parent_id: UUID | None = None
