import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from core.plant import Params, simulate, stored_energy_Wh
from core.theme import render_theme_toggle
from core.visuals import render_animated_pid, render_block_diagram
from ui_common import (
    _apply_plotly_theme,
    defaults,
    pole_zero_figure,
    run_and_store,
    show_annunciator,
    show_metrics,
    trends_figure,
)

st.set_page_config(page_title="Controller Laboratory | Solar-PHES", page_icon="🎛️", layout="wide")
theme = render_theme_toggle()

st.title("PHES Controller Design & Benchmarking Laboratory")
st.caption("Compare Open-Loop, PID (with Anti-Windup), LQR, LQI, Pole Placement, and Manual control on the Solar-PHES plant.")

with st.expander("Control Objectives", expanded=False):
    st.markdown(
        """
        1. **Maintain upper reservoir** near its target storage level ($h_{u,\\text{ref}}$).
        2. **Avoid overfilling** the upper reservoir ($h_u \\le H_u$).
        3. **Avoid emptying** the upper reservoir during generation ($h_u \\ge h_{u,\\min}$).
        4. **Coordinate pumping and generation** according to solar availability ($P_{\\text{solar}}$) and electrical demand ($P_{\\text{load}}$).
        5. **Minimize unnecessary actuator effort** ($u_p, a_t$).
        6. **Maintain stable operation** during solar/load disturbances.
        """
    )

if "lab_hu_sp" not in st.session_state:
    st.session_state["lab_hu_sp"] = 1.30

p_def = Params()
base = defaults()
c_left, c_right = st.columns([1.05, 2.15])

with c_left:
    st.subheader("Controller & Operating Controls")
    mode = st.selectbox("Active Controller", ["LQR", "LQI", "Pole Placement", "PID", "Open-Loop", "Manual"], index=0)
    duration = st.slider("Simulation Duration (s)", 240, 1800, 600, 60)

    # Setpoint with working +/- buttons
    st.markdown("**Upper Reservoir Level Setpoint ($h_{u,\\text{ref}}$)**")
    b1, b2, b3 = st.columns([1, 2, 1])
    if b1.button("➖ 0.05", key="lab_sp_minus", use_container_width=True):
        st.session_state["lab_hu_sp"] = max(0.20, round(st.session_state["lab_hu_sp"] - 0.05, 2))
    if b3.button("➕ 0.05", key="lab_sp_plus", use_container_width=True):
        st.session_state["lab_hu_sp"] = min(1.90, round(st.session_state["lab_hu_sp"] + 0.05, 2))
    b2.markdown(
        f"<div style='text-align:center;font-weight:700;padding-top:6px;'>{st.session_state['lab_hu_sp']:.2f} m</div>",
        unsafe_allow_html=True,
    )
    hu_sp = st.slider("Fine Setpoint Slider (m)", 0.20, 1.90, float(st.session_state["lab_hu_sp"]), 0.02, key="lab_hu_slider")
    if abs(hu_sp - st.session_state["lab_hu_sp"]) > 1e-6:
        st.session_state["lab_hu_sp"] = hu_sp

    target_wh = stored_energy_Wh(hu_sp, p_def.hl0, p_def)
    st.caption(f"Corresponding Stored Energy Target: **{target_wh:.1f} Wh**")

    p_solar = st.slider("Solar Power Availability (W)", 0.0, 1500.0, 950.0, 25.0)
    p_load = st.slider("Electrical Load Demand (W)", 50.0, 1000.0, 400.0, 25.0)
    use_obs = st.checkbox("Use Luenberger Observer Feedback (x̂)", value=False)

    cfg = base | {
        "mode": mode,
        "experiment": "Setpoint Tracking",
        "enable_second_step": False,
        "sp_initial": 1.00,
        "step_value": hu_sp,
        "setpoint_step_time": 60.0,
        "duration": float(duration),
        "dt": 1.0,
        "setpoints": [hu_sp, p_def.hl0, p_def.omega0],
        "P_solar": p_solar,
        "P_load": p_load,
        "use_observer_feedback": use_obs,
    }

    if mode == "Manual":
        st.markdown("**Manual Actuator Commands**")
        up_man = st.slider("Pump Command u_p", 0.0, 1.0, 0.60, 0.05)
        at_man = st.slider("Turbine Gate a_t", 0.0, 1.0, 0.00, 0.05)
        cfg["manual"] = [up_man, at_man]
    elif mode == "PID":
        st.markdown("**PID Gains (with Anti-Windup)**")
        cfg["kp_hu"] = st.slider("Kp (h_u)", 0.5, 15.0, 4.5, 0.5)
        cfg["ki_hu"] = st.slider("Ki (h_u)", 0.0, 0.2, 0.02, 0.005)
        cfg["kd_hu"] = st.slider("Kd (h_u)", 0.0, 5.0, 0.5, 0.1)
    elif mode in ("LQR", "LQI"):
        st.markdown("**LQR / LQI Cost Weights**")
        q_hu = st.slider("Q(h_u)", 20.0, 1000.0, 250.0, 10.0)
        q_om = st.slider("Q(ω)", 0.01, 1.0, 0.05, 0.01)
        cfg["lqr_q"] = [q_hu, q_om]
        if mode == "LQI":
            cfg["lqi_qi"] = st.slider("Integral Weight Q_i", 1.0, 50.0, 8.0, 1.0)
    elif mode == "Pole Placement":
        st.markdown("**Desired Subsystem Poles (1/s)**")
        p1 = st.slider("Pole 1 (Level)", -0.30, -0.01, -0.08, 0.01)
        p2 = st.slider("Pole 2 (Speed)", -1.50, -0.10, -0.55, 0.05)
        cfg["pp_poles"] = (p1, p2)

    compare_pid = st.checkbox("Overlay Baseline PID Benchmark", value=True)

