from datetime import UTC, datetime
from mimetypes import guess_type
from pathlib import PurePath
from urllib.parse import quote
from uuid import UUID, uuid4

from fastapi import (
    APIRouter,
    Depends,
    File as UploadFileParam,
    Form,
    Header,
    HTTPException,
    Query,
    Response,
    UploadFile,
    status,
)
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.audit.models import AuditLog
from app.auth.dependencies import require_admin, require_authenticated_user
from app.auth.security import create_file_view_token, decode_access_token
from app.config import get_settings
from app.database import get_db
from app.files.models import File
from app.files.schemas import FileLinkResponse, FileListItemResponse, FileResponse
from app.folders.models import Folder
from app.storage.service import delete_file, get_file_object, upload_file
from app.users.models import User

router = APIRouter(prefix="/files", tags=["files"])
settings = get_settings()


def build_storage_key(user_id: UUID, original_name: str) -> str:
    safe_name = PurePath(original_name).name or "uploaded-file"
    return f"users/{user_id}/{uuid4()}-{safe_name}"


def get_upload_size(file: UploadFile) -> int:
    file.file.seek(0, 2)
    size = file.file.tell()
    file.file.seek(0)
    return size


def get_existing_file(db: Session, file_id: UUID) -> File:
    file_record = db.get(File, file_id)
    if file_record is None or file_record.deleted_at is not None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="File not found",
        )

    return file_record


def build_view_link(
    file_id: UUID,
    original_name: str | None = None,
    token: str | None = None,
) -> str:
    base_url = settings.app_base_url.rstrip("/")
    url = f"{base_url}{settings.api_prefix}/files/{file_id}/view"
    if original_name:
        url = f"{url}/{quote(PurePath(original_name).name, safe='')}"
    if token:
        return f"{url}?token={quote(token, safe='')}"

    return url


def parse_bearer_token(authorization: str | None) -> str | None:
    if not authorization:
        return None

    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        return None

    return token


def get_user_from_view_token(
    db: Session,
    file_id: UUID,
    token: str | None,
    require_file_scope: bool = False,
) -> User:
    if token is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = decode_access_token(token)
        user_id = UUID(str(payload.get("user_id") or payload.get("sub")))
    except (TypeError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None

    token_file_id = payload.get("file_id")
    if require_file_scope and token_file_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="File link token is required",
        )

    if token_file_id is not None:
        if payload.get("scope") != "file:view" or str(token_file_id) != str(file_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="File link is not valid for this file",
            )

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user


def parse_range_header(range_header: str | None, file_size: int) -> tuple[int, int] | None:
    if not range_header:
        return None

    unit, _, value = range_header.partition("=")
    if unit.strip().lower() != "bytes" or "," in value:
        raise HTTPException(status_code=status.HTTP_416_REQUESTED_RANGE_NOT_SATISFIABLE)

    start_raw, _, end_raw = value.strip().partition("-")
    try:
        if start_raw:
            start = int(start_raw)
            end = int(end_raw) if end_raw else file_size - 1
        else:
            suffix_length = int(end_raw)
            if suffix_length <= 0:
                raise ValueError
            start = max(file_size - suffix_length, 0)
            end = file_size - 1
    except ValueError:
        raise HTTPException(status_code=status.HTTP_416_REQUESTED_RANGE_NOT_SATISFIABLE) from None

    if start < 0 or end < start or start >= file_size:
        raise HTTPException(status_code=status.HTTP_416_REQUESTED_RANGE_NOT_SATISFIABLE)

    return start, min(end, file_size - 1)


def stream_minio_body(body):
    try:
        yield from body.iter_chunks(chunk_size=1024 * 1024)
    finally:
        body.close()


def normalize_content_type(filename: str, content_type: str | None) -> str:
    if content_type and content_type != "application/octet-stream":
        return content_type

    guessed_content_type, _ = guess_type(filename)
    return guessed_content_type or "application/octet-stream"


def to_file_list_item(file_record: File) -> FileListItemResponse:
    return FileListItemResponse(
        id=file_record.id,
        original_name=file_record.original_name,
        mime_type=file_record.mime_type,
        size=file_record.size,
        folder_id=file_record.folder_id,
        uploaded_by=file_record.uploaded_by,
        created_at=file_record.created_at,
        view_link=build_view_link(file_record.id, file_record.original_name),
    )


