import streamlit as st
from core.plant import Params
from core.theme import render_theme_toggle
from core.visuals import render_animated_pid, render_block_diagram
from ui_common import (
    defaults,
    ensure_simulation,
    run_and_store,
    show_annunciator,
    show_metrics,
    trends_figure,
)

st.set_page_config(
    page_title="Solar-Powered Pumped Hydro Energy Storage | Digital Twin",
    page_icon="☀️",
    layout="wide",
)

theme = render_theme_toggle()

st.markdown(
    """
    <div class="scada-banner">
      <div style="font-size:0.78rem;letter-spacing:0.06em;text-transform:uppercase;opacity:0.75;">
        Renewable Energy Storage &amp; Modern Control Engineering
      </div>
      <h2 style="margin:2px 0 4px 0;">Solar-Powered Pumped Hydro Energy Storage and Intelligent Control System</h2>
      <div style="font-size:0.92rem;opacity:0.88;">
        An interactive digital twin for renewable energy storage, hydroelectric generation, and modern control engineering.
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    This project presents an intelligent solar-powered pumped hydro energy storage system designed to manage the intermittent nature of solar energy.
    During periods of high solar generation, excess electrical energy is used to pump water from a lower reservoir to an upper reservoir, storing energy in the form of gravitational potential energy.
    When solar generation decreases or electrical demand rises, the stored water is released through a hydro turbine connected to a generator to produce electricity.
    A modern control system continuously monitors reservoir levels, available solar power, electrical demand, turbine operation, and stored energy to coordinate pumping and generation.
    The project applies nonlinear system modelling, state-space analysis, state estimation, feedback control, and optimal control techniques to improve system performance and energy management.
    """
)

st.info(
    "**Project Objective:** To develop an intelligent control system that stores surplus solar electricity as gravitational potential energy "
    "and recovers that energy through controlled hydroelectric generation when required.\n\n"
    "**Core Concept:** `Solar electricity → Pumping → Upper reservoir → Stored gravitational energy → Turbine → Generator → Electrical load` "
    "(discharged water returns to the lower reservoir for the next charging cycle)."
)

if "home_hu_sp" not in st.session_state:
    st.session_state["home_hu_sp"] = 1.35