r = run_and_store(cfg, silent=True)

CTRL_INFO = {
    "LQR": (
        "Linear Quadratic Regulator (LQR)",
        "Minimizes a quadratic cost balancing upper-reservoir tracking error against pump/turbine effort.",
        "Upper level h_u, Turbine-generator speed ω (via linearized [h_u, ω] subsystem)",
        "Pump command u_p, Turbine gate a_t",
        "Solves the continuous-time Algebraic Riccati Equation $A_{\\text{sub}}^T P + P A_{\\text{sub}} - P B_{\\text{sub}} R^{-1} B_{\\text{sub}}^T P + Q = 0$ to obtain optimal gain $K = R^{-1} B_{\\text{sub}}^T P$.",
    ),
    "LQI": (
        "Linear Quadratic Integral (LQI) Controller",
        "Eliminates steady-state upper-reservoir level error by augmenting LQR with integral action.",
        "Upper level h_u, Speed ω, Integrated level error ∫(h_u,ref - h_u)dt",
        "Pump command u_p, Turbine gate a_t",
        "Augments $[h_u, \\omega]^T$ with the integral state $z_i$ and solves the augmented Riccati equation with anti-windup clamping.",
    ),
    "Pole Placement": (
        "MIMO Pole Placement",
        "Places closed-loop eigenvalues at user-specified damping and speed locations.",
        "Upper level h_u, Turbine-generator speed ω",
        "Pump command u_p, Turbine gate a_t",
        "Computes $K$ via Ackermann/Sylvester assignment so $\\text{eig}(A_{\\text{sub}} - B_{\\text{sub}}K)$ equals the desired poles.",
    ),
    "PID": (
        "PID Controller with Anti-Windup",
        "Regulates upper reservoir level using proportional, integral, and derivative feedback.",
        "Upper level h_u (output feedback)",
        "Pump command u_p or Turbine gate a_t (mutually exclusive)",
        "Computes $u = K_p e + K_i \\int e\\,dt + K_d \\dot{e}$ with conditional integration anti-windup during actuator saturation.",
    ),
    "Open-Loop": (
        "Open-Loop Solar/Load Dispatch",
        "Drives pump or turbine solely from instantaneous solar surplus/deficit without level feedback.",
        "None (open-loop disturbance feedforward only)",
        "Pump command u_p, Turbine gate a_t",
        "Maps $P_{\\text{solar}} - P_{\\text{load}}$ directly to pump or turbine commands without reservoir-level feedback.",
    ),
    "Manual": (
        "Manual Operator Mode",
        "Allows direct manual testing of pump and turbine gate commands.",
        "None (manual override)",
        "Pump command u_p, Turbine gate a_t (mutual exclusion enforced)",
        "Applies constant user-selected actuator commands subject to physical reservoir safety limits.",
    ),
}

