from urllib.parse import parse_qs, urlparse

from app.audit.models import AuditLog
from app.auth.security import decode_access_token
from app.files.models import File
from app.folders.models import Folder
from app.users.models import User

from conftest import FakeSession, auth_headers, make_file


def test_login(client, db, regular_user):
    db.scalar_results.append(regular_user)

    response = client.post(
        "/api/auth/login",
        json={"username": regular_user.username, "password": "password123"},
    )

    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    assert response.json()["access_token"]


def test_user_cannot_delete_file(client, app, regular_user):
    file_record = make_file(uploaded_by=regular_user.id)
    session = FakeSession(objects={(User, regular_user.id): regular_user, (File, file_record.id): file_record})

    def override_get_db():
        yield session

    from app.database import get_db

    app.dependency_overrides[get_db] = override_get_db

    response = client.delete(f"/api/files/{file_record.id}", headers=auth_headers(regular_user))

    assert response.status_code == 403
    assert file_record.deleted_at is None


def test_admin_can_delete_file(client, app, monkeypatch, admin_user):
    file_record = make_file(uploaded_by=admin_user.id)
    deleted_storage_keys = []
    session = FakeSession(objects={(User, admin_user.id): admin_user, (File, file_record.id): file_record})

    def override_get_db():
        yield session

    from app.database import get_db
    import app.files.router as files_router

    app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setattr(files_router, "delete_file", deleted_storage_keys.append)

    response = client.delete(f"/api/files/{file_record.id}", headers=auth_headers(admin_user))

    assert response.status_code == 204
    assert file_record.deleted_at is not None
    assert deleted_storage_keys == [file_record.storage_key]
    assert any(isinstance(item, AuditLog) and item.action == "delete" for item in session.added)


def test_user_can_upload_file(client, app, monkeypatch, regular_user):
    uploaded = []
    session = FakeSession(objects={(User, regular_user.id): regular_user})

    def override_get_db():
        yield session

    from app.database import get_db
    import app.files.router as files_router

    app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setattr(
        files_router,
        "upload_file",
        lambda file, storage_key, content_type: uploaded.append((storage_key, content_type)),
    )

    response = client.post(
        "/api/files/upload",
        headers=auth_headers(regular_user),
        files={"file": ("photo.jpg", b"image-bytes", "image/jpeg")},
    )

    assert response.status_code == 201
    assert response.json()["original_name"] == "photo.jpg"
    assert response.json()["mime_type"] == "image/jpeg"
    assert uploaded
    assert any(isinstance(item, AuditLog) and item.action == "upload" for item in session.added)


def test_admin_can_create_user(client, app, admin_user):
    session = FakeSession(objects={(User, admin_user.id): admin_user}, scalar_results=[None])

    def override_get_db():
        yield session

    from app.database import get_db

    app.dependency_overrides[get_db] = override_get_db

    response = client.post(
        "/api/users",
        headers=auth_headers(admin_user),
        json={
            "email": "new@example.com",
            "username": "newuser",
            "password": "password123",
            "role": "user",
        },
    )

    assert response.status_code == 201
    assert response.json()["email"] == "new@example.com"
    assert any(isinstance(item, User) and item.username == "newuser" for item in session.added)
    assert any(isinstance(item, AuditLog) and item.action == "user_create" for item in session.added)


def test_get_files_list(client, app, regular_user):
    file_record = make_file(uploaded_by=regular_user.id)
    session = FakeSession(
        objects={(User, regular_user.id): regular_user},
        scalars_results=[[file_record]],
    )

    def override_get_db():
        yield session

    from app.database import get_db

    app.dependency_overrides[get_db] = override_get_db

    response = client.get("/api/files", headers=auth_headers(regular_user))

    assert response.status_code == 200
    payload = response.json()
    assert payload[0]["id"] == str(file_record.id)
    assert payload[0]["original_name"] == file_record.original_name
    assert payload[0]["view_link"].endswith(f"/api/files/{file_record.id}/view/video.mp4")


def test_get_file_link_returns_file_scoped_token(client, app, regular_user):
    file_record = make_file(uploaded_by=regular_user.id)
    session = FakeSession(objects={(User, regular_user.id): regular_user, (File, file_record.id): file_record})

    def override_get_db():
        yield session

    from app.database import get_db

    app.dependency_overrides[get_db] = override_get_db

    response = client.get(f"/api/files/{file_record.id}/link", headers=auth_headers(regular_user))

    assert response.status_code == 200
    parsed_url = urlparse(response.json()["url"])
    token = parse_qs(parsed_url.query)["token"][0]
    payload = decode_access_token(token)
    assert payload["scope"] == "file:view"
    assert payload["file_id"] == str(file_record.id)
    assert payload["user_id"] == str(regular_user.id)


def test_view_file_streams_requested_range(client, app, monkeypatch, regular_user):
    file_record = make_file(uploaded_by=regular_user.id)
    file_record.size = 10
    session = FakeSession(objects={(User, regular_user.id): regular_user, (File, file_record.id): file_record})

    class FakeBody:
        def __init__(self):
            self.closed = False

        def iter_chunks(self, chunk_size):
            yield b"vide"

        def close(self):
            self.closed = True

    captured = {}
    fake_body = FakeBody()

    def override_get_db():
        yield session

    def fake_get_file_object(storage_key, byte_range=None):
        captured["storage_key"] = storage_key
        captured["byte_range"] = byte_range
        return {"Body": fake_body}

    from app.database import get_db
    import app.files.router as files_router

    app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setattr(files_router, "get_file_object", fake_get_file_object)

    response = client.get(
        f"/api/files/{file_record.id}/view",
        headers={**auth_headers(regular_user), "Range": "bytes=0-3"},
    )

    assert response.status_code == 206
    assert response.content == b"vide"
    assert response.headers["content-range"] == "bytes 0-3/10"
    assert response.headers["accept-ranges"] == "bytes"
    assert captured == {"storage_key": file_record.storage_key, "byte_range": "bytes=0-3"}
    assert fake_body.closed


def test_create_folder(client, app, regular_user):
    session = FakeSession(objects={(User, regular_user.id): regular_user})

    def override_get_db():
        yield session

    from app.database import get_db

    app.dependency_overrides[get_db] = override_get_db

    response = client.post(
        "/api/folders",
        headers=auth_headers(regular_user),
        json={"name": "Videos", "parent_id": None},
    )

    assert response.status_code == 201
    assert response.json()["name"] == "Videos"
    assert any(isinstance(item, Folder) and item.name == "Videos" for item in session.added)
