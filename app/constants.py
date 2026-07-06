CATEGORIES = [
    ("push_a", "Push A", "petto-dominante"),
    ("pull_a", "Pull A", "schiena-dominante, spessore"),
    ("legs_a", "Legs A", "quad-dominante"),
    ("push_b", "Push B", "spalle-dominante"),
    ("pull_b", "Pull B", "schiena-dominante, larghezza + bicipiti"),
    ("legs_b", "Legs B", "hip-dominante, piu gentile sulle ginocchia"),
]

CATEGORY_LABELS = {code: f"{label} — {sub}" for code, label, sub in CATEGORIES}
CATEGORY_SHORT_LABELS = {code: label for code, label, sub in CATEGORIES}

# Sequence order used to suggest "next session" (Push A -> Pull A -> Legs A -> Push B -> Pull B -> Legs B -> loop)
CATEGORY_SEQUENCE = [c[0] for c in CATEGORIES]

MAIN_LIFTS = [
    ("squat", "Squat"),
    ("panca_piana", "Panca piana"),
    ("rematore", "Rematore bilanciere"),
    ("military_press", "Military press"),
    ("trazioni", "Trazioni (kg aggiunti / test rep singola)"),
]

MAIN_LIFT_LABELS = {code: label for code, label in MAIN_LIFTS}
