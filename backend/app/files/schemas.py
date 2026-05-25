from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class FileResponse(BaseModel):
    id: UUID
    original_name: str
    storage_key: str
    folder_id: UUID | None
    mime_type: str
    size: int
    uploaded_by: UUID
    created_at: datetime
    deleted_at: datetime | None

    model_config = {"from_attributes": True}


class FileLinkResponse(BaseModel):
    url: str


class FileListItemResponse(BaseModel):
    id: UUID
    original_name: str
    mime_type: str
    size: int
    folder_id: UUID | None
    uploaded_by: UUID
    created_at: datetime
    view_link: str
