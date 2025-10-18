# handler = handler.main
import json, math, random, hashlib
from datetime import date

# -------------------------------
# Utilidades
# -------------------------------
def _week_seed(profile: dict) -> int:
    """Seed determinista por usuario y semana ISO para reproducibilidad."""
    uid = str(profile.get("user_id","anon"))
    week = date.today().isocalendar().week
    h = hashlib.sha256(f"{uid}-{week}".encode()).hexdigest()
    return int(h[:8], 16)

def _has(equipment, item):
    return any(item.lower() == x.lower() for x in equipment or [])

def _any_in(texts, keywords):
    t = " ".join([str(x).lower() for x in texts or []])
    return any(k in t for k in keywords)

# -------------------------------
# Nutrición (kcal y macros)
# -------------------------------
def _mifflin_kcal(sex, age, height_cm, weight_kg, goal, days_available):
    s = 5 if str(sex).lower()=="male" else -161
    bmr = 10*weight_kg + 6.25*height_cm - 5*age + s
    pal = 1.4 if len(days_available or []) <= 3 else 1.55
    tdee = bmr * pal
    if goal == "fat_loss": return round(tdee*0.87)       # ~13% déficit
    if goal == "gain":     return round(tdee*1.10)       # ~10% superávit
    if goal == "recomp":   return round(tdee*0.97)       # leve déficit controlado
    return round(tdee)                                   # maintain

def _macro_targets(kcal, weight):
    # Reglas conservadoras + límites inferiores razonables
    protein = max(1.8*weight, 130)   # g
    fat     = max(0.8*weight, 50)    # g
    # Calcular carbs por diferencia
    carbs   = (kcal - (protein*4 + fat*9)) / 4
    carbs   = max(carbs, 100)        # mínimo de seguridad
    return {
        "kcal": int(kcal),
        "protein_g": int(round(protein)),
        "carbs_g": int(round(carbs)),
        "fat_g": int(round(fat)),
    }

