import numpy as np
import pandas as pd
import streamlit as st
from core.theme import render_theme_toggle
from core.visuals import render_animated_pid, render_block_diagram
from ui_common import (
    defaults,
    observer_figure,
    run_and_store,
    show_annunciator,
    show_metrics,
    trends_figure,
)

st.set_page_config(page_title="Guided Experiments | Solar-PHES", page_icon="🧪", layout="wide")
theme = render_theme_toggle()

st.title("Guided Engineering Experiments")
st.caption("Professor-facing demonstration of renewable energy storage, disturbance rejection, state estimation, and setpoint tracking.")

EXPERIMENTS = [
    "1. Normal Solar-to-Hydro Energy Storage Cycle",
    "2. Sudden Solar Power Drop and Load Disturbance",
    "3. Reservoir Sensor Failure and Observer-Based State Estimation",
    "4. Stored Energy Setpoint Tracking",
]

choice = st.selectbox("Select Experiment", EXPERIMENTS)

EXPERT_CARDS = {
    EXPERIMENTS[0]: {
        "short": "Demonstrates the normal operating cycle of a solar-powered pumped hydro storage system. Surplus solar power pumps water into the upper reservoir; when solar power drops, stored water is released through the turbine to generate electricity.",
        "demo": "Normal operation and energy management.",
        "story": "It is a sunny day. Solar panels are producing more electricity than the connected load requires. Instead of wasting the surplus, the controller uses it to pump water uphill. Later, solar power decreases, and the system releases the stored water through the turbine to support the load.",
        "objective": "Verify coordinated switching between pumping (charging) and hydroelectric generation (discharging) with accurate energy accounting.",
        "observe": "Upper reservoir level and stored energy rise during pumping (with zero turbine flow), then decrease during generation while electrical power is delivered and round-trip efficiency is computed.",
    },
    EXPERIMENTS[1]: {
        "short": "Studies how the pumped hydro system responds when solar generation suddenly decreases or electrical demand increases. The controller detects the energy deficit and uses stored water to support power generation.",
        "demo": "Disturbance rejection and dynamic response.",
        "story": "The system is operating during the day. Suddenly, cloud cover reduces solar generation and electrical load demand rises. The controller detects the resulting power deficit, stops pumping, and activates hydroelectric generation using stored water.",
        "objective": "Maintain stable operation, respect minimum reservoir limits, and support the load during a sudden renewable power deficit.",
        "observe": "A power deficit appears after the disturbance; pumping stops, turbine gate opens, generated power rises, and stored energy decreases without violating minimum reservoir bounds.",
    },
    EXPERIMENTS[2]: {
        "short": "Investigates the effect of a faulty reservoir-level sensor on the control system. When a measurement becomes unavailable or biased, a Luenberger observer estimates the missing state using the system model and remaining measurements.",
        "demo": "Observability and state estimation.",
        "story": "During operation, a reservoir sensor becomes faulty. Continuing to pump without knowing the actual water level could cause overfilling. An observer estimates the missing state from the remaining instruments, and observability is checked explicitly.",
        "objective": "Evaluate Kalman observability under sensor faults, observer convergence, and safe fallback when a configuration becomes unobservable.",
        "observe": "Sensor readings diverge or drop out at the fault time; when the remaining sensors preserve rank 3/3 observability, the observer converges to the actual state. If unobservable, the limitation is reported and pumping is safely inhibited.",
    },
    EXPERIMENTS[3]: {
        "short": "Evaluates how accurately the controller regulates stored gravitational energy in the upper reservoir when the desired storage target changes.",
        "demo": "Setpoint tracking and feedback control.",
        "story": "An energy operator expects higher electricity demand in the evening and increases the desired storage target. The controller stores more water in the upper reservoir, and later reduces the target in a controlled manner.",
        "objective": "Track step changes in the desired storage target while respecting actuator limits and evaluating overshoot, settling time, and control effort.",
        "observe": "When the reference increases, pumping increases until stored energy reaches the target; when the target decreases, controlled generation discharges water smoothly.",
    },
}