@router.get("", response_model=list[FileListItemResponse])
async def list_files(
    folder_id: UUID | None = Query(default=None),
    search: str | None = Query(default=None, min_length=1),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(require_authenticated_user),
    db: Session = Depends(get_db),
) -> list[FileListItemResponse]:
    query = select(File).where(File.deleted_at.is_(None))

    if folder_id is not None:
        query = query.where(File.folder_id == folder_id)
    if search:
        query = query.where(File.original_name.ilike(f"%{search}%"))

    query = query.order_by(File.created_at.desc()).limit(limit).offset(offset)
    files = db.scalars(query)

    return [to_file_list_item(file_record) for file_record in files]


@router.post("/upload", response_model=FileResponse, status_code=status.HTTP_201_CREATED)
async def upload(
    file: UploadFile = UploadFileParam(...),
    folder_id: UUID | None = Form(default=None),
    current_user: User = Depends(require_authenticated_user),
    db: Session = Depends(get_db),
) -> File:
    if folder_id is not None and db.get(Folder, folder_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Folder not found",
        )

    original_name = file.filename or "uploaded-file"
    content_type = normalize_content_type(original_name, file.content_type)
    size = get_upload_size(file)
    storage_key = build_storage_key(current_user.id, original_name)

    upload_file(file=file, storage_key=storage_key, content_type=content_type)

    file_record = File(
        original_name=original_name,
        storage_key=storage_key,
        folder_id=folder_id,
        mime_type=content_type,
        size=size,
        uploaded_by=current_user.id,
    )
    db.add(file_record)

    try:
        db.flush()
        db.add(
            AuditLog(
                user_id=current_user.id,
                action="upload",
                entity_type="file",
                entity_id=file_record.id,
            )
        )
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        delete_file(storage_key)
        raise

    db.refresh(file_record)

    return file_record


async def stream_file_response(
    file_id: UUID,
    token: str | None,
    authorization: str | None,
    range_header: str | None,
    db: Session,
) -> StreamingResponse:
    if token:
        get_user_from_view_token(db, file_id, token, require_file_scope=True)
    else:
        get_user_from_view_token(db, file_id, parse_bearer_token(authorization))
    file_record = get_existing_file(db, file_id)

    requested_range = parse_range_header(range_header, file_record.size)
    byte_range = None
    response_status = status.HTTP_200_OK
    content_length = file_record.size
    headers = {
        "Accept-Ranges": "bytes",
        "Content-Length": str(content_length),
        "X-Content-Type-Options": "nosniff",
    }

    if not file_record.mime_type.startswith(("video/", "image/")):
        headers["Content-Disposition"] = f"inline; filename*=UTF-8''{quote(file_record.original_name, safe='')}"

    if requested_range is not None:
        start, end = requested_range
        byte_range = f"bytes={start}-{end}"
        response_status = status.HTTP_206_PARTIAL_CONTENT
        content_length = end - start + 1
        headers["Content-Range"] = f"bytes {start}-{end}/{file_record.size}"
        headers["Content-Length"] = str(content_length)

    minio_object = get_file_object(file_record.storage_key, byte_range=byte_range)

    return StreamingResponse(
        stream_minio_body(minio_object["Body"]),
        status_code=response_status,
        media_type=file_record.mime_type,
        headers=headers,
    )


@router.get("/{file_id}/view")
async def view_file(
    file_id: UUID,
    token: str | None = Query(default=None),
    authorization: str | None = Header(default=None),
    range_header: str | None = Header(default=None, alias="Range"),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    return await stream_file_response(file_id, token, authorization, range_header, db)


@router.get("/{file_id}/view/{filename:path}")
async def view_file_with_name(
    file_id: UUID,
    filename: str,
    token: str | None = Query(default=None),
    authorization: str | None = Header(default=None),
    range_header: str | None = Header(default=None, alias="Range"),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    return await stream_file_response(file_id, token, authorization, range_header, db)


@router.get("/{file_id}/link", response_model=FileLinkResponse)
async def get_file_link(
    file_id: UUID,
    current_user: User = Depends(require_authenticated_user),
    db: Session = Depends(get_db),
) -> FileLinkResponse:
    file_record = get_existing_file(db, file_id)
    file_token = create_file_view_token(current_user.id, file_id)
    return FileLinkResponse(
        url=build_view_link(file_id, file_record.original_name, token=file_token)
    )


@router.delete("/{file_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_file_endpoint(
    file_id: UUID,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Response:
    file_record = get_existing_file(db, file_id)

    delete_file(file_record.storage_key)
    file_record.deleted_at = datetime.now(UTC)
    db.add(
        AuditLog(
            user_id=current_user.id,
            action="delete",
            entity_type="file",
            entity_id=file_record.id,
        )
    )
    db.commit()

    return Response(status_code=status.HTTP_204_NO_CONTENT)
