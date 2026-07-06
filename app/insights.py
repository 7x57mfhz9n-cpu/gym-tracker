import datetime
import re
from collections import defaultdict

from sqlalchemy.orm import Session, joinedload

from . import models
from .constants import CATEGORY_SHORT_LABELS


def _rep_target_top(scheme_hint: str):
    """From a rep-range hint like '8-10', '5', '30-45s', '10/lato' -> top integer target."""
    if not scheme_hint:
        return None
    nums = [int(n) for n in re.findall(r"\d+", scheme_hint)]
    if not nums:
        return None
    return max(nums)


def _session_entries_by_exercise(sessions):
    """Map exercise_id (or custom name) -> list of (session, entry) sorted by session date asc."""
    by_ex = defaultdict(list)
    for s in sessions:
        for entry in s.entries:
            key = ("ex", entry.exercise_id) if entry.exercise_id else ("custom", entry.custom_name)
            by_ex[key].append((s, entry))
    return by_ex


def _entry_max_load_and_reps(entry):
    loads = [st.load_kg for st in entry.sets if st.load_kg is not None]
    if not loads:
        return None, None
    max_load = max(loads)
    reps_at_max = [st.reps for st in entry.sets if st.load_kg == max_load and st.reps is not None]
    max_reps = max(reps_at_max) if reps_at_max else None
    return max_load, max_reps


def _entry_hits_top_with_rir(entry, top_target, rir_threshold=2):
    if top_target is None:
        return False
    ok_sets = 0
    total_sets = 0
    for st in entry.sets:
        total_sets += 1
        if st.reps is not None and st.rir is not None and st.reps >= top_target and st.rir >= rir_threshold:
            ok_sets += 1
    return total_sets > 0 and ok_sets == total_sets


def compute_progression_suggestions(sessions):
    """Rule: last 2 sessions with the same exercise both hit top-of-range reps with RIR>=2."""
    by_ex = _session_entries_by_exercise(sessions)
    suggestions = []
    for (kind, key), pairs in by_ex.items():
        pairs = sorted(pairs, key=lambda sp: sp[0].date)
        if len(pairs) < 2:
            continue
        last_two = pairs[-2:]
        exercise = last_two[-1][1].exercise
        name = exercise.name if exercise else key
        scheme_hint = exercise.default_scheme.split("x", 1)[1] if exercise and exercise.default_scheme and "x" in exercise.default_scheme else None
        top = _rep_target_top(scheme_hint) if scheme_hint else None
        if top is None:
            continue
        if all(_entry_hits_top_with_rir(entry, top) for _, entry in last_two):
            is_lower_body = exercise and exercise.category.startswith("legs")
            delta = "5-10 kg" if is_lower_body else "2.5-5 kg"
            suggestions.append(
                {
                    "name": name,
                    "category": CATEGORY_SHORT_LABELS.get(exercise.category) if exercise else "",
                    "message": f"Due sessioni consecutive al top del range con RIR>=2. Prova ad aumentare il carico di {delta}.",
                    "last_date": last_two[-1][0].date,
                }
            )
    suggestions.sort(key=lambda s: s["last_date"], reverse=True)
    return suggestions


def compute_stallo_flags(sessions):
    """Rule: 3 consecutive sessions on a main lift with no improvement in load nor reps."""
    by_ex = _session_entries_by_exercise(sessions)
    flags = []
    for (kind, key), pairs in by_ex.items():
        if kind != "ex":
            continue
        pairs = sorted(pairs, key=lambda sp: sp[0].date)
        exercise = pairs[-1][1].exercise if pairs else None
        if not exercise or not exercise.is_main_lift:
            continue
        if len(pairs) < 3:
            continue
        last_three = pairs[-3:]
        scored = []
        for s, entry in last_three:
            load, reps = _entry_max_load_and_reps(entry)
            scored.append((s.date, load or 0, reps or 0))
        baseline_load, baseline_reps = scored[0][1], scored[0][2]
        improved = any(
            (load > baseline_load) or (load == baseline_load and reps > baseline_reps)
            for _, load, reps in scored[1:]
        )
        if not improved:
            avg_sleep = [s.sleep_hours for s, _ in last_three if s.sleep_hours is not None]
            recovery_note = ""
            if avg_sleep and (sum(avg_sleep) / len(avg_sleep)) < 6:
                recovery_note = " (sonno nella media sotto le 6h in questo periodo: valuta anche il recupero)"
            flags.append(
                {
                    "name": exercise.name,
                    "category": CATEGORY_SHORT_LABELS.get(exercise.category),
                    "message": f"Nessun miglioramento di carico o ripetizioni nelle ultime 3 sessioni.{recovery_note}",
                    "last_date": last_three[-1][0].date,
                }
            )
    flags.sort(key=lambda s: s["last_date"], reverse=True)
    return flags