# -------------------------------
# Librería de ejercicios
# Cada ejercicio: { name, tags(set), equip(set), muscle, pattern, level, low_impact(bool) }
# tags guía para lesiones/equipo: "knee_dominant", "hip_hinge", "press_vertical", "press_horizontal",
# "pull_vertical", "pull_horizontal", "unilateral", "rotation", "anti_extension", "anti_rotation", ...
# -------------------------------
def _exercise_library():
    ex = []

    # --- Lower body: squat patterns ---
    ex += [
        {"name":"Back Squat (Barbell)", "tags":{"knee_dominant"}, "equip":{"barbell","rack"}, "muscle":"quads", "pattern":"squat", "level":"int", "low_impact":False},
        {"name":"Front Squat (Barbell)", "tags":{"knee_dominant"}, "equip":{"barbell","rack"}, "muscle":"quads", "pattern":"squat", "level":"int", "low_impact":False},
        {"name":"Goblet Squat", "tags":{"knee_dominant"}, "equip":{"dumbbells"}, "muscle":"quads", "pattern":"squat", "level":"all", "low_impact":True},
        {"name":"Split Squat (DB)", "tags":{"knee_dominant","unilateral"}, "equip":{"dumbbells"}, "muscle":"quads", "pattern":"squat", "level":"all", "low_impact":True},
        {"name":"Step-Up (DB)", "tags":{"knee_dominant","unilateral"}, "equip":{"dumbbells","bench"}, "muscle":"quads", "pattern":"squat", "level":"all", "low_impact":True},
        {"name":"Bodyweight Squat", "tags":{"knee_dominant"}, "equip":{"none"}, "muscle":"quads", "pattern":"squat", "level":"all", "low_impact":True},
        {"name":"Wall Sit", "tags":{"knee_dominant","isometric"}, "equip":{"none"}, "muscle":"quads", "pattern":"squat", "level":"all", "low_impact":True},
    ]

    # --- Hip hinge ---
    ex += [
        {"name":"Conventional Deadlift (Barbell)", "tags":{"hip_hinge"}, "equip":{"barbell"}, "muscle":"posterior_chain", "pattern":"hinge", "level":"int", "low_impact":False},
        {"name":"Romanian Deadlift (Barbell)", "tags":{"hip_hinge"}, "equip":{"barbell"}, "muscle":"hamstrings", "pattern":"hinge", "level":"int", "low_impact":False},
        {"name":"RDL (DB)", "tags":{"hip_hinge"}, "equip":{"dumbbells"}, "muscle":"hamstrings", "pattern":"hinge", "level":"all", "low_impact":True},
        {"name":"Hip Thrust (Bench+Bar/DB)", "tags":{"hip_hinge"}, "equip":{"bench","barbell","dumbbells"}, "muscle":"glutes", "pattern":"hinge", "level":"all", "low_impact":True},
        {"name":"Glute Bridge", "tags":{"hip_hinge"}, "equip":{"none"}, "muscle":"glutes", "pattern":"hinge", "level":"all", "low_impact":True},
        {"name":"KB Swing (hip hinge)", "tags":{"hip_hinge","power"}, "equip":{"kettlebell"}, "muscle":"posterior_chain", "pattern":"hinge", "level":"int", "low_impact":False},
        {"name":"Good Morning (Band)", "tags":{"hip_hinge"}, "equip":{"bands"}, "muscle":"hamstrings", "pattern":"hinge", "level":"all", "low_impact":True},
    ]

    # --- Horizontal press ---
    ex += [
        {"name":"Bench Press (Barbell)", "tags":{"press_horizontal"}, "equip":{"barbell","bench"}, "muscle":"chest", "pattern":"press_h", "level":"int", "low_impact":False},
        {"name":"DB Bench Press", "tags":{"press_horizontal"}, "equip":{"dumbbells","bench"}, "muscle":"chest", "pattern":"press_h", "level":"all", "low_impact":True},
        {"name":"Push-Up", "tags":{"press_horizontal"}, "equip":{"none"}, "muscle":"chest", "pattern":"press_h", "level":"all", "low_impact":True},
        {"name":"Incline DB Press", "tags":{"press_horizontal"}, "equip":{"dumbbells","bench"}, "muscle":"upper_chest", "pattern":"press_h", "level":"all", "low_impact":True},
        {"name":"Band Chest Press", "tags":{"press_horizontal"}, "equip":{"bands"}, "muscle":"chest", "pattern":"press_h", "level":"all", "low_impact":True},
    ]

    # --- Vertical press ---
    ex += [
        {"name":"Overhead Press (Barbell)", "tags":{"press_vertical"}, "equip":{"barbell"}, "muscle":"delts", "pattern":"press_v", "level":"int", "low_impact":False},
        {"name":"DB Shoulder Press", "tags":{"press_vertical"}, "equip":{"dumbbells"}, "muscle":"delts", "pattern":"press_v", "level":"all", "low_impact":True},
        {"name":"Pike Push-Up", "tags":{"press_vertical"}, "equip":{"none"}, "muscle":"delts", "pattern":"press_v", "level":"int", "low_impact":False},
        {"name":"Band Shoulder Press", "tags":{"press_vertical"}, "equip":{"bands"}, "muscle":"delts", "pattern":"press_v", "level":"all", "low_impact":True},
    ]

    # --- Horizontal pull ---
    ex += [
        {"name":"Bent-Over Row (Barbell)", "tags":{"pull_horizontal"}, "equip":{"barbell"}, "muscle":"back", "pattern":"pull_h", "level":"int", "low_impact":False},
        {"name":"One-Arm Row (DB)", "tags":{"pull_horizontal","unilateral"}, "equip":{"dumbbells","bench"}, "muscle":"back", "pattern":"pull_h", "level":"all", "low_impact":True},
        {"name":"Seal Row (DB)", "tags":{"pull_horizontal"}, "equip":{"dumbbells","bench"}, "muscle":"back", "pattern":"pull_h", "level":"all", "low_impact":True},
        {"name":"Inverted Row", "tags":{"pull_horizontal"}, "equip":{"barbell","rack"}, "muscle":"back", "pattern":"pull_h", "level":"all", "low_impact":True},
        {"name":"Band Row", "tags":{"pull_horizontal"}, "equip":{"bands"}, "muscle":"back", "pattern":"pull_h", "level":"all", "low_impact":True},
        {"name":"Backpack Row", "tags":{"pull_horizontal"}, "equip":{"none"}, "muscle":"back", "pattern":"pull_h", "level":"all", "low_impact":True},
    ]

    # --- Vertical pull ---
    ex += [
        {"name":"Pull-Up", "tags":{"pull_vertical"}, "equip":{"barbar","rack","pullup_bar","none"}, "muscle":"lats", "pattern":"pull_v", "level":"int", "low_impact":True},
        {"name":"Chin-Up", "tags":{"pull_vertical"}, "equip":{"pullup_bar","rack","none"}, "muscle":"lats", "pattern":"pull_v", "level":"int", "low_impact":True},
        {"name":"Lat Pulldown (Band)", "tags":{"pull_vertical"}, "equip":{"bands"}, "muscle":"lats", "pattern":"pull_v", "level":"all", "low_impact":True},
    ]

    # --- Accessories (shoulders/arms/posterior/chest fly) ---
    ex += [
        {"name":"Lateral Raise (DB)", "tags":{"accessory"}, "equip":{"dumbbells"}, "muscle":"delts", "pattern":"accessory", "level":"all", "low_impact":True},
        {"name":"Face Pull (Band)", "tags":{"accessory","rear_delts"}, "equip":{"bands"}, "muscle":"rear_delts", "pattern":"accessory", "level":"all", "low_impact":True},
        {"name":"Hammer Curl (DB)", "tags":{"accessory"}, "equip":{"dumbbells"}, "muscle":"biceps", "pattern":"accessory", "level":"all", "low_impact":True},
        {"name":"Triceps Extension (Band)", "tags":{"accessory"}, "equip":{"bands"}, "muscle":"triceps", "pattern":"accessory", "level":"all", "low_impact":True},
        {"name":"Chest Fly (DB)", "tags":{"accessory"}, "equip":{"dumbbells","bench"}, "muscle":"chest", "pattern":"accessory", "level":"all", "low_impact":True},
        {"name":"Rear-Foot Elevated Split Squat (DB)", "tags":{"unilateral","knee_dominant"}, "equip":{"dumbbells","bench"}, "muscle":"quads/glutes", "pattern":"squat", "level":"int", "low_impact":False},
        {"name":"Hamstring Curl (Band)", "tags":{"accessory"}, "equip":{"bands"}, "muscle":"hamstrings", "pattern":"accessory", "level":"all", "low_impact":True},
        {"name":"Calf Raise (BW/DB)", "tags":{"accessory"}, "equip":{"none","dumbbells"}, "muscle":"calves", "pattern":"accessory", "level":"all", "low_impact":True},
    ]

    # --- Core (anti-extension/anti-rotación/estabilidad) ---
    ex += [
        {"name":"Plank", "tags":{"core","anti_extension"}, "equip":{"none"}, "muscle":"core", "pattern":"core", "level":"all", "low_impact":True},
        {"name":"Dead Bug", "tags":{"core","anti_extension"}, "equip":{"none"}, "muscle":"core", "pattern":"core", "level":"all", "low_impact":True},
        {"name":"Pallof Press (Band)", "tags":{"core","anti_rotation"}, "equip":{"bands"}, "muscle":"core", "pattern":"core", "level":"all", "low_impact":True},
        {"name":"Side Plank", "tags":{"core","lateral"}, "equip":{"none"}, "muscle":"core", "pattern":"core", "level":"all", "low_impact":True},
        {"name":"Bird Dog", "tags":{"core"}, "equip":{"none"}, "muscle":"core", "pattern":"core", "level":"all", "low_impact":True},
        {"name":"Hollow Hold", "tags":{"core"}, "equip":{"none"}, "muscle":"core", "pattern":"core", "level":"int", "low_impact":True},
    ]

    # --- Warm-up / Movilidad (por segmento) ---
    mobility = [
        {"name":"Hip Opener Flow", "tags":{"warmup","mobility","hips"}, "equip":{"none"}},
        {"name":"Ankle Mobility Drills", "tags":{"warmup","mobility","ankle"}, "equip":{"none"}},
        {"name":"T-Spine Openers", "tags":{"warmup","mobility","tspine"}, "equip":{"none"}},
        {"name":"Shoulder CARs", "tags":{"warmup","mobility","shoulder"}, "equip":{"none"}},
        {"name":"Glute Activation (Band)", "tags":{"warmup","activation"}, "equip":{"bands"}},
    ]

    return ex, mobility

