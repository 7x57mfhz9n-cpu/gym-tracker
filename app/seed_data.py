# (category, name, is_main_lift, pr_lift_code, default_scheme, default_rest, notes)
EXERCISES = [
    # PUSH A - petto-dominante
    ("push_a", "Panca piana bilanciere", True, "panca_piana", "4x5", "3 min", "Main lift di forza"),
    ("push_a", "Panca inclinata manubri", False, None, "3x8-10", "2 min", None),
    ("push_a", "Chest press o croci ai cavi", False, None, "3x12-15", "90 sec", None),
    ("push_a", "Military press manubri", False, None, "3x8-10", "2 min", None),
    ("push_a", "Alzate laterali", False, None, "4x12-15", "60 sec", None),
    ("push_a", "Push down tricipiti + French press", False, None, "3x10-12", "60 sec", "Superset"),

    # PULL A - schiena-dominante, spessore
    ("pull_a", "Rematore bilanciere", True, "rematore", "4x6", "3 min", "Main lift di forza"),
    ("pull_a", "Trazioni alla sbarra (assistite/negative)", False, "trazioni", "4x5-8", "2-3 min", "Progressione: vedi note"),
    ("pull_a", "Iperestensioni", False, None, "3x12", "90 sec", "Lavoro lombare/glutei a basso impatto"),
    ("pull_a", "Pulley basso presa stretta", False, None, "3x10-12", "90 sec", "Alt: pulldown a un braccio o rematore manubrio"),
    ("pull_a", "Face pull", False, None, "3x15", "60 sec", "Anti-cervicale / postura"),
    ("pull_a", "Curl bicipiti (bilanciere + manubri alt.)", False, None, "3x10-12", "60 sec", None),

    # LEGS A - quad-dominante
    ("legs_a", "Squat bilanciere", True, "squat", "4x5", "3 min", "Main lift di forza"),
    ("legs_a", "Leg press", False, None, "3x10", "2 min", None),
    ("legs_a", "Leg extension", False, None, "3x12-15", "90 sec", "Tempo 2-0-2, attenzione ginocchia"),
    ("legs_a", "Leg curl", False, None, "3x12", "90 sec", None),
    ("legs_a", "Polpacci in piedi", False, None, "4x15", "60 sec", None),
    ("legs_a", "Core (plank o pallof press)", False, None, "3x30-45s", "45 sec", None),

    # PUSH B - spalle-dominante
    ("push_b", "Military press bilanciere in piedi", True, "military_press", "4x6", "2-3 min", "Main lift di forza"),
    ("push_b", "Panca piana manubri", False, None, "3x8-10", "2 min", None),
    ("push_b", "Arnold press", False, None, "3x10", "90 sec", None),
    ("push_b", "Croci inverse / rear delt", False, None, "3x15", "60 sec", "Anti-cervicale / postura"),
    ("push_b", "Alzate laterali ai cavi", False, None, "3x15", "60 sec", None),
    ("push_b", "Dip su parallele + push down", False, None, "3x10-12", "60 sec", "Superset"),

    # PULL B - schiena-dominante, larghezza + bicipiti
    ("pull_b", "Stacco rumeno o rematore pesante", False, None, "4x6-8", "2-3 min", None),
    ("pull_b", "Lat machine presa larga", False, None, "4x8-10", "2 min", None),
    ("pull_b", "Rematore a un braccio con manubrio", False, None, "3x10-12/lato", "90 sec", "Alt: rematore ai cavi seduto"),
    ("pull_b", "Shrug + retrazioni scapolari", False, None, "3x12", "60 sec", "Postura"),
    ("pull_b", "Curl manubri su panca inclinata", False, None, "3x10-12", "60 sec", None),
    ("pull_b", "Curl a martello", False, None, "3x12", "60 sec", None),

    # LEGS B - hip-dominante, piu gentile sulle ginocchia
    ("legs_b", "Stacco rumeno o hip thrust pesante", False, None, "4x6-8", "2-3 min", None),
    ("legs_b", "Affondi statici o step-up controllati", False, None, "3x10/gamba", "90 sec", None),
    ("legs_b", "Leg curl", False, None, "3x12", "90 sec", None),
    ("legs_b", "Abduttori / adduttori", False, None, "3x15", "60 sec", "Stabilita ginocchio"),
    ("legs_b", "Polpacci seduto", False, None, "4x15", "60 sec", None),
    ("legs_b", "Core (dead bug / anti-rotazione)", False, None, "3x10/lato", "45 sec", None),
]
