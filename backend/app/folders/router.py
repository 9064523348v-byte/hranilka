from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.dependencies import require_admin, require_authenticated_user
from app.database import get_db
from app.folders.models import Folder
from app.folders.schemas import FolderCreateRequest, FolderResponse, FolderUpdateRequest
from app.users.models import User

router = APIRouter(prefix="/folders", tags=["folders"])


def get_folder_or_404(db: Session, folder_id: UUID) -> Folder:
    folder = db.get(Folder, folder_id)
    if folder is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Folder not found",
        )

    return folder


def ensure_parent_exists(db: Session, parent_id: UUID | None) -> None:
    if parent_id is None:
        return

    get_folder_or_404(db, parent_id)


def ensure_parent_is_not_descendant(
    db: Session,
    folder: Folder,
    parent_id: UUID | None,
) -> None:
    if parent_id is None:
        return

    if parent_id == folder.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Folder cannot be its own parent",
        )

    current = db.get(Folder, parent_id)
    while current is not None:
        if current.parent_id == folder.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Folder cannot be moved inside its descendant",
            )
        current = db.get(Folder, current.parent_id) if current.parent_id else None


@router.get("", response_model=list[FolderResponse])
async def list_folders(
    _: User = Depends(require_authenticated_user),
    db: Session = Depends(get_db),
) -> list[Folder]:
    return list(db.scalars(select(Folder).order_by(Folder.created_at.desc())))


@router.post("", response_model=FolderResponse, status_code=status.HTTP_201_CREATED)
async def create_folder(
    payload: FolderCreateRequest,
    current_user: User = Depends(require_authenticated_user),
    db: Session = Depends(get_db),
) -> Folder:
    ensure_parent_exists(db, payload.parent_id)

    folder = Folder(
        name=payload.name,
        parent_id=payload.parent_id,
        created_by=current_user.id,
    )
    db.add(folder)
    db.commit()
    db.refresh(folder)

    return folder


@router.patch("/{folder_id}", response_model=FolderResponse)
async def update_folder(
    folder_id: UUID,
    payload: FolderUpdateRequest,
    _: User = Depends(require_authenticated_user),
    db: Session = Depends(get_db),
) -> Folder:
    folder = get_folder_or_404(db, folder_id)

    if payload.name is not None:
        folder.name = payload.name
    if "parent_id" in payload.model_fields_set:
        ensure_parent_exists(db, payload.parent_id)
        ensure_parent_is_not_descendant(db, folder, payload.parent_id)
        folder.parent_id = payload.parent_id

    db.commit()
    db.refresh(folder)

    return folder


@router.delete("/{folder_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_folder(
    folder_id: UUID,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Response:
    folder = get_folder_or_404(db, folder_id)
    db.delete(folder)
    db.commit()

    return Response(status_code=status.HTTP_204_NO_CONTENT)
