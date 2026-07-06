import datetime
import os

from fastapi import FastAPI, Request, Depends, Form
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from sqlalchemy.orm import Session, joinedload

from . import models
from .database import engine, Base, get_db
from .auth import get_current_user, verify_password
from .seed import run_seed
from .constants import CATEGORIES, CATEGORY_LABELS, CATEGORY_SHORT_LABELS, CATEGORY_SEQUENCE, MAIN_LIFTS, MAIN_LIFT_LABELS
from .form_utils import parse_dynamic_entries, parse_scheme_set_count, parse_scheme_rep_hint
from .insights import build_insights

Base.metadata.create_all(bind=engine)

APP_DIR = os.path.dirname(os.path.abspath(__file__))
SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-change-me")

app = FastAPI()
app.add_middleware(SessionMiddleware, secret_key=SECRET_KEY, same_site="lax", max_age=60 * 60 * 24 * 90)
app.mount("/static", StaticFiles(directory=os.path.join(APP_DIR, "static")), name="static")
templates = Jinja2Templates(directory=os.path.join(APP_DIR, "templates"))
templates.env.globals["CATEGORY_SHORT_LABELS"] = CATEGORY_SHORT_LABELS
templates.env.globals["CATEGORY_LABELS"] = CATEGORY_LABELS
templates.env.globals["MAIN_LIFT_LABELS"] = MAIN_LIFT_LABELS


@app.on_event("startup")
def on_startup():
    db = next(get_db())
    try:
        run_seed(db)
    finally:
        db.close()


def require_user(request: Request, db: Session):
    user = get_current_user(request, db)
    return user


# ---------- Auth ----------

@app.get("/login")
def login_form(request: Request, db: Session = Depends(get_db)):
    if require_user(request, db):
        return RedirectResponse("/", status_code=303)
    return templates.TemplateResponse("login.html", {"request": request, "error": None})


@app.post("/login")
def login_submit(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    user = db.query(models.User).filter(models.User.username == username).first()
    if not user or not verify_password(password, user.password_hash):
        return templates.TemplateResponse(
            "login.html", {"request": request, "error": "Username o password errati."}
        )
    request.session["user_id"] = user.id
    return RedirectResponse("/", status_code=303)


@app.post("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/login", status_code=303)


# ---------- Dashboard ----------

@app.get("/")
def dashboard(request: Request, db: Session = Depends(get_db)):
    user = require_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)

    recent = (
        db.query(models.WorkoutSession)
        .filter(models.WorkoutSession.user_id == user.id)
        .order_by(models.WorkoutSession.date.desc(), models.WorkoutSession.id.desc())
        .limit(5)
        .all()
    )

    last_session = (
        db.query(models.WorkoutSession)
        .filter(models.WorkoutSession.user_id == user.id)
        .order_by(models.WorkoutSession.date.desc(), models.WorkoutSession.id.desc())
        .first()
    )
    if last_session:
        idx = CATEGORY_SEQUENCE.index(last_session.category)
        suggested = CATEGORY_SEQUENCE[(idx + 1) % len(CATEGORY_SEQUENCE)]
    else:
        suggested = CATEGORY_SEQUENCE[0]

    return templates.TemplateResponse(
        "dashboard.html",
        {
            "request": request,
            "user": user,
            "categories": CATEGORIES,
            "suggested": suggested,
            "recent": recent,
        },
    )


# ---------- Sessions ----------

def _load_category_exercises(db: Session, category: str):
    return (
        db.query(models.Exercise)
        .filter(models.Exercise.category == category, models.Exercise.archived.is_(False))
        .order_by(models.Exercise.sort_order)
        .all()
    )


def _build_blocks_for_new(db: Session, category: str):
    exercises = _load_category_exercises(db, category)
    blocks = []
    idx = 0
    for ex in exercises:
        set_count = parse_scheme_set_count(ex.default_scheme)
        rep_hint = parse_scheme_rep_hint(ex.default_scheme)
        blocks.append(
            {
                "index": idx,
                "exercise_id": ex.id,
                "exercise_name": ex.name,
                "is_custom": False,
                "custom_name": "",
                "meta": f"{ex.default_scheme or ''} · {ex.default_rest or ''}" + (f" · {ex.notes}" if ex.notes else ""),
                "rep_hint": rep_hint,
                "sets": [{"index": j, "reps": "", "load_kg": "", "rir": ""} for j in range(set_count)],
            }
        )
        idx += 1
    for _ in range(3):
        blocks.append(
            {
                "index": idx,
                "exercise_id": None,
                "exercise_name": "",
                "is_custom": True,
                "custom_name": "",
                "meta": "",
                "rep_hint": "",
                "sets": [{"index": j, "reps": "", "load_kg": "", "rir": ""} for j in range(3)],
            }
        )
        idx += 1
    return blocks


