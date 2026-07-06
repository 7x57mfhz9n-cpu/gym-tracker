import datetime

from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    Boolean,
    Date,
    DateTime,
    Text,
    ForeignKey,
)
from sqlalchemy.orm import relationship

from .database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    username = Column(String(64), unique=True, nullable=False, index=True)
    password_hash = Column(String(128), nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)


class Exercise(Base):
    """Catalog of exercises per session category. Seeded from the training plan,
    but users can add their own custom exercises too (owner_id set) alongside the
    global seeded ones (owner_id NULL)."""

    __tablename__ = "exercises"

    id = Column(Integer, primary_key=True)
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    category = Column(String(16), nullable=False, index=True)
    name = Column(String(120), nullable=False)
    is_main_lift = Column(Boolean, default=False)
    pr_lift_code = Column(String(32), nullable=True)  # links to MAIN_LIFTS codes, if applicable
    default_scheme = Column(String(32), nullable=True)  # e.g. "4x5"
    default_rest = Column(String(32), nullable=True)  # e.g. "3 min"
    notes = Column(String(255), nullable=True)
    sort_order = Column(Integer, default=0)
    archived = Column(Boolean, default=False)

    entries = relationship("ExerciseEntry", back_populates="exercise")


class WorkoutSession(Base):
    __tablename__ = "workout_sessions"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    date = Column(Date, nullable=False, index=True)
    category = Column(String(16), nullable=False)
    sleep_hours = Column(Float, nullable=True)
    knee_pain = Column(Integer, nullable=True)  # 0-10
    neck_pain = Column(Integer, nullable=True)  # 0-10
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(
        DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow
    )

    entries = relationship(
        "ExerciseEntry",
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="ExerciseEntry.sort_order",
    )


class ExerciseEntry(Base):
    __tablename__ = "exercise_entries"

    id = Column(Integer, primary_key=True)
    workout_session_id = Column(
        Integer, ForeignKey("workout_sessions.id"), nullable=False, index=True
    )
    exercise_id = Column(Integer, ForeignKey("exercises.id"), nullable=True)
    custom_name = Column(String(120), nullable=True)  # used if not in catalog
    sort_order = Column(Integer, default=0)

    session = relationship("WorkoutSession", back_populates="entries")
    exercise = relationship("Exercise", back_populates="entries")
    sets = relationship(
        "SetEntry",
        back_populates="exercise_entry",
        cascade="all, delete-orphan",
        order_by="SetEntry.set_number",
    )

    @property
    def display_name(self):
        if self.exercise:
            return self.exercise.name
        return self.custom_name or "Esercizio"

    @property
    def top_load(self):
        loads = [s.load_kg for s in self.sets if s.load_kg is not None]
        return max(loads) if loads else None


class SetEntry(Base):
    __tablename__ = "set_entries"

    id = Column(Integer, primary_key=True)
    exercise_entry_id = Column(
        Integer, ForeignKey("exercise_entries.id"), nullable=False, index=True
    )
    set_number = Column(Integer, nullable=False)
    reps = Column(Integer, nullable=True)
    load_kg = Column(Float, nullable=True)
    rir = Column(Integer, nullable=True)

    exercise_entry = relationship("ExerciseEntry", back_populates="sets")


class PRTest(Base):
    __tablename__ = "pr_tests"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    date = Column(Date, nullable=False, index=True)
    lift = Column(String(32), nullable=False)
    load_kg = Column(Float, nullable=True)
    reps = Column(Integer, nullable=True)
    notes = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)


class ProgramCycle(Base):
    """Marks the start of a training block, used to count 'effective weeks
    trained' towards the 6-8 week 'cambio scheda' signal."""

    __tablename__ = "program_cycles"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    started_at = Column(Date, nullable=False)
    notes = Column(String(255), nullable=True)
