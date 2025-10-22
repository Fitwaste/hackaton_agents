# frontend/app.py - OPTIMIZADO PARA MOCKS

import os
import json
import time
import requests
import pandas as pd
import streamlit as st
from datetime import datetime, date, timedelta
import plotly.graph_objects as go
from plotly.subplots import make_subplots

# ================================
# CONFIG & CONSTANTS
# ================================
DEFAULT_API_URL = os.getenv("ORCHESTRATOR_URL", "http://localhost:8000/api/orchestrator/plan")

st.set_page_config(
    page_title="AI Fitness & Food Coach",
    page_icon="🏋️‍♂️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# CSS
st.markdown("""
<style>
.block-container { padding-top: 1.2rem; padding-bottom: 1.2rem; }
.sidebar .block-container { padding-top: 1rem; }
.badge { border-radius: 0.5rem; padding: 0.15rem 0.5rem; font-size: 0.8rem; font-weight: 600; }
.badge.near { background: #ffe8e6; color: #b71c1c; border: 1px solid #ffcdd2; }
.badge.wait { background: #fff8e1; color: #f57c00; border: 1px solid #ffe0b2; }
.badge.ok { background: #e8f5e9; color: #1b5e20; border: 1px solid #c8e6c9; }
</style>
""", unsafe_allow_html=True)

# ================================
# HELPERS
# ================================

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
        return '<span class="badge ok">✓ fresh</span>'
    if dleft <= 2:
        return f'<span class="badge near">🔥 {dleft}d</span>'
    if dleft <= 5:
        return f'<span class="badge wait">⚡ {dleft}d</span>'
    return '<span class="badge ok">✓</span>'

def ensure_list(x):
    return x if isinstance(x, list) else []

def health_check(url: str):
    base = url.split("/api/orchestrator/plan")[0]
    if not base.endswith("/api"):
        base = base + "/api"
    health = f"{base}/healthz"
    try:
        r = requests.get(health, timeout=5)
        if r.ok:
            return True, "✅ OK", r.json()
        return False, f"⚠️ HTTP {r.status_code}", {}
    except requests.Timeout:
        return False, "⏱️ Timeout", {}
    except Exception as e:
        return False, f"❌ {str(e)[:50]}", {}

# ================================
# SIDEBAR
# ================================

st.sidebar.title("⚙️ Settings")
api_url = st.sidebar.text_input("Orchestrator URL", value=DEFAULT_API_URL)

# Health check con detalles
with st.sidebar.expander("🔍 Backend Status", expanded=False):
    if st.button("Check Now", key="health_btn"):
        healthy, hmsg, health_data = health_check(api_url)
        st.markdown(f"**Status:** {hmsg}")
        if health_data:
            st.json(health_data, expanded=False)

st.sidebar.markdown("---")

# ================================
# PRESETS MEJORADOS
# ================================

st.sidebar.subheader("⚡ Quick Start Presets")

preset = st.sidebar.radio(
    "Choose a demo profile:",
    [
        "None",
        "💧 Fat Loss Pro (€45)",
        "🥦 Veggie Enthusiast",
        "🏋️‍♀️ Muscle Gain (5 days)",
        "🏃 Marathon Runner"
    ],
    help="Pre-configured profiles to test different scenarios"
)

def preset_values(name: str):
    """Perfiles optimizados para mostrar todas las features del mock"""
    
    if name == "💧 Fat Loss Pro (€45)":
        return dict(
            age=29, 
            sex="male", 
            height=178, 
            weight=83.5, 
            goal="fat_loss",
            exp="beginner", 
            city="Barcelona", 
            budget=45,
            days=["Mon","Wed","Fri","Sun"],  # 4 días
            prefs=[], 
            excl=[], 
            inj="left_ankle",
            ex_free=(
                "I like morning trail runs on weekdays and 2 strength sessions per week. "
                "Mornings are my preferred time. I also enjoy paddle on weekends for fun. "
                "Focus on fat loss with sustainable cardio."
            )
        )
    
    elif name == "🥦 Veggie Enthusiast":
        return dict(
            age=31, 
            sex="female", 
            height=165, 
            weight=62.0, 
            goal="maintain",
            exp="intermediate", 
            city="Madrid", 
            budget=40,
            days=["Mon","Tue","Thu","Sat"],  # 4 días
            prefs=["veggie","high_protein"], 
            excl=["fish","shellfish","eggs"], 
            inj="",
            ex_free=(
                "Prefer gentle activities like yoga and cycling. "
                "Afternoons work best for me. No shoulder-intensive work due to past injury. "
                "Plant-based nutrition is a priority."
            )
        )
    
    elif name == "🏋️‍♀️ Muscle Gain (5 days)":
        return dict(
            age=27, 
            sex="female", 
            height=170, 
            weight=58.0, 
            goal="gain",
            exp="intermediate", 
            city="Valencia", 
            budget=55,
            days=["Mon","Tue","Wed","Fri","Sun"],  # 5 días
            prefs=["high_protein"], 
            excl=[], 
            inj="",
            ex_free=(
                "Prioritize strength training with full-body and push/pull splits. "
                "I can train both mornings and evenings. "
                "Add some easy running for cardio. Focus on progressive overload."
            )
        )
    
    elif name == "🏃 Marathon Runner":
        return dict(
            age=35, 
            sex="male", 
            height=175, 
            weight=68.0, 
            goal="maintain",
            exp="advanced", 
            city="Valencia", 
            budget=50,
            days=["Mon","Tue","Wed","Thu","Sat","Sun"],  # 6 días
            prefs=["high_protein", "mediterranean"], 
            excl=[], 
            inj="",
            ex_free=(
                "Training for marathon in 3 months. Need mix of long runs, intervals, and tempo runs. "
                "Morning training preferred. Include 1-2 strength sessions for injury prevention. "
                "High mileage weeks (60-80km)."
            )
        )
    
    return None

preset_vals = preset_values(preset)

# ================================
# PROFILE MANAGEMENT
# ================================

st.sidebar.markdown("---")
st.sidebar.subheader("💾 Profile Management")

uploaded = st.sidebar.file_uploader("📁 Load profile (JSON)", type=["json"])
if uploaded:
    try:
        loaded_profile = json.load(uploaded)
        st.session_state["loaded_profile"] = loaded_profile
        st.sidebar.success("✅ Profile loaded!")
    except Exception as e:
        st.sidebar.error(f"❌ Invalid JSON: {e}")

if st.sidebar.button("💾 Save Current Profile"):
    if "last_profile" in st.session_state:
        profile_json = json.dumps(st.session_state["last_profile"], ensure_ascii=False, indent=2)
        st.sidebar.download_button(
            "⬇️ Download profile.json",
            data=profile_json,
            file_name=f"profile_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
            mime="application/json",
            use_container_width=True
        )
    else:
        st.sidebar.info("Generate a plan first")

st.sidebar.caption("💡 Tip: Try '💧 Fat Loss Pro' to see near-expiry savings!")

# ================================
# HEADER
# ================================

col1, col2 = st.columns([0.8, 0.2])

with col1:
    st.title("🏋️‍♂️ AI Fitness & Food Coach")
    st.caption(
        "Multi-agent orchestration: Exercise Planner (RAG) + Food Optimizer + Scheduler. "
        "Personalized 7-day plans with smart meal planning & savings."
    )

with col2:
    if st.button("🔄 Refresh", use_container_width=True):
        st.rerun()

# ================================
# PROFILE FORM
# ================================

# Usar preset o valores cargados
if "loaded_profile" in st.session_state:
    preset_vals = st.session_state["loaded_profile"]
    st.info("📂 Using loaded profile")

with st.form("profile_form"):
    st.markdown("### 👤 Your Profile")
    
    c1, c2, c3 = st.columns(3)
    
    with c1:
        age = st.number_input(
            "Age", 
            min_value=16, 
            max_value=90,
            value=(int(preset_vals["age"]) if preset_vals else 29), 
            step=1
        )
        sex = st.selectbox(
            "Sex", 
            ["male", "female"],
            index=(0 if not preset_vals else (0 if preset_vals["sex"]=="male" else 1))
        )
        height = st.number_input(
            "Height (cm)", 
            min_value=120, 
            max_value=220,
            value=(int(preset_vals["height"]) if preset_vals else 178), 
            step=1
        )
    
    with c2:
        weight = st.number_input(
            "Weight (kg)", 
            min_value=35.0, 
            max_value=200.0,
            value=(float(preset_vals["weight"]) if preset_vals else 83.5), 
            step=0.1
        )
        goal = st.selectbox(
            "Goal", 
            ["fat_loss", "maintain", "gain", "recomp"],
            index=(["fat_loss","maintain","gain","recomp"].index(preset_vals["goal"]) if preset_vals else 0),
            help="fat_loss: -13% kcal | gain: +10% kcal | recomp: -3% kcal"
        )
        exp = st.selectbox(
            "Experience", 
            ["beginner", "intermediate", "advanced"],
            index=(["beginner","intermediate","advanced"].index(preset_vals["exp"]) if preset_vals else 0)
        )
    
    with c3:
        city = st.text_input(
            "City", 
            (preset_vals["city"] if preset_vals else "Barcelona")
        )
        budget = st.number_input(
            "Budget €/week", 
            min_value=20, 
            max_value=300,
            value=(int(preset_vals["budget"]) if preset_vals else 45), 
            step=5,
            help="Weekly grocery budget for meal planning"
        )
        days = st.multiselect(
            "Training Days",
            ["Mon","Tue","Wed","Thu","Fri","Sat","Sun"],
            default=(preset_vals["days"] if preset_vals else ["Mon","Wed","Fri","Sun"]),
            help="Days available for training"
        )
    
    st.markdown("---")
    st.markdown("### 🥗 Diet & Preferences")
    
    c4, c5 = st.columns(2)
    
    with c4:
        prefs = st.multiselect(
            "Diet Preferences", 
            ["mediterranean","high_protein","low_fat","veggie","dairy_free","paleo"],
            default=(preset_vals["prefs"] if preset_vals else []),
            help="Select all that apply"
        )
        inj = st.text_input(
            "Injuries (comma-separated)", 
            (preset_vals["inj"] if preset_vals else ""),
            help="e.g., left_knee, right_shoulder"
        )
    
    with c5:
        excl = st.multiselect(
            "Food Exclusions", 
            ["gluten","lactose","nuts","eggs","fish","shellfish","soy"],
            default=(preset_vals["excl"] if preset_vals else []),
            help="Allergies or dietary restrictions"
        )
    
    st.markdown("---")
    st.markdown("### 🏃 Training Preferences")
    st.caption("💡 Be specific! Mention preferred times (morning/evening), activities you enjoy, intensity, etc.")
    
    ex_free = st.text_area(
        "Describe your training preferences:",
        value=(preset_vals["ex_free"] if preset_vals else 
               "I like morning workouts, mix of strength and cardio. Prefer outdoor running when possible."),
        height=100,
        help="The AI will use this to personalize your exercise selection"
    )
    
    st.markdown("---")
    
    col_submit1, col_submit2 = st.columns([0.7, 0.3])
    
    with col_submit1:
        submitted = st.form_submit_button(
            "🚀 Generate My Plan", 
            use_container_width=True,
            type="primary"
        )
    
    with col_submit2:
        clear_btn = st.form_submit_button(
            "🗑️ Clear", 
            use_container_width=True
        )
        if clear_btn:
            if "result" in st.session_state:
                del st.session_state["result"]
            if "loaded_profile" in st.session_state:
                del st.session_state["loaded_profile"]
            st.rerun()

# ================================
# CALL ORCHESTRATOR
# ================================


if submitted:
    payload = {
        "user_id": "demo-user",
        "age": int(age),
        "sex": sex,
        "height_cm": int(height),
        "weight_kg": float(weight),
        "goal": goal,
        "experience": exp,
        "days_available": days,
        "injuries": [s.strip() for s in inj.split(",") if s.strip()],
        "diet": {
            "preferences": prefs,
            "exclusions": excl,
            "budget_eur_per_week": int(budget)
        },
        "wearable_data": {
            "max_hr": 200,
            "zones": {"z2": [120, 140]}
        },
        "location": city,
        "exercise_prefs": {"free_text": ex_free}
    }
    
    st.session_state["last_profile"] = payload
    
    with st.spinner("🔄 Generating your personalized plan..."):
        try:
            t0 = time.time()
            resp = requests.post(api_url, json=payload, timeout=120)
            latency = int((time.time() - t0) * 1000)
            resp.raise_for_status()
            
            result = resp.json()
            st.session_state["result"] = result
            st.session_state["result_latency_ms"] = latency
            
            # Check if mock mode
            is_mock = result.get("metadata", {}).get("mock_mode", False)
            
            if is_mock:
                st.toast(f"✅ Plan generated in {latency} ms (Demo Mode)", icon="🎭")
            else:
                st.toast(f"✅ Plan generated in {latency} ms", icon="✅")
                
        except requests.Timeout:
            st.error("⏱️ Request timed out. The backend might be slow or unavailable.")
        except requests.ConnectionError:
            st.error("🔌 Cannot connect to orchestrator. Check the URL and backend status.")
        except Exception as e:
            st.error(f"❌ Error: {str(e)}")

# ================================
# DISPLAY RESULTS
# ================================

result = st.session_state.get("result")
lat = st.session_state.get("result_latency_ms")

if not result:
    st.info(
        "👋 **Welcome!** Fill out the form above and click **Generate My Plan** to get started.\n\n"
        "💡 **Tip:** Try one of the presets in the sidebar for a quick demo!"
    )
    st.stop()

# ================================
# MOCK MODE BANNER
# ================================

metadata = result.get("metadata", {})
is_mock = metadata.get("mock_mode", False)


# ================================
# TOP KPIs
# ================================

mac = result.get("macros", {}) or {}
basket = result.get("basket", {}) or {}
impact = result.get("impact", {}) or {}
#warnings = ensure_list(result.get("warnings"))

weekly_cost = basket.get("weekly_cost_eur", 0.0) or 0.0
baseline_cost = impact.get("baseline_cost_eur", 0.0) or round(weekly_cost * 1.15, 2)
savings = impact.get("weekly_savings_eur", 0.0) or round(baseline_cost - weekly_cost, 2)
sust = basket.get("sustainability_score", 0.0) or 0.0
sust_emoji = "♻️" if sust >= 0.8 else ("🌿" if sust >= 0.6 else "🌱")

st.markdown("### 📊 Your Plan Summary")

c1, c2, c3, c4, c5, c6 = st.columns(6)

c1.metric(
    "Daily Calories",
    f"{mac.get('kcal', '—')}",
    help="Target daily caloric intake"
)
c2.metric(
    "Protein",
    f"{mac.get('protein_g', '—')}g",
    help="Daily protein target"
)
c3.metric(
    "Carbs",
    f"{mac.get('carbs_g', '—')}g",
    help="Daily carbohydrate target"
)
c4.metric(
    "Fat",
    f"{mac.get('fat_g', '—')}g",
    help="Daily fat target"
)
c5.metric(
    "Weekly Savings",
    fmt_currency(savings),
    delta=f"-{int((savings/baseline_cost)*100)}%" if baseline_cost > 0 else None,
    delta_color="normal",
    help="Money saved with near-expiry optimization"
)
c6.metric(
    "Sustainability",
    f"{int(round(sust*100))}%",
    delta=sust_emoji,
    help="Environmental impact score"
)

# Processing stats
c7, c8, c9 = st.columns(3)
c7.metric("Processing Time", f"{lat or 0} ms", help="Total orchestration time")
c8.metric("Training Days", len(result.get("calendar", [])), help="Days with planned activities")
c9.metric("Near-Expiry Items", impact.get("near_expiry_items", 0), help="Products expiring in ≤3 days")

# Warnings
#if warnings:
#    st.warning("⚠️ " + " | ".join(warnings))

st.markdown("---")

# ================================
# TABS
# ================================

tab_calendar, tab_training, tab_basket, tab_meals, tab_nutrition, tab_export, tab_debug = st.tabs([
    "📅 Weekly Calendar",
    "💪 Training Plan",
    "🛒 Shopping Basket",
    "🍽️ Daily Meals",
    "📊 Nutrition Analysis",
    "📤 Export",
    "🔍 Debug"
])

# ================================
# CALENDAR VISUALIZATION
# ================================

from math import floor

DAYS = ["Mon","Tue","Wed","Thu","Fri","Sat","Sun"]
DAY_TO_X = {d:i for i,d in enumerate(DAYS)}

def _time_to_hour_float(hhmm: str) -> float:
    try:
        hh, mm = (hhmm or "18:00").split(":")
        return int(hh) + int(mm)/60.0
    except:
        return 18.0

def _truncate_label(s: str, max_len: int = 22) -> str:
    s = s or ""
    return (s[:max_len-1] + "…") if len(s) > max_len else s

def render_calendar_matrix(calendar: list, hour_start: int = 6, hour_end: int = 24):
    """Renderiza calendario semanal tipo Gantt"""
    
    if not calendar:
        st.info("No calendar data available")
        return
    
    fig = go.Figure()
    
    # Grid background (1h + 30min lines)
    for h in range(hour_start, hour_end + 1):
        fig.add_shape(
            type="line",
            x0=-0.5, x1=6.5, y0=h, y1=h,
            line=dict(width=1, color="rgba(160,160,160,0.18)")
        )
    
    for h in [x + 0.5 for x in range(hour_start, hour_end)]:
        fig.add_shape(
            type="line",
            x0=-0.5, x1=6.5, y0=h, y1=h,
            line=dict(width=1, color="rgba(160,160,160,0.08)")
        )
    
    # Vertical day separators
    for x in range(-1, 7):
        fig.add_shape(
            type="line",
            x0=x + 0.5, x1=x + 0.5, y0=hour_start, y1=hour_end,
            line=dict(width=1, color="rgba(160,160,160,0.18)")
        )
    
    block_shapes = []
    hover_points = []
    
    def add_block(day_label, start_h, end_h, title, subtitle, kind):
        x_center = DAY_TO_X.get(day_label, 0)
        col_half_width = 0.45
        x0, x1 = x_center - col_half_width, x_center + col_half_width
        y0, y1 = start_h, end_h
        
        # Colors by type
        if kind == "Training":
            fill = "rgba(66, 135, 245, 0.65)"
            line = "rgba(66, 135, 245, 1)"
        elif kind == "Meal":
            fill = "rgba(40, 167, 69, 0.55)"
            line = "rgba(40, 167, 69, 1)"
        else:
            fill = "rgba(158, 158, 158, 0.45)"
            line = "rgba(158, 158, 158, 1)"
        
        # Rectangle
        block_shapes.append(dict(
            type="rect",
            x0=x0, x1=x1, y0=y0, y1=y1,
            line=dict(color=line, width=2),
            fillcolor=fill,
            layer="above"
        ))
        
        # Label
        fig.add_annotation(
            x=x_center,
            y=(y0 + y1)/2,
            text=_truncate_label(title),
            showarrow=False,
            font=dict(size=11, color="white" if kind == "Training" else "#333"),
            align="center"
        )
        
        # Hover info
        start_txt = f"{floor(y0%24):02d}:{int((y0%1)*60):02d}"
        end_txt = f"{floor(y1%24):02d}:{int((y1%1)*60):02d}"
        
        hover_points.append(dict(
            x=[x_center],
            y=[(y0 + y1)/2],
            name=kind,
            text=[title],
            customdata=[[subtitle, f"Start: {start_txt}", f"End: {end_txt}", day_label]],
            mode="markers",
            marker=dict(size=12, opacity=0),
            hovertemplate="<b>%{text}</b><br>%{customdata[0]}<br>%{customdata[1]} • %{customdata[2]}<br>%{customdata[3]}<extra></extra>",
        ))
    
    # Add blocks from calendar
    for row in calendar:
        day = row.get("day", "Mon")
        
        # Training
        t = row.get("train")
        if t:
            start = _time_to_hour_float(t.get("time", "18:00"))
            end = start + (int(t.get("duration_min", 45)) / 60.0)
            ttl = f"{t.get('name','Session')}"
            sub = f"{t.get('modality','')} • {int(t.get('duration_min',45))} min"
            add_block(day, start, end, ttl, sub, "Training")
        
        # Meals (45 min each)
        for m in row.get("meals", []):
            start = _time_to_hour_float(m.get("time", "13:00"))
            end = start + 0.75
            ttl = m.get("name", "Meal")
            sub = f"{m.get('kcal','?')} kcal"
            add_block(day, start, end, ttl, sub, "Meal")
    
    # Add shapes and traces
    for shp in block_shapes:
        fig.add_shape(**shp)
    for hp in hover_points:
        fig.add_trace(go.Scatter(**hp))
    
    # Layout
    fig.update_layout(
        height=900,
        margin=dict(l=10, r=10, t=30, b=10),
        showlegend=False,
        title="Weekly Schedule Overview",
        xaxis=dict(
            type="linear",
            range=[-0.5, 6.5],
            tickmode="array",
            tickvals=list(range(7)),
            ticktext=DAYS,
            tick0=0, dtick=1,
            showgrid=True,
            gridcolor="rgba(160,160,160,0.10)",
            zeroline=False,
            fixedrange=False
        ),
        yaxis=dict(
            autorange="reversed",
            range=[hour_start, hour_end],
            tickmode="array",
            tickvals=list(range(hour_start, hour_end + 1)),
            ticktext=[f"{h:02d}:00" for h in range(hour_start, hour_end + 1)],
            tick0=hour_start, dtick=1,
            showgrid=False,
            zeroline=False,
            fixedrange=False
        ),
    )
    
    st.plotly_chart(fig, use_container_width=True, config={"scrollZoom": True})
    st.caption("💡 Hover over blocks for details • Scroll to zoom vertically")

# ================================
# TAB: CALENDAR
# ================================

with tab_calendar:
    st.subheader("📅 Your Weekly Schedule")
    calendar = result.get("calendar", [])
    
    if not calendar:
        st.info("No calendar data available. The scheduler might have failed.")
    else:
        # Stats
        total_training_min = sum(
            t.get("duration_min", 0)
            for day in calendar
            for t in [day.get("train")] if t
        )
        total_meals = sum(len(day.get("meals", [])) for day in calendar)
        
        c1, c2, c3 = st.columns(3)
        c1.metric("Active Days", len(calendar))
        c2.metric("Training Time", f"{total_training_min} min/week")
        c3.metric("Planned Meals", total_meals)
        
        st.markdown("---")
        
        render_calendar_matrix(calendar, hour_start=6, hour_end=24)

# ================================
# TAB: TRAINING
# ================================


with tab_training:
    st.subheader("💪 Training Plan Details")
    
    calendar = result.get("calendar", [])
    training_sessions = [
        {**day.get("train"), "day": day.get("day")}
        for day in calendar
        if day.get("train")
    ]
    
    if not training_sessions:
        st.info("No training sessions planned. Check your available days or preferences.")
    else:
        # Overview chart
        modalities = {}
        for sess in training_sessions:
            mod = sess.get("modality", "other")
            modalities[mod] = modalities.get(mod, 0) + sess.get("duration_min", 0)
        
        if modalities:
            fig_mod = go.Figure(data=[
                go.Pie(
                    labels=list(modalities.keys()),
                    values=list(modalities.values()),
                    hole=0.4,
                    marker=dict(colors=['#4287f5', '#42f554', '#f5a442', '#f542b0'])
                )
            ])
            fig_mod.update_layout(
                title="Training Time by Modality (minutes)",
                height=300,
                margin=dict(l=20, r=20, t=50, b=20)
            )
            st.plotly_chart(fig_mod, use_container_width=True)
        
        st.markdown("---")
        
        # Session details
        day_order = {"Mon":1,"Tue":2,"Wed":3,"Thu":4,"Fri":5,"Sat":6,"Sun":7}
        training_sessions.sort(key=lambda s: day_order.get(s.get("day","Mon"), 99))
        
        for sess in training_sessions:
            with st.expander(
                f"**{sess.get('day')}** — {sess.get('name','Session')} "
                f"({sess.get('modality','mixed')} • {sess.get('duration_min',45)} min)",
                expanded=False
            ):
                cols = st.columns([0.3, 0.7])
                
                with cols[0]:
                    st.markdown(f"**⏰ Time:** {sess.get('time', '18:00')}")
                    st.markdown(f"**🔥 Intensity:** {sess.get('intensity', 'moderate')}")
                    if sess.get("notes"):
                        st.caption(f"📝 {sess['notes']}")
                
                with cols[1]:
                    # Strength blocks
                    blocks = sess.get("blocks", [])
                    if blocks:
                        st.markdown("**💪 Exercises:**")
                        for b in blocks:
                            sets = b.get("sets", "-")
                            reps = b.get("reps") or b.get("time_sec", "-")
                            rpe = b.get("RPE", "-")
                            
                            if isinstance(reps, int) and reps > 60:
                                reps_str = f"{reps}s"
                            else:
                                reps_str = str(reps)
                            
                            st.markdown(f"- {b.get('name','Exercise')} — {sets} × {reps_str} (RPE {rpe})")
                    
                    # Conditioning
                    cond = sess.get("conditioning")
                    if cond:
                        st.markdown("**🏃 Conditioning:**")
                        hr = cond.get("target_hr")
                        hr_txt = f" • HR {hr[0]}-{hr[1]} bpm" if hr else ""
                        st.markdown(
                            f"- {cond.get('type', 'cardio')} • {cond.get('duration_min', 30)} min{hr_txt}"
                        )
                        if cond.get("notes"):
                            st.caption(f"💡 {cond['notes']}")

# ================================
# TAB: BASKET
# ================================

with tab_basket:
    st.subheader("🛒 Optimized Shopping Basket")
    
    items = basket.get("basket", [])
    
    if not items:
        st.info("No basket data available. Food service might be unavailable.")
    else:
        # Summary stats
        total_items = len(items)
        total_cost = sum(item.get("price_eur", 0) * item.get("qty", 0) for item in items)
        near_expiry = sum(
            1 for item in items
            if item.get("near_expiry_date") and days_to(item["near_expiry_date"]) is not None and days_to(item["near_expiry_date"]) <= 3
        )
        
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Total Items", total_items)
        c2.metric("Weekly Cost", fmt_currency(total_cost))
        c3.metric("Near-Expiry Items", near_expiry, help="Expiring in ≤3 days")
        c4.metric("Savings", fmt_currency(savings), delta=f"{int((savings/baseline_cost)*100) if baseline_cost > 0 else 0}%")
        
        st.markdown("---")
        
        # Substitutions/optimizations
        substitutions = basket.get("substitutions", [])
        if substitutions:
            st.success("**✅ Smart Optimizations Applied:**")
            for sub in substitutions:
                st.markdown(f"- {sub}")
            st.markdown("---")
        
        # Basket table
        df = pd.DataFrame(items)
        
        if "near_expiry_date" not in df.columns:
            df["near_expiry_date"] = None
        
        df["days_to_expiry"] = df["near_expiry_date"].apply(days_to)
        df.insert(2, "expiry", df["days_to_expiry"].apply(expiry_badge))
        
        # Calculate totals
        df["total_€"] = (df["price_eur"] * df["qty"]).round(2)
        
        # Show discount if available
        if "original_price_eur" in df.columns and "discount_pct" in df.columns:
            df["discount"] = df["discount_pct"].apply(lambda x: f"-{int(x)}%" if x > 0 else "—")
        
        # Select columns to display
        display_cols = ["name", "expiry", "qty", "unit", "price_eur", "total_€"]
        if "discount" in df.columns:
            display_cols.insert(5, "discount")
        display_cols.extend(["near_expiry_date", "product_id"])
        
        show_cols = [c for c in display_cols if c in df.columns]
        
        st.dataframe(
            df[show_cols],
            use_container_width=True,
            hide_index=True,
            column_config={
                "name": st.column_config.TextColumn("Product", width="large"),
                "expiry": st.column_config.Column("Expiry", width="small"),
                "qty": st.column_config.NumberColumn("Qty", width="small"),
                "unit": st.column_config.TextColumn("Unit", width="small"),
                "price_eur": st.column_config.NumberColumn("€/unit", format="%.2f €"),
                "discount": st.column_config.TextColumn("Discount", width="small"),
                "total_€": st.column_config.NumberColumn("Total", format="%.2f €"),
                "near_expiry_date": st.column_config.DateColumn("Expiry Date"),
                "product_id": st.column_config.TextColumn("ID", width="small")
            }
        )
        
        # Cost breakdown
        st.markdown("---")
        st.markdown("### 💰 Cost Analysis")
        
        fig_cost = go.Figure()
        
        fig_cost.add_trace(go.Bar(
            name="Without Optimization",
            x=["Weekly Budget"],
            y=[baseline_cost],
            marker_color='#ff6b6b',
            text=[fmt_currency(baseline_cost)],
            textposition='auto'
        ))
        
        fig_cost.add_trace(go.Bar(
            name="Optimized (Near-Expiry)",
            x=["Weekly Budget"],
            y=[weekly_cost],
            marker_color='#51cf66',
            text=[fmt_currency(weekly_cost)],
            textposition='auto'
        ))
        
        fig_cost.update_layout(
            barmode='group',
            height=300,
            yaxis_title="€",
            margin=dict(l=20, r=20, t=40, b=20),
            showlegend=True
        )
        
        st.plotly_chart(fig_cost, use_container_width=True)
        
        st.success(f"💰 **You save {fmt_currency(savings)}** by choosing near-expiry items!")

# ================================
# TAB: MEALS
# ================================

with tab_meals:
    st.subheader("🍽️ Daily Meal Plan")
    
    meal_plan = basket.get("daily_meal_plan", [])
    
    if not meal_plan:
        st.info("No meal plan available. Food service might be unavailable.")
    else:
        # Daily kcal overview
        daily_totals = {}
        for day_meals in meal_plan:
            day = day_meals.get("day")
            total_kcal = sum(m.get("kcal", 0) for m in day_meals.get("meals", []))
            daily_totals[day] = total_kcal
        
        if daily_totals:
            fig_daily = go.Figure()
            
            days = list(daily_totals.keys())
            kcals = list(daily_totals.values())
            target_kcal = mac.get("kcal", 2000)
            
            fig_daily.add_trace(go.Bar(
                x=days,
                y=kcals,
                name="Actual",
                marker_color='#4287f5',
                text=kcals,
                textposition='auto'
            ))
            
            fig_daily.add_trace(go.Scatter(
                x=days,
                y=[target_kcal] * len(days),
                mode='lines',
                name='Target',
                line=dict(color='red', width=2, dash='dash')
            ))
            
            fig_daily.update_layout(
                title="Daily Calorie Distribution",
                yaxis_title="kcal",
                height=300,
                margin=dict(l=20, r=20, t=50, b=20)
            )
            
            st.plotly_chart(fig_daily, use_container_width=True)
        
        st.markdown("---")
        
        # Meal details by day
        day_order = {"Mon":1,"Tue":2,"Wed":3,"Thu":4,"Fri":5,"Sat":6,"Sun":7}
        meal_plan_sorted = sorted(meal_plan, key=lambda d: day_order.get(d.get("day","Mon"), 99))
        
        for day_data in meal_plan_sorted:
            with st.expander(
                f"**{day_data.get('day')}** — {len(day_data.get('meals', []))} meals "
                f"({sum(m.get('kcal', 0) for m in day_data.get('meals', []))} kcal)",
                expanded=False
            ):
                for meal in day_data.get("meals", []):
                    st.markdown(f"### {meal.get('name', 'Meal')} • {meal.get('time', '—')} • {meal.get('kcal', '—')} kcal")
                    
                    items = meal.get("items", [])
                    if items:
                        for item in items:
                            name = item.get("name") or item.get("product_id", "Item")
                            qty = item.get("qty", "—")
                            unit = item.get("unit", "")
                            st.markdown(f"- {name}: **{qty} {unit}**")
                    
                    st.markdown("---")

# ================================
# TAB: NUTRITION
# ================================

with tab_nutrition:
    st.subheader("📊 Nutrition Analysis")
    
    col_left, col_right = st.columns([0.5, 0.5])
    
    with col_left:
        st.markdown("#### Macro Distribution")
        
        kcal_total = mac.get("kcal", 0) or 1
        p_kcal = mac.get("protein_g", 0) * 4
        c_kcal = mac.get("carbs_g", 0) * 4
        f_kcal = mac.get("fat_g", 0) * 9
        
        fig_macro = go.Figure(data=[
            go.Pie(
                labels=["Protein", "Carbohydrates", "Fats"],
                values=[p_kcal, c_kcal, f_kcal],
                hole=0.5,
                marker=dict(colors=['#ff6b6b', '#4ecdc4', '#ffe66d']),
                textinfo='label+percent',
                textfont=dict(size=14)
            )
        ])
        
        fig_macro.update_layout(
            height=350,
            margin=dict(l=20, r=20, t=20, b=20),
            annotations=[dict(
                text=f"{kcal_total}<br>kcal/day",
                x=0.5, y=0.5,
                font_size=20,
                showarrow=False
            )]
        )
        
        st.plotly_chart(fig_macro, use_container_width=True)
        
        # Macro details
        st.markdown("**Daily Targets:**")
        st.markdown(f"- Protein: **{mac.get('protein_g', 0)}g** ({round(p_kcal/kcal_total*100)}%)")
        st.markdown(f"- Carbs: **{mac.get('carbs_g', 0)}g** ({round(c_kcal/kcal_total*100)}%)")
        st.markdown(f"- Fats: **{mac.get('fat_g', 0)}g** ({round(f_kcal/kcal_total*100)}%)")
    
    with col_right:
        st.markdown("#### Weekly Coverage")
        
        coverage = basket.get("coverage", {})
        protein_pct = coverage.get("protein_pct", 0) * 100
        carb_pct = coverage.get("carb_pct", 0) * 100
        fat_pct = coverage.get("fat_pct", 0) * 100
        
        fig_gauge = make_subplots(
            rows=3, cols=1,
            subplot_titles=("Protein", "Carbs", "Fats"),
            specs=[[{"type": "indicator"}], [{"type": "indicator"}], [{"type": "indicator"}]],
            vertical_spacing=0.15
        )
        
        fig_gauge.add_trace(go.Indicator(
            mode="gauge+number+delta",
            value=protein_pct,
            domain={'x': [0, 1], 'y': [0, 1]},
            title={'text': ""},
            delta={'reference': 100},
            gauge={
                'axis': {'range': [None, 110]},
                'bar': {'color': "#ff6b6b"},
                'threshold': {
                    'line': {'color': "green", 'width': 4},
                    'thickness': 0.75,
                    'value': 100
                }
            }
        ), row=1, col=1)
        
        fig_gauge.add_trace(go.Indicator(
            mode="gauge+number+delta",
            value=carb_pct,
            domain={'x': [0, 1], 'y': [0, 1]},
            delta={'reference': 100},
            gauge={
                'axis': {'range': [None, 110]},
                'bar': {'color': "#4ecdc4"},
                'threshold': {
                    'line': {'color': "green", 'width': 4},
                    'thickness': 0.75,
                    'value': 100
                }
            }
        ), row=2, col=1)
        
        fig_gauge.add_trace(go.Indicator(
            mode="gauge+number+delta",
            value=fat_pct,
            domain={'x': [0, 1], 'y': [0, 1]},
            delta={'reference': 100},
            gauge={
                'axis': {'range': [None, 110]},
                'bar': {'color': "#ffe66d"},
                'threshold': {
                    'line': {'color': "green", 'width': 4},
                    'thickness': 0.75,
                    'value': 100
                }
            }
        ), row=3, col=1)
        
        fig_gauge.update_layout(
            height=450,
            margin=dict(l=20, r=20, t=50, b=20)
        )
        
        st.plotly_chart(fig_gauge, use_container_width=True)
    
    st.markdown("---")
    
    # Sustainability
    st.markdown("### ♻️ Sustainability Impact")
    
    sust_score = basket.get("sustainability_score", 0) * 100
    waste_avoided = impact.get("waste_avoided_kg", 0)
    
    col1, col2, col3 = st.columns(3)
    
    col1.metric(
        "Sustainability Score",
        f"{int(sust_score)}%",
        delta=sust_emoji,
        help="Based on local sourcing, seasonal products, and packaging"
    )
    
    col2.metric(
        "Food Waste Avoided",
        f"{waste_avoided:.2f} kg",
        help="By choosing near-expiry items"
    )
    
    col3.metric(
        "CO₂ Savings (est.)",
        f"{waste_avoided * 2.5:.1f} kg",
        help="Estimated carbon footprint reduction"
    )

# ================================
# TAB: EXPORT
# ================================

with tab_export:
    st.subheader("📤 Export Your Data")
    
    st.markdown("Download your personalized plan in various formats:")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("#### 📄 Full Plan (JSON)")
        plan_json = json.dumps(result, ensure_ascii=False, indent=2)
        st.download_button(
            "⬇️ Download plan.json",
            data=plan_json,
            file_name=f"fitness_plan_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
            mime="application/json",
            use_container_width=True
        )
        
        st.markdown("#### 🛒 Shopping List (CSV)")
        if basket.get("basket"):
            df_basket = pd.DataFrame(basket["basket"])
            csv = df_basket.to_csv(index=False).encode("utf-8")
            st.download_button(
                "⬇️ Download shopping_list.csv",
                data=csv,
                file_name=f"shopping_list_{datetime.now().strftime('%Y%m%d')}.csv",
                mime="text/csv",
                use_container_width=True
            )
        else:
            st.info("No basket data available")
    
    with col2:
        st.markdown("#### 📅 Calendar (iCal)")
        st.info("Coming soon: Export to Google Calendar / iCal format")
        
        st.markdown("#### 📊 Nutrition Report (PDF)")
        st.info("Coming soon: Detailed PDF report with charts")

# ================================
# TAB: DEBUG
# ================================

# ... continuación de TAB: DEBUG

with tab_debug:
    st.subheader("🔍 System Information")
    
    # Metadata
    metadata = result.get("metadata", {})
    
    col1, col2, col3 = st.columns(3)
    
    col1.metric(
        "Request ID",
        metadata.get("request_id", "—")[:8] + "...",
        help="Unique request identifier"
    )
    col2.metric(
        "Processing Time",
        f"{metadata.get('processing_time_ms', 0)} ms",
        help="Total time to generate your plan"
    )
    col3.metric(
        "Version",
        metadata.get("version", "1.0"),
        help="System version"
    )
    
    st.markdown("---")
    
    # Timing breakdown (sin mencionar qué servicio)
    st.markdown("### ⏱️ Processing Breakdown")
    
    timings = metadata.get("timings_breakdown", {})
    
    if timings:
        # Mapear nombres técnicos a nombres user-friendly
        friendly_names = {
            "macros_ms": "Nutrition Calculation",
            "exercises_ms": "Exercise Selection",
            "food_ms": "Meal Planning",
            "scheduler_ms": "Schedule Optimization"
        }
        
        timing_data = []
        for step, ms in timings.items():
            if step != "total_ms":
                friendly_name = friendly_names.get(step, step.replace("_ms", "").title())
                timing_data.append({
                    "Component": friendly_name,
                    "Duration (ms)": ms,
                    "Percentage": f"{(ms / timings.get('total_ms', 1) * 100):.1f}%"
                })
        
        if timing_data:
            df_timing = pd.DataFrame(timing_data)
            st.dataframe(df_timing, use_container_width=True, hide_index=True)
            
            # Timing chart
            fig_timing = go.Figure(data=[
                go.Bar(
                    x=[t["Component"] for t in timing_data],
                    y=[t["Duration (ms)"] for t in timing_data],
                    marker_color=['#4287f5', '#42f554', '#f5a442', '#f542b0'],
                    text=[f"{t['Duration (ms)']}ms" for t in timing_data],
                    textposition='auto'
                )
            ])
            
            fig_timing.update_layout(
                title="Processing Time by Component",
                yaxis_title="milliseconds",
                height=300,
                margin=dict(l=20, r=20, t=50, b=20),
                showlegend=False
            )
            
            st.plotly_chart(fig_timing, use_container_width=True)
    
    st.markdown("---")
    
    # Plan statistics (sin mencionar mock)
    st.markdown("### 📊 Plan Statistics")
    
    col1, col2, col3, col4 = st.columns(4)
    
    col1.metric(
        "Training Sessions",
        len([d for d in result.get("calendar", []) if d.get("train")])
    )
    col2.metric(
        "Meals Planned",
        sum(len(d.get("meals", [])) for d in result.get("calendar", []))
    )
    col3.metric(
        "Products Selected",
        len(result.get("basket", {}).get("basket", []))
    )
    col4.metric(
        "Total Days",
        len(result.get("calendar", []))
    )
    
    st.markdown("---")
    
    # System health (SOLO si hay problema - sin detalles técnicos)
    warnings = result.get("warnings", [])
    
    # Filtrar warnings técnicos
    user_friendly_warnings = [
        w for w in warnings 
        if not any(x in w.lower() for x in ['mock', 'service', 'agent', 'fallback', 'unavailable'])
    ]
    
    if user_friendly_warnings:
        st.markdown("### ⚠️ Recommendations")
        for warning in user_friendly_warnings:
            st.warning(warning)
    
    st.markdown("---")
    
    # Raw response (solo para usuarios avanzados)
    with st.expander("🔧 Advanced: View Raw Data", expanded=False):
        st.caption("Technical data for advanced users")
        
        # Tab interno para JSON
        tab_json, tab_request = st.tabs(["Response", "Request"])
        
        with tab_json:
            st.json(result, expanded=False)
        
        with tab_request:
            if "last_profile" in st.session_state:
                st.json(st.session_state["last_profile"], expanded=False)
            else:
                st.info("No request data available")


st.markdown("---")
st.caption(
    "© 2024 AI Fitness & Food Coach · "
    "Built with Streamlit + Plotly · "
    "Multi-agent orchestration powered by AWS Bedrock"
)