def _build_blocks_for_edit(db: Session, session_obj: models.WorkoutSession):
    blocks = []
    used_exercise_ids = set()
    idx = 0
    for entry in session_obj.entries:
        if entry.exercise_id:
            used_exercise_ids.add(entry.exercise_id)
        rep_hint = parse_scheme_rep_hint(entry.exercise.default_scheme) if entry.exercise else ""
        blocks.append(
            {
                "index": idx,
                "exercise_id": entry.exercise_id,
                "exercise_name": entry.exercise.name if entry.exercise else "",
                "is_custom": entry.exercise_id is None,
                "custom_name": entry.custom_name or "",
                "meta": (
                    f"{entry.exercise.default_scheme or ''} · {entry.exercise.default_rest or ''}"
                    if entry.exercise
                    else ""
                ),
                "rep_hint": rep_hint,
                "sets": [
                    {
                        "index": j,
                        "reps": st.reps if st.reps is not None else "",
                        "load_kg": st.load_kg if st.load_kg is not None else "",
                        "rir": st.rir if st.rir is not None else "",
                    }
                    for j, st in enumerate(entry.sets)
                ]
                or [{"index": 0, "reps": "", "load_kg": "", "rir": ""}],
            }
        )
        idx += 1

    for ex in _load_category_exercises(db, session_obj.category):
        if ex.id in used_exercise_ids:
            continue
        set_count = parse_scheme_set_count(ex.default_scheme)
        blocks.append(
            {
                "index": idx,
                "exercise_id": ex.id,
                "exercise_name": ex.name,
                "is_custom": False,
                "custom_name": "",
                "meta": f"{ex.default_scheme or ''} · {ex.default_rest or ''}" + (f" · {ex.notes}" if ex.notes else ""),
                "rep_hint": parse_scheme_rep_hint(ex.default_scheme),
                "sets": [{"index": j, "reps": "", "load_kg": "", "rir": ""} for j in range(set_count)],
            }
        )
        idx += 1

    for _ in range(3):
        blocks.append(
            {
                "index": idx,
                "exercise_id": None,
                "exercise_name": "",
                "is_custom": True,
                "custom_name": "",
                "meta": "",
                "rep_hint": "",
                "sets": [{"index": j, "reps": "", "load_kg": "", "rir": ""} for j in range(3)],
            }
        )
        idx += 1
    return blocks


@app.get("/sessions")
def sessions_list(request: Request, category: str = None, db: Session = Depends(get_db)):
    user = require_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)

    q = db.query(models.WorkoutSession).filter(models.WorkoutSession.user_id == user.id)
    if category:
        q = q.filter(models.WorkoutSession.category == category)
    sessions = q.order_by(models.WorkoutSession.date.desc(), models.WorkoutSession.id.desc()).all()

    return templates.TemplateResponse(
        "sessions_list.html",
        {
            "request": request,
            "sessions": sessions,
            "categories": CATEGORIES,
            "active_category": category,
        },
    )


@app.get("/sessions/new")
def session_new_form(request: Request, category: str = None, db: Session = Depends(get_db)):
    user = require_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)

    if not category:
        return templates.TemplateResponse(
            "category_picker.html", {"request": request, "categories": CATEGORIES, "mode": "new"}
        )

    blocks = _build_blocks_for_new(db, category)
    exercise_options = [(ex.id, ex.name) for ex in _load_category_exercises(db, category)]
    return templates.TemplateResponse(
        "session_form.html",
        {
            "request": request,
            "mode": "new",
            "category": category,
            "session_obj": None,
            "today": datetime.date.today().isoformat(),
            "blocks": blocks,
            "exercise_options": exercise_options,
        },
    )