# -------------------------------
# Reglas por lesiones → qué excluir / preferir
# -------------------------------
INJURY_RULES = {
    "knee": {
        "exclude_tags": {"plyo","deep_knee_flexion"},  # conceptual
        "exclude_patterns": {"squat"},                 # prioriza variantes tol. dolor
        "prefer_low_impact": True,
        "alt_add": [{"name":"Box Squat (alto)", "sets":3, "reps":"8-10", "RPE":"6-7"}]
    },
    "ankle": {
        "exclude_tags": {"jump","plyo"},
        "exclude_patterns": set(),  # mantenemos squat si tolera (con control)
        "prefer_low_impact": True,
        "alt_add": [{"name":"Split Squat (asistido)", "sets":3, "reps":"10-12", "RPE":"6-7"}]
    },
    "shoulder": {
        "exclude_tags": {"press_vertical"},
        "exclude_patterns": {"press_v"},
        "prefer_low_impact": True,
        "alt_add": [{"name":"Landmine Press (simulada con banda)", "sets":3,"reps":"10","RPE":"6-7"}]
    },
    "lower_back": {
        "exclude_tags": {"heavy_spinal_load"},
        "exclude_patterns": {"hinge"},  # cambiamos a puentes/hip thrust y core anti-ext.
        "prefer_low_impact": True,
        "alt_add": [{"name":"Hip Thrust (ligero)", "sets":3,"reps":"12","RPE":"6"}]
    }
}