def compute_cambio_scheda(db: Session, user_id: int, sessions):
    latest_cycle = (
        db.query(models.ProgramCycle)
        .filter(models.ProgramCycle.user_id == user_id)
        .order_by(models.ProgramCycle.started_at.desc())
        .first()
    )
    start_date = latest_cycle.started_at if latest_cycle else (sessions[0].date if sessions else None)
    if not start_date:
        return {"effective_weeks": 0, "start_date": None, "message": None}

    relevant = [s for s in sessions if s.date >= start_date]
    weeks = defaultdict(int)
    for s in relevant:
        iso = s.date.isocalendar()
        weeks[(iso[0], iso[1])] += 1
    effective_weeks = sum(1 for count in weeks.values() if count >= 3)

    message = None
    if effective_weeks >= 8:
        message = f"Sono {effective_weeks} settimane effettive (>=3 sessioni) dall'inizio di questo blocco: cambia scheda (accessori/ordine/rep range)."
    elif effective_weeks >= 6:
        message = f"Sono {effective_weeks} settimane effettive di questo blocco: sei nella finestra 6-8 settimane, puoi iniziare a pensare a un cambio scheda."

    return {"effective_weeks": effective_weeks, "start_date": start_date, "message": message}


def compute_pain_alerts(sessions):
    alerts = []
    for field, label in (("knee_pain", "Ginocchia"), ("neck_pain", "Cervicale")):
        vals = [(s.date, getattr(s, field)) for s in sessions if getattr(s, field) is not None]
        vals.sort(key=lambda t: t[0])
        if len(vals) < 6:
            continue
        recent = vals[-6:]
        older_avg = sum(v for _, v in recent[:3]) / 3
        newer_avg = sum(v for _, v in recent[3:]) / 3
        if newer_avg - older_avg >= 1 and newer_avg >= 3:
            alerts.append(
                {
                    "label": label,
                    "message": (
                        f"Dolore {label.lower()} in aumento: media {older_avg:.1f} -> {newer_avg:.1f} "
                        f"nelle ultime 6 sessioni registrate. Valuta un fisioterapista se persiste."
                    ),
                }
            )
    return alerts


def compute_sleep_performance(sessions):
    buckets = [
        ("< 5h", lambda h: h < 5),
        ("5-7h", lambda h: 5 <= h < 7),
        (">= 7h", lambda h: h >= 7),
    ]
    rows = []
    for label, pred in buckets:
        total = 0
        hit = 0
        rirs = []
        for s in sessions:
            if s.sleep_hours is None or not pred(s.sleep_hours):
                continue
            main_entries = [e for e in s.entries if e.exercise and e.exercise.is_main_lift]
            if not main_entries:
                continue
            total += 1
            entry = main_entries[0]
            scheme_hint = None
            if entry.exercise.default_scheme and "x" in entry.exercise.default_scheme:
                scheme_hint = entry.exercise.default_scheme.split("x", 1)[1]
            top = _rep_target_top(scheme_hint)
            if top and _entry_hits_top_with_rir(entry, top, rir_threshold=0):
                reps_ok = all(
                    (st.reps or 0) >= top for st in entry.sets if st.reps is not None
                )
                if reps_ok:
                    hit += 1
            for st in entry.sets:
                if st.rir is not None:
                    rirs.append(st.rir)
        pct = round(100 * hit / total) if total else None
        avg_rir = round(sum(rirs) / len(rirs), 1) if rirs else None
        rows.append({"label": label, "sessions": total, "pct_hit_target": pct, "avg_rir": avg_rir})
    return rows


def build_insights(db: Session, user_id: int):
    sessions = (
        db.query(models.WorkoutSession)
        .options(joinedload(models.WorkoutSession.entries).joinedload(models.ExerciseEntry.sets))
        .options(joinedload(models.WorkoutSession.entries).joinedload(models.ExerciseEntry.exercise))
        .filter(models.WorkoutSession.user_id == user_id)
        .order_by(models.WorkoutSession.date.asc())
        .all()
    )
    return {
        "has_data": len(sessions) > 0,
        "progression": compute_progression_suggestions(sessions),
        "stallo": compute_stallo_flags(sessions),
        "cambio_scheda": compute_cambio_scheda(db, user_id, sessions),
        "pain_alerts": compute_pain_alerts(sessions),
        "sleep_performance": compute_sleep_performance(sessions),
        "total_sessions": len(sessions),
    }