with c_right:
    show_annunciator(r, theme)
    render_block_diagram("controller", r, theme, mode=mode, height=305)
    show_metrics(r, theme)

    name, obj, states, acts, math_desc = CTRL_INFO[mode]
    with st.expander(f"Controller Explanation Panel — {name}", expanded=True):
        st.markdown(f"**Control Objective:** {obj}")
        st.markdown(f"**States Used:** {states}  |  **Actuators Controlled:** {acts}")
        st.markdown(f"**Mathematical Principle:** {math_desc}")
        if r["K_mimo"] is not None:
            st.markdown("**Calculated State-Feedback Gain Matrix $K$:**")
            st.dataframe(pd.DataFrame(np.round(r["K_mimo"], 4), index=["u_p", "a_t"], columns=["h_u", "ω"]), use_container_width=True)
            if mode == "LQI":
                st.write(f"**Calculated Integral Gain $K_i$:** `{r['Ki_lqi']:.4f}`")
        elif mode == "PID":
            st.write(f"**Active PID Gains:** `Kp = {cfg['kp_hu']:.2f}`, `Ki = {cfg['ki_hu']:.4f}`, `Kd = {cfg['kd_hu']:.2f}`")

st.subheader("Animated Solar-PHES Response")
render_animated_pid(r, theme, speed=1.5, height=565)

if compare_pid and mode not in ("PID", "Manual"):
    st.subheader(f"Benchmark: {mode} vs. Baseline PID")
    r_pid = simulate(cfg | {"mode": "PID"}, Params())
    comp_df = pd.DataFrame({
        "Metric": ["ISE (h_u)", "Settling Time h_u (s)", "Pump Energy (Wh)", "Generated Energy (Wh)", "Final Error h_u (m)"],
        mode: [r["ise"][0], r["settling_time"][0], r["E_pump_Wh"], r["E_gen_Wh"], r["final_error"][0]],
        "Baseline PID": [r_pid["ise"][0], r_pid["settling_time"][0], r_pid["E_pump_Wh"], r_pid["E_gen_Wh"], r_pid["final_error"][0]],
    })
    st.dataframe(comp_df, hide_index=True, use_container_width=True)

    fig_cmp = go.Figure()
    fig_cmp.add_trace(go.Scatter(x=r["t"], y=r["x"][:, 0], name=f"{mode} h_u (m)", line=dict(color=theme["accent_2"], width=2.4)))
    fig_cmp.add_trace(go.Scatter(x=r_pid["t"], y=r_pid["x"][:, 0], name="PID h_u (m)", line=dict(color=theme["warning"], dash="dash", width=2.0)))
    fig_cmp.add_trace(go.Scatter(x=r["t"], y=r["ref"][:, 0], name="Target h_u", line=dict(color=theme["text_muted"], dash="dot")))
    fig_cmp.update_layout(title="Upper Reservoir Level Tracking Comparison", xaxis_title="Time (s)", yaxis_title="Level (m)", height=320)
    st.plotly_chart(_apply_plotly_theme(fig_cmp, theme), use_container_width=True)

c_p1, c_p2 = st.columns([1, 2])
with c_p1:
    st.plotly_chart(pole_zero_figure(r["linear_model"]["A"], r.get("cl_eigenvalues"), theme), use_container_width=True)
with c_p2:
    st.plotly_chart(trends_figure(r, theme), use_container_width=True)
