import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

os.environ.setdefault("APP_BASE_URL", "http://testserver")
os.environ.setdefault("BACKEND_CORS_ORIGINS", "http://testserver")
os.environ.setdefault("JWT_SECRET_KEY", "test_secret_key_with_more_than_32_chars")

from app import models  # noqa: E402,F401
from app.auth.router import router as auth_router  # noqa: E402
from app.auth.security import create_access_token, hash_password  # noqa: E402
from app.database import get_db  # noqa: E402
from app.files.models import File  # noqa: E402
from app.files.router import router as files_router  # noqa: E402
from app.folders.router import router as folders_router  # noqa: E402
from app.users.models import User, UserRole  # noqa: E402
from app.users.router import router as users_router  # noqa: E402


class FakeScalars:
    def __init__(self, values):
        self.values = values

    def __iter__(self):
        return iter(self.values)

    def all(self):
        return self.values


class FakeSession:
    def __init__(self, *, scalar_results=None, scalars_results=None, objects=None):
        self.scalar_results = list(scalar_results or [])
        self.scalars_results = list(scalars_results or [])
        self.objects = objects or {}
        self.added = []
        self.commits = 0
        self.rollbacks = 0

    def scalar(self, _statement):
        return self.scalar_results.pop(0) if self.scalar_results else None

    def scalars(self, _statement):
        values = self.scalars_results.pop(0) if self.scalars_results else []
        return FakeScalars(values)

    def get(self, model, object_id):
        return self.objects.get((model, object_id))

    def add(self, instance):
        self.added.append(instance)

    def delete(self, instance):
        self.objects.pop((type(instance), instance.id), None)

    def flush(self):
        for instance in self.added:
            if getattr(instance, "id", None) is None:
                instance.id = uuid4()
            if getattr(instance, "created_at", None) is None:
                instance.created_at = datetime.now(UTC)

    def commit(self):
        self.flush()
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1

    def refresh(self, instance):
        if getattr(instance, "id", None) is None:
            instance.id = uuid4()
        if getattr(instance, "created_at", None) is None:
            instance.created_at = datetime.now(UTC)


@pytest.fixture
def app():
    test_app = FastAPI()
    test_app.include_router(auth_router, prefix="/api")
    test_app.include_router(users_router, prefix="/api")
    test_app.include_router(folders_router, prefix="/api")
    test_app.include_router(files_router, prefix="/api")
    return test_app


@pytest.fixture
def db(app):
    session = FakeSession()

    def override_get_db():
        yield session

    app.dependency_overrides[get_db] = override_get_db
    return session


@pytest.fixture
def client(app):
    return TestClient(app)


@pytest.fixture
def admin_user():
    return make_user(role=UserRole.ADMIN, username="admin", email="admin@example.com")


@pytest.fixture
def regular_user():
    return make_user(role=UserRole.USER, username="user", email="user@example.com")


def make_user(*, role, username, email):
    return User(
        id=uuid4(),
        email=email,
        username=username,
        password_hash=hash_password("password123"),
        role=role,
        is_active=True,
        created_at=datetime.now(UTC),
    )


def auth_headers(user):
    token = create_access_token(user_id=user.id, role=user.role.value)
    return {"Authorization": f"Bearer {token}"}


def make_file(*, uploaded_by, folder_id=None):
    return File(
        id=uuid4(),
        original_name="video.mp4",
        storage_key=f"users/{uploaded_by}/{uuid4()}-video.mp4",
        folder_id=folder_id,
        mime_type="video/mp4",
        size=1024,
        uploaded_by=uploaded_by,
        created_at=datetime.now(UTC),
        deleted_at=None,
    )
