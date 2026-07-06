import re


def parse_scheme_set_count(scheme: str) -> int:
    if not scheme:
        return 3
    m = re.match(r"^(\d+)x", scheme.strip())
    if m:
        return int(m.group(1))
    return 3


def parse_scheme_rep_hint(scheme: str) -> str:
    if not scheme:
        return ""
    m = re.match(r"^\d+x(.+)$", scheme.strip())
    if m:
        return m.group(1)
    return ""


def _to_float(value):
    if value is None:
        return None
    value = str(value).strip().replace(",", ".")
    if value == "":
        return None
    try:
        return float(value)
    except ValueError:
        return None


def _to_int(value):
    f = _to_float(value)
    if f is None:
        return None
    return int(round(f))


def parse_dynamic_entries(form):
    """Parse dynamically-named form fields of the shape:
    entries-{i}-exercise_id, entries-{i}-custom_name,
    entries-{i}-set-{j}-reps, entries-{i}-set-{j}-load, entries-{i}-set-{j}-rir

    Returns a list of dicts: {exercise_id, custom_name, sets: [{reps, load_kg, rir}]}
    ordered by entry index, skipping entries with no exercise chosen and sets with
    all-empty values.
    """
    entry_re = re.compile(r"^entries-(\d+)-(exercise_id|custom_name)$")
    set_re = re.compile(r"^entries-(\d+)-set-(\d+)-(reps|load|rir)$")

    entry_indices = set()
    entry_fields = {}
    set_fields = {}

    for key, value in form.multi_items():
        m = entry_re.match(key)
        if m:
            idx, field = int(m.group(1)), m.group(2)
            entry_indices.add(idx)
            entry_fields.setdefault(idx, {})[field] = value
            continue
        m = set_re.match(key)
        if m:
            idx, sidx, field = int(m.group(1)), int(m.group(2)), m.group(3)
            entry_indices.add(idx)
            set_fields.setdefault(idx, {}).setdefault(sidx, {})[field] = value

    result = []
    for idx in sorted(entry_indices):
        fields = entry_fields.get(idx, {})
        exercise_id_raw = (fields.get("exercise_id") or "").strip()
        custom_name = (fields.get("custom_name") or "").strip()

        exercise_id = None
        if exercise_id_raw and exercise_id_raw != "custom":
            try:
                exercise_id = int(exercise_id_raw)
            except ValueError:
                exercise_id = None

        if not exercise_id and not custom_name:
            continue

        sets = []
        for sidx in sorted(set_fields.get(idx, {}).keys()):
            sfields = set_fields[idx][sidx]
            reps = _to_int(sfields.get("reps"))
            load_kg = _to_float(sfields.get("load"))
            rir = _to_int(sfields.get("rir"))
            if reps is None and load_kg is None and rir is None:
                continue
            sets.append({"reps": reps, "load_kg": load_kg, "rir": rir})

        if not sets:
            continue

        result.append(
            {"exercise_id": exercise_id, "custom_name": custom_name or None, "sets": sets}
        )

    return result