def _detect_injury_keys(injuries):
    text = " ".join([str(x).lower() for x in injuries or []])
    keys = []
    for k in INJURY_RULES.keys():
        if k in text:
            keys.append(k)
    return keys

# -------------------------------
# Selección de ejercicios según equipo/lesión/experiencia
# -------------------------------
def _filter_by_equipment(ex_list, equipment):
    eq = set([x.lower() for x in equipment or []])
    if "none" in eq:
        eq = {"none"}  # fuerza modo sin equipo
    out = []
    for e in ex_list:
        if e["equip"] & eq or "none" in e["equip"]:
            out.append(e)
    return out

def _filter_by_injuries(ex_list, injury_keys):
    if not injury_keys:
        # FIX: devolver tuple (lista, prefer_low=False)
        return ex_list, False
    excl_patterns = set()
    excl_tags = set()
    prefer_low = False
    for k in injury_keys:
        rules = INJURY_RULES[k]
        excl_patterns |= rules.get("exclude_patterns", set())
        excl_tags |= rules.get("exclude_tags", set())
        prefer_low = prefer_low or rules.get("prefer_low_impact", False)

    def ok(e):
        if e["pattern"] in excl_patterns:
            return False
        if e["tags"] & excl_tags:
            return False
        # prefer_low no excluye, solo pondera después
        return True

    return [e for e in ex_list if ok(e)], prefer_low

def _pick(ex_list, tag_or_pattern, prefer_low_impact=False, seed=0):
    random.seed(seed + hash(tag_or_pattern) % 10000)
    cand = [e for e in ex_list if (tag_or_pattern in e["tags"] or tag_or_pattern in (e["pattern"],))]
    if not cand:
        # fallback amplio
        cand = ex_list[:]
    if prefer_low_impact:
        cand.sort(key=lambda x: (0 if x["low_impact"] else 1, x["level"]))
    else:
        cand.sort(key=lambda x: (0 if x["level"]=="int" else 1, x["low_impact"]))
    return cand[0] if cand else None

# -------------------------------
# Plantillas por número de días (splits)
# -------------------------------
def _split_template(days):
    # Devuelve lista de tipos de día en orden
    # tipos: "full", "upper", "lower", "push", "pull", "legs", "cardio"
    if days <= 2:
        return ["full", "full"]
    if days == 3:
        return ["full", "cardio", "full"]
    if days == 4:
        return ["upper", "lower", "cardio", "full"]
    if days == 5:
        return ["push", "pull", "legs", "cardio", "full"]
    if days == 6:
        return ["push", "pull", "legs", "upper", "lower", "cardio"]
    return ["push", "pull", "legs", "upper", "lower", "cardio", "full"]  # 7

def _rpe_by_experience(exp):
    return "6-7" if exp=="beginner" else ("7-8" if exp=="intermediate" else "8-9")

def _sets_reps(exp, movement="main"):
    if movement=="main":
        return (3, "6-10") if exp=="beginner" else (4, "5-8")
    return (2, "10-15") if exp=="beginner" else (3, "8-12")

def _rest_seconds(exp, movement="main"):
    if movement=="main":
        return 90 if exp=="beginner" else 120
    return 60