meta = EXPERT_CARDS[choice]
with st.container(border=True):
    st.markdown(f"### {choice}")
    st.write(meta["short"])
    c_a, c_b = st.columns(2)
    c_a.info(f"**What are we demonstrating?** {meta['demo']}")
    c_b.markdown(f"**Engineering Objective:** {meta['objective']}")
    st.markdown(f"**Real-World Situation:** {meta['story']}")
    st.markdown(f"**What to Observe:** {meta['observe']}")

cfg = defaults()
cfg["mode"] = st.radio("Select Controller", ["LQR", "LQI", "PID"], horizontal=True)
cfg["dt"] = 1.0
sensor_mask = (True, True, True)

if choice == EXPERIMENTS[0]:
    cfg["experiment"] = "Normal Solar-to-Hydro Cycle"
    c1, c2, c3, c4 = st.columns(4)
    cfg["duration"] = float(c1.slider("Duration (s)", 300, 1200, 600, 60, key="e1_dur"))
    cfg["solar_high"] = float(c2.slider("Sunny Solar Power (W)", 600, 1500, 1100, 50, key="e1_sh"))
    cfg["solar_low"] = float(c3.slider("Cloud/Evening Solar (W)", 0, 400, 100, 25, key="e1_sl"))
    cfg["P_load"] = float(c4.slider("Electrical Load (W)", 150, 700, 350, 25, key="e1_ld"))
    cfg["switch_time"] = cfg["duration"] * 0.5
    cfg["initial"] = [0.85, 1.15, 0.0]

elif choice == EXPERIMENTS[1]:
    cfg["experiment"] = "Sudden Solar Drop & Load Disturbance"
    cfg["duration"] = 600.0
    c1, c2, c3, c4 = st.columns(4)
    cfg["disturbance_time"] = float(c1.slider("Disturbance Time (s)", 60, 480, 200, 20, key="e2_dt"))
    cfg["solar_before"] = float(c2.slider("Solar Before (W)", 500, 1400, 950, 50, key="e2_sb"))
    cfg["solar_after"] = float(c3.slider("Solar After Drop (W)", 0, 400, 150, 25, key="e2_sa"))
    cfg["load_after"] = float(c4.slider("Load After Surge (W)", 350, 900, 650, 25, key="e2_la"))
    cfg["load_before"] = 400.0
    cfg["initial"] = [1.20, 0.80, 0.0]

elif choice == EXPERIMENTS[2]:
    cfg["experiment"] = "Setpoint Tracking"
    cfg["enable_second_step"] = False
    cfg["sp_initial"] = 1.10
    cfg["step_value"] = 1.25
    cfg["setpoint_step_time"] = 120.0
    cfg["duration"] = 600.0
    cfg["P_solar"] = 1000.0
    cfg["P_load"] = 350.0
    cfg["initial"] = [1.00, 1.00, 0.0]
    c1, c2, c3, c4 = st.columns(4)
    cfg["fault_time"] = float(c1.slider("Fault Injection Time (s)", 60, 450, 180, 20, key="e3_ft"))
    sensor_lbl = c2.selectbox("Faulty Sensor", ["Upper Reservoir Level (h_u)", "Lower Reservoir Level (h_l)", "Turbine Speed (ω)"])
    s_idx = ["Upper Reservoir Level (h_u)", "Lower Reservoir Level (h_l)", "Turbine Speed (ω)"].index(sensor_lbl)
    cfg["fault_sensor"] = s_idx
    cfg["fault_type"] = c3.radio("Fault Mode", ["Dropout", "Bias"], horizontal=True)
    cfg["fault_bias"] = float(c4.number_input("Bias Magnitude", value=0.25 if s_idx < 2 else 10.0, format="%.2f"))
    cfg["use_observer_feedback"] = st.checkbox("Use Observer Estimate x̂ for Feedback (Fault-Tolerant Mode)", value=True)
    sensor_mask = tuple(i != s_idx for i in range(3))

