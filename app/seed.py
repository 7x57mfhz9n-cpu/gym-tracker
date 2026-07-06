import os

from sqlalchemy.orm import Session

from . import models
from .seed_data import EXERCISES
from .auth import hash_password


def seed_exercises(db: Session):
    if db.query(models.Exercise).filter(models.Exercise.owner_id.is_(None)).first():
        return
    for i, (category, name, is_main, pr_code, scheme, rest, notes) in enumerate(EXERCISES):
        db.add(
            models.Exercise(
                owner_id=None,
                category=category,
                name=name,
                is_main_lift=is_main,
                pr_lift_code=pr_code,
                default_scheme=scheme,
                default_rest=rest,
                notes=notes,
                sort_order=i,
            )
        )
    db.commit()


def seed_admin_user(db: Session):
    if db.query(models.User).first():
        return
    username = os.environ.get("ADMIN_USERNAME", "admin")
    password = os.environ.get("ADMIN_PASSWORD", "changeme123")
    db.add(models.User(username=username, password_hash=hash_password(password)))
    db.commit()


def run_seed(db: Session):
    seed_exercises(db)
    seed_admin_user(db)