@app.post("/sessions/new")
async def session_new_submit(request: Request, db: Session = Depends(get_db)):
    user = require_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)

    form = await request.form()
    date_str = form.get("date")
    category = form.get("category")
    sleep_hours = form.get("sleep_hours") or None
    knee_pain = form.get("knee_pain") or None
    neck_pain = form.get("neck_pain") or None
    notes = form.get("notes") or None

    session_obj = models.WorkoutSession(
        user_id=user.id,
        date=datetime.date.fromisoformat(date_str),
        category=category,
        sleep_hours=float(sleep_hours) if sleep_hours else None,
        knee_pain=int(knee_pain) if knee_pain else None,
        neck_pain=int(neck_pain) if neck_pain else None,
        notes=notes,
    )
    db.add(session_obj)
    db.flush()

    entries = parse_dynamic_entries(form)
    for i, e in enumerate(entries):
        entry = models.ExerciseEntry(
            workout_session_id=session_obj.id,
            exercise_id=e["exercise_id"],
            custom_name=e["custom_name"],
            sort_order=i,
        )
        db.add(entry)
        db.flush()
        for j, s in enumerate(e["sets"]):
            db.add(
                models.SetEntry(
                    exercise_entry_id=entry.id,
                    set_number=j + 1,
                    reps=s["reps"],
                    load_kg=s["load_kg"],
                    rir=s["rir"],
                )
            )
    db.commit()
    return RedirectResponse("/sessions", status_code=303)


@app.get("/sessions/{session_id}/edit")
def session_edit_form(session_id: int, request: Request, db: Session = Depends(get_db)):
    user = require_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)

    session_obj = (
        db.query(models.WorkoutSession)
        .options(joinedload(models.WorkoutSession.entries).joinedload(models.ExerciseEntry.sets))
        .options(joinedload(models.WorkoutSession.entries).joinedload(models.ExerciseEntry.exercise))
        .filter(models.WorkoutSession.id == session_id, models.WorkoutSession.user_id == user.id)
        .first()
    )
    if not session_obj:
        return RedirectResponse("/sessions", status_code=303)

    blocks = _build_blocks_for_edit(db, session_obj)
    exercise_options = [(ex.id, ex.name) for ex in _load_category_exercises(db, session_obj.category)]
    return templates.TemplateResponse(
        "session_form.html",
        {
            "request": request,
            "mode": "edit",
            "category": session_obj.category,
            "session_obj": session_obj,
            "today": session_obj.date.isoformat(),
            "blocks": blocks,
            "exercise_options": exercise_options,
        },
    )


@app.post("/sessions/{session_id}/edit")
async def session_edit_submit(session_id: int, request: Request, db: Session = Depends(get_db)):
    user = require_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)

    session_obj = (
        db.query(models.WorkoutSession)
        .filter(models.WorkoutSession.id == session_id, models.WorkoutSession.user_id == user.id)
        .first()
    )
    if not session_obj:
        return RedirectResponse("/sessions", status_code=303)

    form = await request.form()
    date_str = form.get("date")
    sleep_hours = form.get("sleep_hours") or None
    knee_pain = form.get("knee_pain") or None
    neck_pain = form.get("neck_pain") or None
    notes = form.get("notes") or None

    session_obj.date = datetime.date.fromisoformat(date_str)
    session_obj.sleep_hours = float(sleep_hours) if sleep_hours else None
    session_obj.knee_pain = int(knee_pain) if knee_pain else None
    session_obj.neck_pain = int(neck_pain) if neck_pain else None
    session_obj.notes = notes

    for entry in list(session_obj.entries):
        db.delete(entry)
    db.flush()

    entries = parse_dynamic_entries(form)
    for i, e in enumerate(entries):
        entry = models.ExerciseEntry(
            workout_session_id=session_obj.id,
            exercise_id=e["exercise_id"],
            custom_name=e["custom_name"],
            sort_order=i,
        )
        db.add(entry)
        db.flush()
        for j, s in enumerate(e["sets"]):
            db.add(
                models.SetEntry(
                    exercise_entry_id=entry.id,
                    set_number=j + 1,
                    reps=s["reps"],
                    load_kg=s["load_kg"],
                    rir=s["rir"],
                )
            )
    db.commit()
    return RedirectResponse("/sessions", status_code=303)