def _core_block(equipment, seed=0):
    core_opts = [
        {"name":"Plank","sets":3,"time_sec":40},
        {"name":"Side Plank","sets":3,"time_sec":30},
        {"name":"Dead Bug","sets":3,"reps":"8-10/side"},
        {"name":"Pallof Press (Band)","sets":3,"reps":"10-12"}
    ]
    if "bands" not in [x.lower() for x in equipment or []]:
        core_opts = [c for c in core_opts if "Pallof" not in c["name"]]
    random.seed(seed+999)
    return random.choice(core_opts)

def _warmup_block(injury_keys, mobility_list, seed=0):
    picks = []
    random.seed(seed+777)
    if "ankle" in injury_keys:
        picks.append({"name":"Ankle Mobility Drills","duration_min":5})
    if "shoulder" in injury_keys:
        picks.append({"name":"Shoulder CARs","duration_min":5})
    if "lower_back" in injury_keys:
        picks.append({"name":"T-Spine Openers","duration_min":5})
    if not picks:
        base = ["Hip Opener Flow","Glute Activation (Band)","T-Spine Openers"]
        for m in base:
            picks.append({"name":m,"duration_min":4})
    return picks[:3]

def _conditioning_block(goal, exp, z2=(120,140), seed=0):
    random.seed(seed+333)
    if goal == "fat_loss":
        # Prioridad Z2 + algún día de intervalos cortos si intermedio/avanzado
        if exp in ("intermediate","advanced") and random.random()<0.5:
            return {"type":"Intervals 30/30","sets":12,"work_sec":30,"rest_sec":30,"notes":"RPE 8; calienta 8’ Z2","target_hr":None}
        return {"type":"Z2","duration_min":40,"target_hr":list(z2)}
    if goal == "gain":
        return {"type":"Z2","duration_min":20,"target_hr":list(z2)}
    # maintain/recomp
    return {"type":"Z2","duration_min":30,"target_hr":list(z2)}

# -------------------------------
# Construcción de un día de fuerza en base al "tipo"
# -------------------------------
def _build_strength_day(day_type, ex_list, exp, prefer_low, equipment, seed=0):
    rpe = _rpe_by_experience(exp)
    main_sets, main_reps = _sets_reps(exp, "main")
    acc_sets, acc_reps   = _sets_reps(exp, "acc")
    main_rest = _rest_seconds(exp, "main")
    acc_rest  = _rest_seconds(exp, "acc")

    # Selección por tipo
    picks = []

    def add_move(tag_or_pattern, movement_kind="main"):
        e = _pick(ex_list, tag_or_pattern, prefer_low, seed=seed+hash(tag_or_pattern)%1000)
        if not e: return
        sets, reps = (main_sets, main_reps) if movement_kind=="main" else (acc_sets, acc_reps)
        rest = main_rest if movement_kind=="main" else acc_rest
        picks.append({
            "name": e["name"], "sets": sets, "reps": reps, "RPE": rpe, "rest_sec": rest
        })

    if day_type == "full":
        add_move("squat","main")
        add_move("press_h","main")
        add_move("pull_h","main")
        add_move("hinge","acc")
        add_move("press_v","acc")
    elif day_type == "upper":
        add_move("press_h","main")
        add_move("pull_h","main")
        add_move("press_v","acc")
        add_move("pull_v","acc")
        add_move("accessory","acc")
    elif day_type == "lower":
        add_move("squat","main")
        add_move("hinge","main")
        add_move("unilateral","acc")
        add_move("accessory","acc")  # gemelos / isquios
    elif day_type == "push":
        add_move("press_h","main")
        add_move("press_v","main")
        add_move("accessory","acc")  # delts/brazos/pecho
        add_move("accessory","acc")
    elif day_type == "pull":
        add_move("pull_h","main")
        add_move("pull_v","main")
        add_move("accessory","acc")  # bíceps/rear delts
        add_move("accessory","acc")
    elif day_type == "legs":
        add_move("squat","main")
        add_move("hinge","main")
        add_move("unilateral","acc")
        add_move("accessory","acc")
    else:
        # desconocido => full
        add_move("squat","main")
        add_move("press_h","main")
        add_move("pull_h","main")

    # Core
    core = _core_block(equipment, seed=seed)

    # Progresión sugerida
    progression = "La próxima semana: +1 rep por serie en los básicos; si llegas al tope del rango dos sesiones seguidas, sube ~2.5–5% carga."

    return picks, core, progression

