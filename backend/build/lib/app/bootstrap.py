import logging

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.main import app
from app.models import User
from app.security import hash_password

logger = logging.getLogger(__name__)


def bootstrap_admin() -> None:
    settings = app.state.settings
    with Session(app.state.engine) as db:
        existing_admin = db.scalar(
            select(User).where(User.email == str(settings.bootstrap_admin_email).casefold())
        )
        if existing_admin is not None:
            return

        user_count = db.scalar(select(func.count()).select_from(User)) or 0
        if user_count:
            raise RuntimeError(
                "Bootstrap administrator is missing from a non-empty user table; "
                "refusing to create or alter accounts automatically"
            )

        db.add(
            User(
                email=str(settings.bootstrap_admin_email).casefold(),
                password_hash=hash_password(settings.bootstrap_admin_password.get_secret_value()),
                role="super_admin",
                is_active=True,
            )
        )
        db.commit()
        logger.info("Initial administrator account created")


if __name__ == "__main__":
    bootstrap_admin()