with st.sidebar:
    st.header("PHES Digital Twin Setup")
    cfg = defaults()

    preset = st.selectbox(
        "Operating Scenario",
        [
            "Normal Solar-to-Hydro Cycle",
            "Sudden Solar Drop & Load Disturbance",
            "Setpoint Tracking",
            "Steady Solar Surplus (Charging)",
            "Solar Deficit (Discharging)",
        ],
    )

    st.subheader("Control Strategy")
    cfg["mode"] = st.selectbox("Controller Mode", ["LQR", "LQI", "Pole Placement", "PID", "Open-Loop", "Manual"], index=0)
    cfg["duration"] = st.slider("Duration (s)", 240, 1800, 600, 60)
    cfg["dt"] = st.select_slider("Integration Step dt (s)", options=[0.5, 1.0, 2.0], value=1.0)
    animation_speed = st.select_slider("Animation Speed", options=[0.5, 1.0, 2.0, 4.0], value=1.0)

    with st.expander("Physical Reservoir & Hydro Parameters", expanded=False):
        Au = st.number_input("Upper Reservoir Area A_u (m²)", 1.0, 20.0, 4.0, 0.5)
        Al = st.number_input("Lower Reservoir Area A_l (m²)", 1.0, 20.0, 4.0, 0.5)
        Hu = st.number_input("Upper Max Height H_u (m)", 1.0, 5.0, 2.0, 0.1)
        Hl = st.number_input("Lower Max Height H_l (m)", 1.0, 5.0, 2.0, 0.1)
        H_elev = st.number_input("Elevation Head H_elev (m)", 5.0, 50.0, 15.0, 1.0)
        eta_p = st.slider("Pump Efficiency η_p", 0.50, 0.95, 0.78, 0.01)
        eta_t = st.slider("Turbine Efficiency η_t", 0.50, 0.95, 0.82, 0.01)
        eta_g = st.slider("Generator Efficiency η_g", 0.60, 0.98, 0.90, 0.01)
        cfg["plant_params"] = {
            "Au": Au, "Al": Al, "Hu": Hu, "Hl": Hl, "H_elev": H_elev,
            "eta_p": eta_p, "eta_t": eta_t, "eta_g": eta_g,
        }

    with st.expander("Initial State & Target Level", expanded=True):
        Hu_cur = cfg.get("plant_params", {}).get("Hu", 2.0)
        Hl_cur = cfg.get("plant_params", {}).get("Hl", 2.0)
        hu0 = st.slider("Initial Upper Level h_u (m)", 0.15, float(Hu_cur) - 0.1, min(1.00, float(Hu_cur) - 0.1), 0.05)
        hl0 = st.slider("Initial Lower Level h_l (m)", 0.15, float(Hl_cur) - 0.1, min(1.00, float(Hl_cur) - 0.1), 0.05)
        cfg["initial"] = [hu0, hl0, 0.0]

        st.markdown("**Target Upper Level Setpoint**")
        b1, b2, b3 = st.columns([1, 2, 1])
        if b1.button("➖", key="home_sp_minus", use_container_width=True):
            st.session_state["home_hu_sp"] = max(0.20, round(st.session_state["home_hu_sp"] - 0.05, 2))
        if b3.button("➕", key="home_sp_plus", use_container_width=True):
            st.session_state["home_hu_sp"] = min(float(Hu_cur) - 0.1, round(st.session_state["home_hu_sp"] + 0.05, 2))
        b2.markdown(f"<div style='text-align:center;font-weight:700;padding-top:6px;'>{st.session_state['home_hu_sp']:.2f} m</div>", unsafe_allow_html=True)
        cfg["setpoints"] = [st.session_state["home_hu_sp"], hl0, 55.0]

    if cfg["mode"] == "Manual":
        with st.expander("Manual Actuator Commands", expanded=True):
            cfg["manual"] = [
                st.slider("Pump Command u_p", 0.0, 1.0, 0.60, 0.05),
                st.slider("Turbine Gate a_t", 0.0, 1.0, 0.00, 0.05),
            ]

    if preset == "Normal Solar-to-Hydro Cycle":
        cfg["experiment"] = "Normal Solar-to-Hydro Cycle"
        cfg["switch_time"] = cfg["duration"] * 0.5
        cfg["hu_charge_sp"] = st.session_state["home_hu_sp"]
    elif preset == "Sudden Solar Drop & Load Disturbance":
        cfg["experiment"] = "Sudden Solar Drop & Load Disturbance"
        cfg["disturbance_time"] = cfg["duration"] * 0.35
    elif preset == "Setpoint Tracking":
        cfg["experiment"] = "Setpoint Tracking"
        cfg["step_value"] = st.session_state["home_hu_sp"]
    elif preset == "Steady Solar Surplus (Charging)":
        cfg["experiment"] = "Steady"
        cfg["P_solar"] = 1100.0
        cfg["P_load"] = 350.0
    elif preset == "Solar Deficit (Discharging)":
        cfg["experiment"] = "Steady"
        cfg["P_solar"] = 100.0
        cfg["P_load"] = 600.0

    if st.button("↺ Reset Simulation", use_container_width=True):
        st.session_state["home_hu_sp"] = 1.35
        st.session_state.pop("simulation", None)
        st.session_state.pop("simulation_config", None)
        st.rerun()

r = run_and_store(cfg, silent=True)
ensure_simulation()

show_annunciator(r, theme)

st.subheader("Live Solar-PHES Digital Twin Process Diagram")
render_animated_pid(r, theme, speed=animation_speed, height=565)

st.subheader("System Performance Metrics")
show_metrics(r, theme)

with st.expander("How the System Works — Energy Conversion & Storage Cycle", expanded=True):
    c1, c2 = st.columns(2)
    with c1:
        st.markdown(
            """
            1. **Solar PV Generation:** Solar panels convert sunlight into DC/AC electrical power.
            2. **Surplus Detection:** The Power Management Unit compares solar generation against electrical load demand.
            3. **Pumping Mode (Charging):** When solar generation exceeds demand, surplus electricity drives the pump motor to lift water from the lower reservoir to the upper reservoir.
            4. **Gravitational Storage:** Elevated water in the upper reservoir stores energy as gravitational potential energy ($E = \\rho g V H_{\\text{avg}}$).
            """
        )
    with c2:
        st.markdown(
            """
            5. **Deficit / Demand Response:** When solar generation drops or load demand rises, the controller switches from pumping to generation mode.
            6. **Hydroelectric Generation:** Water flows down the penstock through the turbine gate, spinning the turbine and coupled electrical generator.
            7. **Load Support:** Generated electricity supplies the electrical load.
            8. **Closed-Loop Return:** Discharged water returns to the lower reservoir, ready to be pumped upward again when surplus solar power returns.
            """
        )

st.subheader("Active Control Loop Architecture")
render_block_diagram("controller", r, theme, mode=cfg["mode"], height=310)

st.subheader("Simulation Trajectories")
st.plotly_chart(trends_figure(r, theme), use_container_width=True)