else:
    cfg["experiment"] = "Setpoint Tracking"
    cfg["duration"] = 720.0
    cfg["P_solar"] = 1050.0
    cfg["P_load"] = 350.0
    cfg["initial"] = [0.90, 1.10, 0.0]
    c1, c2, c3, c4 = st.columns(4)
    cfg["setpoint_step_time"] = float(c1.slider("Upward Step Time (s)", 60, 300, 150, 30, key="e4_t1"))
    cfg["step_value"] = float(c2.slider("High Storage Target h_u (m)", 1.00, 1.85, 1.40, 0.05, key="e4_v1"))
    cfg["setpoint_step2_time"] = float(c3.slider("Downward Step Time (s)", 360, 600, 450, 30, key="e4_t2"))
    cfg["step2_value"] = float(c4.slider("Reduced Target h_u (m)", 0.40, 1.20, 0.95, 0.05, key="e4_v2"))
    cfg["enable_second_step"] = True

r = run_and_store(cfg, silent=True)

# Save run for Analytics comparison
if "saved_runs" not in st.session_state:
    st.session_state["saved_runs"] = {}
if st.button("📌 Pin This Run to Analytics Comparison", use_container_width=False):
    st.session_state["saved_runs"][f"{choice.split('.')[0]} ({cfg['mode']})"] = {
        "E_pump_Wh": r["E_pump_Wh"],
        "E_gen_Wh": r["E_gen_Wh"],
        "eta_rt_pct": r["eta_rt_pct"],
        "E_stored_end": r["E_stored"][-1],
        "ISE_hu": r["ise"][0],
        "Settling_hu_s": r["settling_time"][0],
    }
    st.toast("Pinned run for Analytics comparison!", icon="📌")

show_annunciator(r, theme)

if choice == EXPERIMENTS[2]:
    render_block_diagram("observer", r, theme, mode=cfg["mode"], sensor_mask=sensor_mask, height=310)
    if r["obsv_info"]["is_observable"]:
        st.success(f"**Observable Configuration (Rank {r['obsv_info']['rank']}/3):** The remaining sensors preserve full state observability; the Luenberger observer estimates the missing state.")
    else:
        unobs = [n for n, ok in zip(["h_u", "h_l", "ω"], r["obsv_info"]["observable_states"]) if not ok]
        st.error(f"**Unobservable Configuration (Rank {r['obsv_info']['rank']}/3):** Unobservable state(s): **{', '.join(unobs)}**. Pumping is safely inhibited when upper-level observability is lost.")
else:
    render_block_diagram("controller", r, theme, mode=cfg["mode"], height=310)

render_animated_pid(r, theme, speed=1.5, height=565)
show_metrics(r, theme)
st.plotly_chart(trends_figure(r, theme), use_container_width=True)

if choice == EXPERIMENTS[2]:
    st.subheader("Actual vs. Measured vs. Observer-Estimated States")
    st.plotly_chart(observer_figure(r, theme), use_container_width=True)

# Automatic engineering interpretation
st.subheader("Result Interpretation")
if choice == EXPERIMENTS[0]:
    st.success(
        f"During the cycle, **{r['E_pump_Wh']:.1f} Wh** of surplus solar energy was consumed for pumping, "
        f"and **{r['E_gen_Wh']:.1f} Wh** was recovered through hydroelectric generation "
        f"(round-trip efficiency **{r['eta_rt_pct']:.1f}%**, strictly below 100% due to pump, turbine, and generator losses)."
    )
elif choice == EXPERIMENTS[1]:
    st.info(
        f"Following the solar drop and load surge, peak generated power reached **{r['P_gen_max']:.0f} W**, "
        f"upper reservoir level remained above **{r['min_level'][0]:.3f} m** (minimum limit `{r['params']['hu_min']:.2f} m`), "
        f"and remaining stored energy at the end of the run is **{r['E_stored'][-1]:.1f} Wh**."
    )
elif choice == EXPERIMENTS[2]:
    est_err = np.linalg.norm(r["x"][-1] - r["xhat"][-1])
    st.info(
        f"Observability rank under the selected fault is **{r['obsv_info']['rank']}/3**. "
        f"Final state-estimation norm error `||x - x̂||` is **{est_err:.4f}**."
    )
else:
    hu_err = np.abs(r["error"][:, 0])
    max_os = max(0.0, float(np.max(r["x"][:, 0] - r["ref"][:, 0])))
    st.info(
        f"Upper reservoir level settled in **{r['settling_time'][0]:.0f} s** with maximum tracking error **{np.max(hu_err):.3f} m** "
        f"and maximum overshoot **{max_os:.3f} m**."
    )