@app.post("/sessions/{session_id}/delete")
def session_delete(session_id: int, request: Request, db: Session = Depends(get_db)):
    user = require_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)

    session_obj = (
        db.query(models.WorkoutSession)
        .filter(models.WorkoutSession.id == session_id, models.WorkoutSession.user_id == user.id)
        .first()
    )
    if session_obj:
        db.delete(session_obj)
        db.commit()
    return RedirectResponse("/sessions", status_code=303)


# ---------- PR Main Lift ----------

@app.get("/pr")
def pr_list(request: Request, db: Session = Depends(get_db)):
    user = require_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)

    tests = (
        db.query(models.PRTest)
        .filter(models.PRTest.user_id == user.id)
        .order_by(models.PRTest.date.desc())
        .all()
    )
    by_lift = {code: [] for code, _ in MAIN_LIFTS}
    for t in tests:
        by_lift.setdefault(t.lift, []).append(t)

    return templates.TemplateResponse(
        "pr_list.html",
        {"request": request, "main_lifts": MAIN_LIFTS, "by_lift": by_lift},
    )


@app.get("/pr/new")
def pr_new_form(request: Request, db: Session = Depends(get_db)):
    user = require_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    return templates.TemplateResponse(
        "pr_form.html",
        {
            "request": request,
            "mode": "new",
            "pr": None,
            "main_lifts": MAIN_LIFTS,
            "today": datetime.date.today().isoformat(),
        },
    )


@app.post("/pr/new")
def pr_new_submit(
    request: Request,
    date: str = Form(...),
    lift: str = Form(...),
    load_kg: str = Form(None),
    reps: str = Form(None),
    notes: str = Form(None),
    db: Session = Depends(get_db),
):
    user = require_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)

    db.add(
        models.PRTest(
            user_id=user.id,
            date=datetime.date.fromisoformat(date),
            lift=lift,
            load_kg=float(load_kg) if load_kg else None,
            reps=int(reps) if reps else None,
            notes=notes or None,
        )
    )
    db.commit()
    return RedirectResponse("/pr", status_code=303)


@app.get("/pr/{pr_id}/edit")
def pr_edit_form(pr_id: int, request: Request, db: Session = Depends(get_db)):
    user = require_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    pr = db.query(models.PRTest).filter(models.PRTest.id == pr_id, models.PRTest.user_id == user.id).first()
    if not pr:
        return RedirectResponse("/pr", status_code=303)
    return templates.TemplateResponse(
        "pr_form.html",
        {"request": request, "mode": "edit", "pr": pr, "main_lifts": MAIN_LIFTS, "today": pr.date.isoformat()},
    )


@app.post("/pr/{pr_id}/edit")
def pr_edit_submit(
    pr_id: int,
    request: Request,
    date: str = Form(...),
    lift: str = Form(...),
    load_kg: str = Form(None),
    reps: str = Form(None),
    notes: str = Form(None),
    db: Session = Depends(get_db),
):
    user = require_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    pr = db.query(models.PRTest).filter(models.PRTest.id == pr_id, models.PRTest.user_id == user.id).first()
    if pr:
        pr.date = datetime.date.fromisoformat(date)
        pr.lift = lift
        pr.load_kg = float(load_kg) if load_kg else None
        pr.reps = int(reps) if reps else None
        pr.notes = notes or None
        db.commit()
    return RedirectResponse("/pr", status_code=303)


@app.post("/pr/{pr_id}/delete")
def pr_delete(pr_id: int, request: Request, db: Session = Depends(get_db)):
    user = require_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    pr = db.query(models.PRTest).filter(models.PRTest.id == pr_id, models.PRTest.user_id == user.id).first()
    if pr:
        db.delete(pr)
        db.commit()
    return RedirectResponse("/pr", status_code=303)


# ---------- Insights ----------

@app.get("/insights")
def insights_view(request: Request, db: Session = Depends(get_db)):
    user = require_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    data = build_insights(db, user.id)
    return templates.TemplateResponse("insights.html", {"request": request, "data": data})


@app.post("/insights/new-cycle")
def insights_new_cycle(request: Request, db: Session = Depends(get_db)):
    user = require_user(request, db)
    if not user:
        return RedirectResponse("/login", status_code=303)
    db.add(models.ProgramCycle(user_id=user.id, started_at=datetime.date.today(), notes="Cambio scheda"))
    db.commit()
    return RedirectResponse("/insights", status_code=303)