# -------------------------------
# Generación del plan semanal
# -------------------------------
def _build_plan(profile):
    ex_all, mobility = _exercise_library()
    equipment = [x.lower() for x in (profile.get("equipment") or [])]
    exp = profile.get("experience","beginner")
    goal = profile.get("goal","maintain")
    days = profile.get("days_available") or ["Mon","Wed","Fri","Sun"]
    injuries = [str(x).lower() for x in (profile.get("injuries") or [])]
    z2 = [120,140]  # si no hay wearable

    seed = _week_seed(profile)
    random.seed(seed)

    # Equipo → filtrar candidatos
    ex_by_eq = _filter_by_equipment(ex_all, equipment)

    # Lesiones → excluir patrones/tags problemáticos y marcar preferencia low-impact
    inj_keys = _detect_injury_keys(injuries)
    ex_after_inj, prefer_low = _filter_by_injuries(ex_by_eq, inj_keys)

    # Template de la semana
    template = _split_template(len(days))

    sessions = []
    for idx, d in enumerate(days):
        kind = template[idx] if idx < len(template) else "full"

        if kind == "cardio":
            cond = _conditioning_block(goal, exp, z2=z2, seed=seed+idx)
            sess = {
                "day": d, "type": "Cardio",
                "warmup": _warmup_block(inj_keys, mobility, seed+idx),
                "main_lifts": [],
                "accessories": [],
                "core": [],
                "conditioning": cond,
                "notes": ["Mantén conversación (Z2) o RPE 8 en intervalos; técnica de carrera/cadencia si aplicable."],
                "progression": "Incrementa +5’ Z2 cada 2 semanas o +2 repeticiones por serie de intervalos."
            }
            sessions.append(sess)
            continue

        # Fuerza/mixto
        main_lifts, core, progression = _build_strength_day(kind, ex_after_inj, exp, prefer_low, equipment, seed=seed+idx)
        sess = {
            "day": d, "type": "Strength" if kind!="full" else "Full Body",
            "warmup": _warmup_block(inj_keys, mobility, seed+idx),
            "main_lifts": main_lifts,
            "accessories": [m for m in main_lifts[3:5]] if len(main_lifts) > 3 else [],
            "core": [core],
            "conditioning": _conditioning_block(goal, exp, z2=z2, seed=seed+idx) if goal in ("fat_loss","recomp","maintain") else None,
            "notes": ["Respeta rangos de RPE y descanso indicado. Prioriza técnica consistente."],
            "progression": progression
        }

        # Inyecciones específicas por lesión (añade alternativas seguras)
        for k in inj_keys:
            for alt in INJURY_RULES[k].get("alt_add", []):
                # Evita duplicados si ya existe un movimiento similar
                if not any(alt["name"].split(" (")[0] in ml["name"] for ml in sess["main_lifts"]):
                    sess["accessories"].append(alt)

        sessions.append(sess)

    return {"duration_weeks": 1, "sessions": sessions}

# -------------------------------
# Handler principal
# -------------------------------
def main(event, _context):
    """
    Compatible con AgentCore:
    - event["requestBody"] (primitive OpenAPI)
    - o event["input"] / event (Lambda primitive)
    """
    body = event.get("requestBody") or event.get("input") or event
    if isinstance(body, str):
        body = json.loads(body)

    profile = body["profile"]

    # Nutrición
    kcal = _mifflin_kcal(profile["sex"], profile["age"], profile["height_cm"], profile["weight_kg"],
                         profile.get("goal","maintain"), profile.get("days_available",[]))
    macros = _macro_targets(kcal, profile["weight_kg"])

    # Plan
    plan = _build_plan(profile)

    # Notas generales (seguridad/adhesión)
    notes = [
        "Hidrátate ~35 ml/kg/día.",
        "Post-entreno: 25–35 g de proteína dentro de 1–2 h.",
        "Si hay dolor articular, reduce ROM/carga o cambia al ejercicio alternativo indicado.",
        "Semana 4 (opcional): deload reduciendo volumen al 60–70%."
    ]

    return {
        "plan": plan,
        "nutrition": {
            "target_kcal": macros["kcal"],
            "macro_split": {
                "protein_g": macros["protein_g"],
                "carbs_g":   macros["carbs_g"],
                "fat_g":     macros["fat_g"]
            },
            "notes": notes
        }
    }
