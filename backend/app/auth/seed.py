from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.auth.security import hash_password
from app.config import Settings
from app.users.models import User, UserRole


def seed_first_admin(db: Session, settings: Settings) -> User | None:
    if not settings.admin_email or not settings.admin_username or not settings.admin_password:
        return None

    existing_admin = db.scalar(select(User).where(User.role == UserRole.ADMIN))
    if existing_admin is not None:
        return existing_admin

    existing_user = db.scalar(
        select(User).where(
            or_(
                User.email == settings.admin_email,
                User.username == settings.admin_username,
            )
        )
    )
    if existing_user is not None:
        return existing_user

    admin = User(
        email=settings.admin_email,
        username=settings.admin_username,
        password_hash=hash_password(settings.admin_password),
        role=UserRole.ADMIN,
        is_active=True,
    )
    db.add(admin)
    db.commit()
    db.refresh(admin)

    return admin
