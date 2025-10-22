import os
import json
import time
import requests
import pandas as pd
import streamlit as st
from datetime import datetime, date, timedelta
import plotly.graph_objects as go
from plotly.subplots import make_subplots

# --------------------------------
# Config & constants
# --------------------------------
DEFAULT_API_URL = os.getenv("ORCHESTRATOR_URL", "http://localhost:8000/orchestrator/plan")

st.set_page_config(
    page_title="AI Fitness & Food Coach",
    page_icon="🏋️‍♂️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Minimal custom CSS
st.markdown("""
<style>
.block-container { padding-top: 1.2rem; padding-bottom: 1.2rem; }
.sidebar .block-container { padding-top: 1rem; }
.badge { border-radius: 0.5rem; padding: 0.15rem 0.5rem; font-size: 0.8rem; }
.badge.near { background: #ffe8e6; color: #b71c1c; border: 1px solid #ffcdd2; }
.badge.wait { background: #fff8e1; color: #8d6e63; border: 1px solid #ffe0b2; }
.badge.ok { background: #e8f5e9; color: #1b5e20; border: 1px solid #c8e6c9; }
.small { font-size: 0.85rem; color: #666; }
table td, table th { vertical-align: middle !important; }
</style>
""", unsafe_allow_html=True)

# ---------- helpers ----------
def fmt_currency(eur: float) -> str:
    try:
        return f"{eur:,.2f} €".replace(",", "X").replace(".", ",").replace("X", ".")
    except Exception:
        return f"{eur} €"

def days_to(date_str: str):
    if not date_str:
        return None
    try:
        d = datetime.strptime(date_str, "%Y-%m-%d").date()
        return (d - date.today()).days
    except Exception:
        return None

def expiry_badge(dleft):
    if dleft is None:
        return '<span class="badge ok">✓ stable</span>'
    if dleft <= 2:
        return f'<span class="badge near">🔥 {dleft}d</span>'
    if dleft <= 5:
        return f'<span class="badge wait">⏳ {dleft}d</span>'
    return '<span class="badge ok">✓</span>'

def ensure_list(x):
    return x if isinstance(x, list) else []

def calc_baseline(cost: float) -> float:
    return round(cost * 1.15, 2)

def health_check(url: str):
    base = url.split("/orchestrator/plan")[0]
    health = f"{base}/healthz"
    try:
        r = requests.get(health, timeout=3)
        if r.ok:
            return True, "OK"
        return False, f"HTTP {r.status_code}"
    except Exception as e:
        return False, str(e)

# --------------------------------
# Sidebar (Config + Presets + Profile save/load)
# --------------------------------
st.sidebar.title("⚙️ Settings")
api_url = st.sidebar.text_input("Orchestrator URL", value=DEFAULT_API_URL, help="POST endpoint of the orchestrator")
healthy, hmsg = health_check(api_url)
st.sidebar.markdown(f"**Backend status:** {'🟢' if healthy else '🔴'} {hmsg}")

st.sidebar.markdown("---")
st.sidebar.subheader("⚡ Demo presets")
preset = st.sidebar.radio(
    "Choose preset",
    ["None", "💧 Fat loss (€45)", "🥦 Veggie (no gear)", "🏋️‍♀️ Gain (intermediate, 5d)"]
)

st.sidebar.markdown("---")
st.sidebar.subheader("💾 Profile")
uploaded = st.sidebar.file_uploader("Load profile (JSON)", type=["json"])
if uploaded:
    try:
        st.session_state["last_profile"] = json.load(uploaded)
        st.sidebar.success("Profile loaded into the form")
    except Exception as e:
        st.sidebar.error(f"Invalid JSON: {e}")

save_profile_btn = st.sidebar.button("Save current profile")
if save_profile_btn and "last_profile" in st.session_state:
    st.sidebar.download_button(
        "⬇️ Download profile.json",
        data=json.dumps(st.session_state["last_profile"], ensure_ascii=False, indent=2),
        file_name="profile.json",
        mime="application/json",
        use_container_width=True
    )
elif save_profile_btn:
    st.sidebar.info("Generate/edit a profile in the form first.")

st.sidebar.caption("Tip: use €45/week and goal *fat_loss* to showcase savings and near-expiry.")

# --------------------------------
# Header
# --------------------------------
left, _, right = st.columns([0.7, 0.15, 0.15])
with left:
    st.title("🏋️‍♂️ AI Fitness & Food Coach")
    st.caption("Multi-agent: Orchestrator + Exercises Planner (RAG) + Food Agent. 7-day plan, macros, optimized basket, near-expiry & savings.")
with right:
    if st.button("↻ Check backend", use_container_width=True):
        healthy, hmsg = health_check(api_url)
        st.sidebar.markdown(f"**Backend status:** {'🟢' if healthy else '🔴'} {hmsg}")
        st.toast("Backend checked")

# --------------------------------
# Presets
# --------------------------------
def preset_values(name: str):
    if name == "💧 Fat loss (€45)":
        return dict(
            age=29, sex="male", height=178, weight=83.5, goal="fat_loss",
            exp="beginner", city="Barcelona", budget=45,
            days=["Mon","Wed","Fri","Sun"],
            prefs=[], excl=[], inj="left_ankle",
            ex_free=(
                "I like trail running on weekdays and 2 strength sessions. "
                "Mornings preferred. I also enjoy paddle on weekends."
            )
        )
    if name == "🥦 Veggie (no gear)":
        return dict(
            age=31, sex="female", height=165, weight=62.0, goal="maintain",
            exp="intermediate", city="Madrid", budget=40,
            days=["Mon","Tue","Thu","Sat"],
            prefs=["veggie","high_protein"], excl=["fish","shellfish"], inj="",
            ex_free=("Gentle activities and some cycling. Prefer afternoons. No shoulder-intense work.")
        )
    if name == "🏋️‍♀️ Gain (intermediate, 5d)":
        return dict(
            age=27, sex="female", height=170, weight=58.0, goal="gain",
            exp="intermediate", city="Valencia", budget=55,
            days=["Mon","Tue","Thu","Fri","Sun"],
            prefs=["high_protein"], excl=[], inj="",
            ex_free=("Prioritize strength (full-body and push/pull) and a bit of easy running.")
        )
    return None

preset_vals = preset_values(preset)

# --------------------------------
# Profile form (with presets) — ENGLISH & single free-text preferences
# --------------------------------
with st.form("profile_form"):
    c1, c2, c3 = st.columns(3)
    with c1:
        age = st.number_input("Age", min_value=16, max_value=90,
                              value=(int(preset_vals["age"]) if preset_vals else 29), step=1)
        sex = st.selectbox("Sex", ["male", "female"],
                           index=(0 if not preset_vals else (0 if preset_vals["sex"]=="male" else 1)))
        height = st.number_input("Height (cm)", min_value=120, max_value=220,
                                 value=(int(preset_vals["height"]) if preset_vals else 178), step=1)
    with c2:
        weight = st.number_input("Weight (kg)", min_value=35.0, max_value=200.0,
                                 value=(float(preset_vals["weight"]) if preset_vals else 83.5), step=0.1)
        goal = st.selectbox("Goal", ["fat_loss", "maintain", "gain", "recomp"],
                            index=(["fat_loss","maintain","gain","recomp"].index(preset_vals["goal"]) if preset_vals else 0))
        exp = st.selectbox("Experience", ["beginner", "intermediate", "advanced"],
                           index=(["beginner","intermediate","advanced"].index(preset_vals["exp"]) if preset_vals else 0))
    with c3:
        city = st.text_input("City", (preset_vals["city"] if preset_vals else "Barcelona"))
        budget = st.number_input("Budget €/week", min_value=10, max_value=300,
                                 value=(int(preset_vals["budget"]) if preset_vals else 45), step=1)
        days = st.multiselect("Available days",
                              ["Mon","Tue","Wed","Thu","Fri","Sat","Sun"],
                              default=(preset_vals["days"] if preset_vals else ["Mon","Wed","Fri","Sun"]))

    st.markdown("### 🥗 Diet")
    c4, c5 = st.columns(2)
    with c4:
        prefs = st.multiselect("Preferences", ["mediterranean","high_protein","low_fat","veggie","dairy_free"],
                               default=(preset_vals["prefs"] if preset_vals else []))
        inj = st.text_input("Injuries (comma-separated)", (preset_vals["inj"] if preset_vals else ""))
    with c5:
        excl = st.multiselect("Exclusions", ["gluten","lactose","nuts","eggs","fish","shellfish"],
                              default=(preset_vals["excl"] if preset_vals else []))
        # REMOVED: equipment multiselect (per request)

    st.markdown("### 🏃 Training preferences (free text)")
    st.caption("Describe anything relevant: preferred time (morning/evening), sports you enjoy, indoor/outdoor, intensity, social/solo, etc.")
    ex_free = st.text_area(
        "What do you like? Any context?",
        (preset_vals["ex_free"] if preset_vals else "I like morning trail runs, paddle on weekends, and 2 strength sessions.")
    )

    submitted = st.form_submit_button("🚀 Generate plan", use_container_width=True)

# --------------------------------
# Call Orchestrator
# --------------------------------
if submitted:
    payload = {
        "user_id": "demo-user",
        "age": int(age), "sex": sex, "height_cm": int(height), "weight_kg": float(weight),
        "goal": goal, "experience": exp, "days_available": days,
        "injuries": [s.strip() for s in inj.split(",") if s.strip()],
        "diet": {"preferences": prefs, "exclusions": excl, "budget_eur_per_week": int(budget)},
        "wearable_data": {"max_hr": 200, "zones": {"z2": [120, 140]}},
        "location": city,
        "exercise_prefs": {"free_text": ex_free}
    }
    st.session_state["last_profile"] = payload
    with st.spinner("Generating plan…"):
        try:
            t0 = time.time()
            resp = requests.post(api_url, json=payload, timeout=30)
            latency = int((time.time() - t0) * 1000)
            resp.raise_for_status()
            st.session_state["result"] = resp.json()
            st.session_state["result_latency_ms"] = latency
            st.toast(f"Plan generated in {latency} ms ✅")
        except Exception as e:
            st.error(f"Error calling Orchestrator: {e}")

result = st.session_state.get("result")
lat = st.session_state.get("result_latency_ms")

if not result:
    st.info("💡 Fill the form and click **Generate plan**. You'll see the 7-day plan, macros, and (if connected) the optimized basket.")
    st.stop()

# --------------------------------
# Top KPIs
# --------------------------------
mac = result.get("macros", {}) or {}
basket = result.get("basket", {}) or {}
impact = result.get("impact", {}) or {}
warnings = ensure_list(result.get("warnings"))

weekly_cost = basket.get("weekly_cost_eur", 0.0) or 0.0
sust = basket.get("sustainability_score", 0.0) or 0.0
sust_emoji = "♻️" if sust >= 0.8 else ("🌿" if sust >= 0.6 else "🌱")

c1, c2, c3, c4, c5, c6 = st.columns(6)
c1.metric("Kcal / day", mac.get("kcal", "—"))
c2.metric("Protein", f'{mac.get("protein_g", "—")} g')
c3.metric("Carbs", f'{mac.get("carbs_g", "—")} g')
c4.metric("Fat", f'{mac.get("fat_g", "—")} g')
c5.metric("Latency", f"{lat or 0} ms")
c6.metric("Sustainability", f"{sust_emoji} {int(round(sust*100))}%")

if warnings:
    st.warning(" | ".join(warnings))

st.markdown("---")

# --------------------------------
# Tabs (Calendar first)
# --------------------------------
tab_calendar, tab_plan, tab_basket, tab_meals, tab_nutri, tab_export, tab_json = st.tabs(
    ["🗓️ Calendar", "📅 Training", "🛒 Basket", "🍽️ Daily plan", "📊 Macros & Coverage", "📤 Export", "🧾 JSON"]
)

# ---- Pretty Weekly Matrix (days as columns, hours descending) ----
from math import floor

DAYS = ["Mon","Tue","Wed","Thu","Fri","Sat","Sun"]
DAY_TO_X = {d:i for i,d in enumerate(DAYS)}

def _time_to_hour_float(hhmm: str) -> float:
    hh, mm = (hhmm or "18:00").split(":")
    return int(hh) + int(mm)/60.0

def _truncate_label(s: str, max_len: int = 22) -> str:
    s = s or ""
    return (s[:max_len-1] + "…") if len(s) > max_len else s

def render_calendar_matrix(calendar: list, hour_start: int = 6, hour_end: int = 24):
    """
    x: 0..6 (centros de columnas Mon..Sun)
    y: horas de 'hour_start' (arriba) a 'hour_end' (abajo)  -> eje Y invertido
    """
    fig = go.Figure()

    # --- Fondo: grid horario (1h) + guías 30' ---
    # líneas horizontales (1h)
    for h in range(hour_start, hour_end + 1):
        fig.add_shape(
            type="line",
            x0=-0.5, x1=6.5,
            y0=h, y1=h,
            line=dict(width=1, color="rgba(160,160,160,0.18)")
        )
    # semihoras
    for h in [x + 0.5 for x in range(hour_start, hour_end)]:
        fig.add_shape(
            type="line",
            x0=-0.5, x1=6.5,
            y0=h, y1=h,
            line=dict(width=1, color="rgba(160,160,160,0.08)")
        )
    # límites de columnas (entre días)
    for x in range(-1, 7):
        fig.add_shape(
            type="line",
            x0=x + 0.5, x1=x + 0.5,
            y0=hour_start, y1=hour_end,
            line=dict(width=1, color="rgba(160,160,160,0.18)")
        )

    block_shapes = []
    hover_points = []

    def add_block(day_label, start_h, end_h, title, subtitle, kind):
        x_center = DAY_TO_X.get(day_label, 0)  # centro exacto de la columna
        col_half_width = 0.45                  # ancho del bloque dentro de la columna
        x0, x1 = x_center - col_half_width, x_center + col_half_width
        y0, y1 = start_h, end_h

        # colores
        if kind == "Training":
            fill = "rgba(66, 135, 245, 0.55)"
            line = "rgba(66, 135, 245, 0.95)"
        else:
            fill = "rgba(40, 167, 69, 0.45)"
            line = "rgba(40, 167, 69, 0.95)"

        # rectángulo
        block_shapes.append(dict(
            type="rect", x0=x0, x1=x1, y0=y0, y1=y1,
            line=dict(color=line, width=1.5),
            fillcolor=fill, layer="above"
        ))

        # etiqueta centrada
        fig.add_annotation(
            x=x_center, y=(y0 + y1)/2,
            text=_truncate_label(title),
            showarrow=False, font=dict(size=12), align="center"
        )

        # punto invisible para hover (listas, no escalares)
        start_txt = f"{floor((y0%24))}:{str(int((y0%1)*60)).zfill(2)}"
        end_txt   = f"{floor((y1%24))}:{str(int((y1%1)*60)).zfill(2)}"
        hover_points.append(dict(
            x=[x_center], y=[(y0 + y1)/2],
            name=kind, text=[title],
            customdata=[[subtitle, f"Start: {start_txt}", f"End: {end_txt}", day_label]],
            mode="markers",
            marker=dict(size=12, opacity=0),
            hovertemplate="<b>%{text}</b><br>%{customdata[0]}<br>%{customdata[1]} • %{customdata[2]}<br>%{customdata[3]}<extra></extra>",
        ))

    # --- Bloques desde el JSON ---
    for row in (calendar or []):
        day = row.get("day", "Mon")
        # Training
        t = row.get("train")
        if t:
            start = _time_to_hour_float(t.get("time", "18:00"))
            end   = start + (int(t.get("duration_min", 45)) / 60.0)
            ttl = f"{t.get('name','Session')} ({t.get('modality','')})"
            sub = f"Duration: {int(t.get('duration_min',45))} min"
            add_block(day, start, end, ttl, sub, "Training")
        # Meals (45')
        for m in row.get("meals", []):
            start = _time_to_hour_float(m.get("time", "13:00"))
            end   = start + 0.75
            ttl = m.get("name", "Meal")
            sub = f"{m.get('kcal','?')} kcal"
            add_block(day, start, end, ttl, sub, "Meal")

    # Añadimos rectángulos y puntos de hover
    for shp in block_shapes:
        fig.add_shape(**shp)
    for hp in hover_points:
        fig.add_trace(go.Scatter(**hp))

    # Layout (ejes perfectamente alineados)
    fig.update_layout(
        height=900,
        margin=dict(l=10, r=10, t=10, b=10),
        showlegend=False,
        # Eje X: 7 columnas centradas en 0..6, grid vertical exacta a enteros
        xaxis=dict(
            type="linear",
            range=[-0.5, 6.5],
            tickmode="array",
            tickvals=list(range(7)),
            ticktext=DAYS,
            tick0=0, dtick=1,
            showgrid=True, gridcolor="rgba(160,160,160,0.10)",
            zeroline=False, fixedrange=False
        ),
        # Eje Y: invertido (06:00 arriba → 24:00 abajo)
        yaxis=dict(
            autorange="reversed",               # ← clave
            range=[hour_start, hour_end],
            tickmode="array",
            tickvals=list(range(hour_start, hour_end + 1)),
            ticktext=[f"{str(h).zfill(2)}:00" for h in range(hour_start, hour_end + 1)],
            tick0=hour_start, dtick=1,
            showgrid=False, zeroline=False, fixedrange=False
        ),
    )

    st.caption("💡 Tip: zoom/scroll vertical para navegar horas; hover sobre bloques para ver el detalle completo.")
    st.plotly_chart(fig, use_container_width=True, config={"scrollZoom": True})

# --- Tab Calendar ---
with tab_calendar:
    st.subheader("Weekly calendar")
    calendar = result.get("calendar", [])
    if not calendar:
        st.info("No calendar yet — generate a plan.")
    else:
        render_calendar_matrix(calendar, hour_start=6, hour_end=24)

# --- Tab Training ---
with tab_plan:

    st.subheader("7-day training plan")
    base_plan = (result.get("plan") or {})
    sessions = base_plan.get("sessions", [])
    order = {"Mon":1,"Tue":2,"Wed":3,"Thu":4,"Fri":5,"Sat":6,"Sun":7}
    sessions = sorted(sessions, key=lambda s: order.get(s.get("day","Mon"), 99))

    # Display agent_text and exercise_pool from exercises service response if present
    agent_text = result.get("agent_text")
    exercise_pool = result.get("exercise_pool", [])
    if agent_text:
        st.markdown("#### AI Exercise Recommendations")
        st.info(agent_text)
    if exercise_pool:
        st.markdown("#### Exercise Pool (RAG)")
        for ex in exercise_pool:
            st.write(f"- **{ex.get('name','?')}** · {ex.get('modality','?')} · {ex.get('duration_min','?')} min · {ex.get('intensity','?')}")
    else:
        st.info("No exercise pool available (needs Exercise Agent). Showing full orchestrator response below:")
        st.json(result, expanded=True)


    # Structured sessions (from orchestrator/exercises)
    if sessions:
        fig = make_subplots(rows=1, cols=len(sessions), specs=[[{"type": "domain"}]*len(sessions)] )
        for i, s in enumerate(sessions, start=1):
            blocks = s.get("blocks") or s.get("main_lifts") or []
            cond = s.get("conditioning", {}) or {}
            strength = len(blocks) * 10
            cardio = cond.get("duration_min", 0)
            data = [strength or 1, cardio or 1]
            labels = ["Strength", "Cardio"]
            fig.add_trace(go.Pie(labels=labels, values=data, hole=0.6, showlegend=False), row=1, col=i)
            fig.layout.annotations += (dict(text=s.get("day","?"), x=(i-0.5)/len(sessions), y=0.5, showarrow=False),)
        fig.update_layout(height=260, margin=dict(l=20,r=20,t=10,b=10))
        st.plotly_chart(fig, use_container_width=True)

    for s in sessions:
        with st.expander(f'{s.get("day","?")} — {s.get("type","Session")}'):
            blocks = s.get("blocks") or s.get("main_lifts") or []
            for b in blocks:
                sets = b.get("sets","-"); reps = b.get("reps", b.get("time_sec", "-"))
                rpe = b.get("RPE","-")
                st.write(f"- {b.get('name','?')} — {sets}×{reps} (RPE {rpe})")
            cond = s.get("conditioning")
            if cond:
                hr = cond.get("target_hr")
                hr_txt = f'HR {hr[0]}–{hr[1]} bpm' if hr else ""
                st.write(f"**Conditioning** · {cond.get('type')} · {cond.get('duration_min')}’ {hr_txt}")
            if s.get("progression"):
                st.caption(f"Progression: {s['progression']}")

    # RAG sessions (if attached by Orchestrator)
    rag_sessions = base_plan.get("rag_sessions", [])
    if rag_sessions:
        st.markdown("#### Sessions suggested from preferences (RAG)")
        rag_sessions = sorted(rag_sessions, key=lambda s: order.get(s.get("day","Mon"), 99))
        for s in rag_sessions:
            st.write(f"- **{s['day']}** · {s['name']} · {s['duration_min']}’ · *{s['modality']} / {s.get('intensity','')}*")
        if base_plan.get("rag_notes"):
            st.caption("RAG notes: " + " | ".join(base_plan.get("rag_notes", [])))

# --- Tab Macros & Coverage ---
with tab_nutri:
    st.subheader("Daily macro targets")
    colL, colR = st.columns([0.5, 0.5])
    with colL:
        kcal = mac.get("kcal", 0) or 1
        p = mac.get("protein_g", 0) * 4
        c = mac.get("carbs_g", 0) * 4
        f = mac.get("fat_g", 0) * 9
        vals = [p, c, f]
        labels = ["Protein (kcal)", "Carbohydrates (kcal)", "Fats (kcal)"]
        fig_m = go.Figure(data=[go.Pie(labels=labels, values=vals, hole=0.55)])
        fig_m.update_layout(title="kcal distribution by macro", margin=dict(l=15,r=15,t=50,b=15))
        st.plotly_chart(fig_m, use_container_width=True)
    with colR:
        st.write("Weekly coverage (if basket present):")
        coverage = basket.get("coverage", {"protein_pct":0, "carb_pct":0, "fat_pct":0})
        fig_cov = go.Figure()
        for name, val in [("Protein", coverage.get("protein_pct",0)),
                          ("Carbs", coverage.get("carb_pct",0)),
                          ("Fats", coverage.get("fat_pct",0))]:
            pct = max(0, min(1, val)) * 100
            fig_cov.add_trace(go.Indicator(
                mode="gauge+number",
                value=pct,
                title={"text": name},
                gauge={"axis":{"range":[0,110]}, "bar":{"thickness":0.5}},
                domain={"row":0, "column":0}
            ))
        fig_cov.update_layout(grid={"rows":1, "columns":1}, height=300, margin=dict(l=20,r=20,t=20,b=20))
        st.plotly_chart(fig_cov, use_container_width=True)

    st.markdown("### Weekly savings")
    baseline = calc_baseline(weekly_cost)
    fig_cost = go.Figure()
    fig_cost.add_bar(name="Baseline (est.)", x=["Cost"], y=[baseline])
    fig_cost.add_bar(name="Optimized", x=["Cost"], y=[weekly_cost])
    fig_cost.update_layout(barmode="group", yaxis_title="€", margin=dict(l=15,r=15,t=40,b=20))
    st.plotly_chart(fig_cost, use_container_width=True)
    st.info(f"**Estimated savings:** {fmt_currency(baseline - weekly_cost)}")

# --- Tab Basket ---
with tab_basket:
    st.subheader("Basket (7 days)")
    items = basket.get("basket", [])
    if not items:
        st.info("No Food Agent connected yet or empty response.")
    else:
        df = pd.DataFrame(items)
        if "near_expiry_date" not in df.columns:
            df["near_expiry_date"] = None
        df["days_to_expiry"] = df["near_expiry_date"].apply(days_to)
        df.insert(2, "expiry", df["days_to_expiry"].apply(expiry_badge))
        df["total_€"] = (df["price_eur"] * df["qty"]).round(2)
        cols = ["name","expiry","qty","unit","price_eur","total_€","near_expiry_date","product_id"]
        show_cols = [c for c in cols if c in df.columns]
        st.dataframe(
            df[show_cols],
            use_container_width=True,
            hide_index=True,
            column_config={
                "name": "Product",
                "expiry": st.column_config.Column("Expiry", width="small"),
                "qty": "Qty",
                "unit": "Unit",
                "price_eur": "€/unit",
                "total_€": "Total",
                "near_expiry_date": "Expiry date",
                "product_id": "ID"
            }
        )
        st.markdown(f"**Weekly cost:** {fmt_currency(weekly_cost)}")

# --- Tab Daily plan ---
with tab_meals:
    st.subheader("What to eat each day")
    plan = basket.get("daily_meal_plan", [])
    if not plan:
        st.info("No daily plan yet (needs Food Agent).")
    else:
        order = {"Mon":1,"Tue":2,"Wed":3,"Thu":4,"Fri":5,"Sat":6,"Sun":7}
        plan = sorted(plan, key=lambda d: order.get(d.get("day","Mon"), 99))
        for d in plan:
            with st.expander(d.get("day","?")):
                for meal in ensure_list(d.get("meals")):
                    st.write(f"**{meal.get('name','Meal')}**")
                    for it in ensure_list(meal.get("items")):
                        nm = it.get("name") or it.get("product_id","item")
                        qty = it.get("qty")
                        unit = it.get("unit","")
                        st.write(f"- {nm}: {qty} {unit}")

# --- Tab Export ---
with tab_export:
    st.subheader("Export")
    # JSON
    plan_json = json.dumps(result, ensure_ascii=False, indent=2)
    st.download_button("⬇️ Download plan JSON", data=plan_json,
                       file_name="plan_result.json", mime="application/json",
                       use_container_width=True)
    # Basket CSV (if any)
    if basket.get("basket"):
        dfb = pd.DataFrame(basket["basket"])
        csv = dfb.to_csv(index=False).encode("utf-8")
        st.download_button("⬇️ Download basket (CSV)", data=csv,
                           file_name="basket.csv", mime="text/csv",
                           use_container_width=True)
    else:
        st.info("No basket available (needs Food Agent).")

# --- Tab JSON ---
with tab_json:
    st.subheader("Orchestrator response (JSON)")
    st.json(result, expanded=False)

st.markdown("---")
st.caption("© Hackathon — AI Fitness & Food Coach · Streamlit + Plotly · Orchestrator-ready (EN UI, free-text prefs)")
